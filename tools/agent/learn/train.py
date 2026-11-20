#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Trains the numbers of an agent by playing many games: an evolution strategy.

Every generation it draws a population of parameter sets around the current mean, plays one game
per set (and per seed) at the same time on as many windowless games as there are workers, keeps
the best quarter, moves the mean there and goes on. The game is deterministic, so a set of numbers
always scores the same on a seed: the best set ever seen is kept in best.json.

    python -I tools/agent/learn/train.py --generations 60 --workers 12            # the 30-minute opening
    python -I tools/agent/learn/train.py --generations 40 --seeds 42,7,1602       # numbers that hold on several worlds
    python -I tools/agent/learn/train.py --agent full --hours 8 --seeds 42,7,1602 --out tools/agent/learn/run-full

--agent rule trains rule_agent.py (residents after --minutes), --agent full trains full_agent.py (its
score after --hours: the classes weighted, aristocrats most). A run of one agent is never continued
with the other: give each its own --out.

Writes into --out (default tools/agent/learn/run): train.csv (one line a generation), best.json
(the best numbers), best_result.json, failures.log (games that did not play, with the reason).
Every game needs about 1.4 GB of memory and a processor core.
"""
from __future__ import annotations

import argparse
import importlib
import json
import math
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


class Agent:
    """The agent being trained: its numbers, one game with them, and what that game is worth."""

    def __init__(self, kind: str, minutes: int, hours: float):
        self.kind = kind
        self.mod = importlib.import_module("full_agent" if kind == "full" else "rule_agent")
        self.minutes = minutes
        self.hours = hours
        self.names = list(self.mod.PARAMS)

    def play(self, params: dict, seed: int) -> dict:
        if self.kind == "full":
            return self.mod.play(params, seed=seed, hours=self.hours)
        return self.mod.play(params, 0, seed, self.minutes)  # port 0: a free one, asked from the system

    def fitness(self, result: dict) -> float:
        if self.kind == "full":
            return float(result.get("score", 0.0))
        return self.mod.fitness(result)

    def to_params(self, x: list[float]) -> dict:
        """A point of the unit cube as numbers of the agent."""
        ranges = self.mod.PARAMS
        return self.mod.clamp({k: ranges[k][0] + min(1.0, max(0.0, v)) * (ranges[k][1] - ranges[k][0])
                               for k, v in zip(self.names, x)})

    def to_point(self, params: dict) -> list[float]:
        ranges = self.mod.PARAMS
        return [(params[k] - ranges[k][0]) / (ranges[k][1] - ranges[k][0]) for k in self.names]


def evaluate(agent: Agent, x: list[float], seeds: list[int]) -> tuple[float, list[dict]]:
    params = agent.to_params(x)
    results = []
    for seed in seeds:
        try:
            r = agent.play(params, seed)
        except Exception as e:  # a game that did not start: counts as nothing, and is written down
            r = {"note": f"failed: {type(e).__name__}: {e}"}
        r.pop("log", None)
        r.pop("timeline", None)
        r["seed"] = seed
        results.append(r)
    return sum(agent.fitness(r) for r in results) / len(results), results


def played(result: dict) -> bool:
    """Whether the game ran to its end (a note other than 'ok' is a game that broke off)."""
    return str(result.get("note", "ok")).startswith("ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--agent", choices=("rule", "full"), default="rule")
    ap.add_argument("--generations", type=int, default=40)
    ap.add_argument("--population", type=int, default=0, help="games a generation (default: the workers)")
    ap.add_argument("--workers", type=int, default=12, help="games at the same time")
    ap.add_argument("--seeds", default="42", help="worlds to play, e.g. 42,7,1602 (the score is the mean)")
    ap.add_argument("--minutes", type=int, default=30, help="length of a game of --agent rule")
    ap.add_argument("--hours", type=float, default=8.0, help="length of a game of --agent full")
    ap.add_argument("--sigma", type=float, default=0.18, help="first step, as a share of each range")
    ap.add_argument("--start", default="", help="numbers to start from (a JSON file), else the defaults")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "run"))
    ap.add_argument("--resume", action="store_true", help="go on from best.json and train.csv in --out")
    ap.add_argument("--rng", type=int, default=1)
    args = ap.parse_args()
    agent = Agent(args.agent, args.minutes, args.hours)
    seeds = [int(s) for s in args.seeds.split(",") if s]
    population = args.population or args.workers
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.rng)
    start = agent.mod.defaults()
    if args.start:
        start.update(json.loads(Path(args.start).read_text(encoding="utf-8")))
    mean = agent.to_point(agent.mod.clamp(start))
    sigma = args.sigma
    best_fit, best_x, best_results = -1.0, mean[:], []
    csv = out / "train.csv"
    first_gen = 0
    if args.resume and (out / "best.json").exists() and csv.exists():
        best_x = agent.to_point(agent.mod.clamp(json.loads((out / "best.json").read_text(encoding="utf-8"))))
        mean = best_x[:]
        best_fit = float(json.loads((out / "best_result.json").read_text(encoding="utf-8"))["fitness"])
        rows = csv.read_text(encoding="utf-8").strip().splitlines()[1:]
        if rows:
            first_gen = int(rows[-1].split(",")[0]) + 1
            sigma = float(rows[-1].split(",")[5])
    if not csv.exists():
        csv.write_text("generation,games,best_of_generation,mean_of_generation,best_ever,sigma,seconds\n", encoding="utf-8")
    weights = [math.log(population / 4 + 0.5) - math.log(i + 1) for i in range(max(1, population // 4))]
    total = sum(weights)
    weights = [w / total for w in weights]
    games = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for gen in range(first_gen, first_gen + args.generations):
            # The mean itself in the first generation, and always the best seen (it stays in the running).
            points = [mean[:]] if gen == 0 else [best_x[:]]
            while len(points) < population:
                points.append([min(1.0, max(0.0, m + rng.gauss(0.0, sigma))) for m in mean])
            scored = list(pool.map(lambda x: (evaluate(agent, x, seeds), x), points))
            games += len(points) * len(seeds)
            # Games that broke off are written down; a generation of mostly broken games ends the training,
            # so that a broken night is not mistaken for a bad one.
            broken = [r for s in scored for r in s[0][1] if not played(r)]
            if broken:
                with (out / "failures.log").open("a", encoding="utf-8") as f:
                    for r in broken:
                        f.write(f"generation {gen} seed {r.get('seed')}: {r.get('note')}\n")
            if len(broken) * 2 > len(points) * len(seeds):
                print(f"generation {gen}: {len(broken)} of {len(points) * len(seeds)} games broke off "
                      f"(first: {broken[0].get('note')}); stopping. See {out / 'failures.log'}", flush=True)
                return 1
            scored.sort(key=lambda s: s[0][0], reverse=True)
            fits = [s[0][0] for s in scored]
            improved = fits[0] > best_fit + 1e-9
            if improved:
                best_fit, best_x, best_results = fits[0], scored[0][1][:], scored[0][0][1]
                (out / "best.json").write_text(json.dumps(agent.to_params(best_x), indent=2) + "\n", encoding="utf-8")
                (out / "best_result.json").write_text(json.dumps(
                    {"fitness": best_fit, "generation": gen, "results": best_results}, indent=2) + "\n", encoding="utf-8")
            top = scored[:len(weights)]
            mean = [sum(w * s[1][i] for w, s in zip(weights, top)) for i in range(len(mean))]
            sigma = min(0.30, max(0.03, sigma * (1.12 if improved else 0.93)))
            line = (f"{gen},{games},{fits[0]:.2f},{sum(fits) / len(fits):.2f},{best_fit:.2f},{sigma:.3f},"
                    f"{time.time() - t0:.0f}")
            with csv.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
            print(f"generation {gen:3d}: best {fits[0]:6.1f}  mean {sum(fits) / len(fits):6.1f}  "
                  f"best ever {best_fit:6.1f}  sigma {sigma:.3f}  {time.time() - t0:5.0f} s"
                  + (f"  ({len(broken)} broke off)" if broken else ""), flush=True)
    print(f"done: {games} games in {time.time() - t0:.0f} s; best {best_fit:.2f}; numbers in {out / 'best.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
