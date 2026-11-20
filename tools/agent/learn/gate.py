#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The gate for a change to a game-playing agent: the same games before and after, on many worlds.

A single game says little: the game is deterministic, but any small change of a rule moves one world's
result up or down by a third. So a change is judged on sixteen worlds at once, by the mean and by how many
worlds end bankrupt or broken off. It is kept when the mean rises by more than the noise (--noise, measured
once by changing a number that should not matter) and no more worlds are lost than before.

    python -I tools/agent/learn/gate.py --hours 1 --out before.json            # the agent as it is
    python -I tools/agent/learn/gate.py --hours 1 --out after.json --compare before.json
    python -I tools/agent/learn/gate.py --agent snap/v4.py --hours 1           # another version of the agent
    python -I tools/agent/learn/gate.py --hours 8 --set rich_at=12000          # one number changed

Its KEEP and DROP compare two single runs, and one run is good to about +-3 points of mean score (measured
2026-11-20): decide with triple.py, which plays a configuration three times, and use this to look at the worlds.

The agent is a module with play(params, seed=, hours=) and defaults() (full_agent.py). What is compared is
`--measure`: score (the classes weighted, see full_agent.score_of), or settlers+ / citizens+ / merchants+ /
aristocrats (inhabitants of that class or higher) at the end. A game that ends in debt or breaks off counts 0.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SEEDS = "42,7,1602,11,23,99,314,2718,5,13,77,123,256,500,999,4242"
CLASSES = ("pioneers", "settlers", "citizens", "merchants", "aristocrats")


def load(agent: str):
    """The agent's module, by name (full_agent) or by file (snap/v4.py)."""
    path = Path(agent) if agent.endswith(".py") else HERE / f"{agent}.py"
    if not path.is_absolute():
        path = HERE / path if not path.exists() else path.resolve()
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def measure(result: dict, what: str) -> float:
    """What a game is worth: 0 when it broke off or ended in debt."""
    if not str(result.get("note", "")).startswith("ok") or result.get("money", 0) < 0:
        return 0.0
    if what == "score":
        return float(result.get("score", 0.0))
    first = CLASSES.index(what.rstrip("+"))
    return float(sum(result.get(c, 0) for c in (CLASSES[first:] if what.endswith("+") else CLASSES[first:first + 1])))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--agent", default="full_agent", help="module name or file of the agent")
    ap.add_argument("--hours", type=float, default=1.0)
    ap.add_argument("--seeds", default=SEEDS)
    ap.add_argument("--workers", type=int, default=16, help="games at the same time (1.4 GB each)")
    ap.add_argument("--noise", type=float, default=0.05, help="a rise of the mean below this share counts as none")
    ap.add_argument("--params", default="", help="a JSON file of numbers")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="one number changed")
    ap.add_argument("--measure", default="score",
                    help="score, settlers+, citizens+, merchants+, aristocrats (default: score)")
    ap.add_argument("--out", default="", help="write the results here (JSON), to compare later")
    ap.add_argument("--compare", default="", help="results of an earlier run: show the change and the verdict")
    ap.add_argument("--why", action="store_true", help="per world: what held the next class back at the end")
    args = ap.parse_args()
    mod = load(args.agent)
    params = mod.defaults()
    if args.params:
        params.update(json.loads(Path(args.params).read_text(encoding="utf-8")))
    for item in args.set:
        name, value = item.split("=", 1)
        if name not in params:
            print(f"error: the agent has no number '{name}'")
            return 2
        params[name] = float(value)
    seeds = [int(s) for s in args.seeds.split(",") if s]

    def one(seed: int) -> dict:
        t = time.time()
        try:
            r = mod.play(params, seed=seed, hours=args.hours)
        except Exception as e:
            r = {"note": f"failed: {type(e).__name__}: {e}"}
        r.pop("log", None)
        r["seed"], r["real_s"] = seed, round(time.time() - t)
        return r

    t0 = time.time()
    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(one, seeds))
    old = {}
    if args.compare:
        old = {r["seed"]: r for r in json.loads(Path(args.compare).read_text(encoding="utf-8"))["results"]}
    print(f"{args.agent}, {args.hours:g} game hours, measure {args.measure}"
          + (f", changed: {' '.join(args.set)}" if args.set else ""))
    print(f"{'seed':>6} {'pio':>5} {'set':>5} {'cit':>5} {'mer':>5} {'ari':>5} {'money':>7} {'bal':>5} "
          f"{'value':>8} {'before':>8}  note")
    values, before, lost = [], [], 0
    for r in results:
        v = measure(r, args.measure)
        values.append(v)
        b = measure(old[r["seed"]], args.measure) if r["seed"] in old else None
        if b is not None:
            before.append(b)
            lost += v < b - 1e-9
        print(f"{r['seed']:>6} " + " ".join(f"{r.get(c, 0):>5}" for c in CLASSES)
              + f" {r.get('money', 0):>7} {r.get('balance', 0):>5} {v:>8.1f} "
              + (f"{b:>8.1f}" if b is not None else f"{'':>8}") + f"  {r.get('note', '')} ({r['real_s']} s)")
    if args.why:
        for r in results:
            line = next((t["why"] for t in reversed(r.get("timeline", [])) if t.get("why")), "")
            print(f"{r['seed']:>6}  {line}")
            if r.get("marks"):
                print("        first: " + ", ".join(f"{k} {v}" for k, v in r["marks"].items()))
    mean = sum(values) / len(values)
    dead = sum(1 for r in results if not str(r.get("note", "")).startswith("ok") or r.get("money", 0) < 0)
    print(f"mean {mean:.2f}, lowest {min(values):.1f}, {dead} of {len(values)} worlds bankrupt or broken off; "
          f"{time.time() - t0:.0f} s")
    if args.out:
        Path(args.out).write_text(json.dumps({"agent": args.agent, "hours": args.hours, "measure": args.measure,
                                              "set": args.set, "mean": mean, "results": results}, indent=1),
                                  encoding="utf-8")
    if before and len(before) == len(values):
        mean_before = sum(before) / len(before)
        dead_before = sum(1 for r in old.values() if not str(r.get("note", "")).startswith("ok") or r.get("money", 0) < 0)
        keep = mean > mean_before * (1 + args.noise) and dead <= dead_before
        print(f"before: mean {mean_before:.2f}, {dead_before} worlds bankrupt or broken off; {lost} of {len(values)} "
              f"worlds lower. Verdict: {'KEEP' if keep else 'DROP'} (keep = the mean rises by more than "
              f"{args.noise:.0%} and no more worlds are lost)")
        return 0 if keep else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
