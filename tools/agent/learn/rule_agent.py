#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""An agent that plays the first half hour of Open1602 by rules with numbers to tune.

It plays a game alone without a window (SDL's dummy video driver) and lets the time pass at once
(`advance N fast`), so a game of 30 minutes takes seconds. It uses the control port as any agent
does and sees what a player sees. The numbers of its rules (how many foresters when, when the
second market, how many houses a round, what to buy at which price ...) are the parameters that
train.py improves.

    python -I tools/agent/learn/rule_agent.py                      # one game with the default numbers
    python -I tools/agent/learn/rule_agent.py --params best.json   # one game with trained numbers
    python -I tools/agent/learn/rule_agent.py --window --speed 8   # watch it play in a window
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# O1602_BIN: another folder with the game (a copy of bin, so that games go on while bin is being built).
EXE = Path(os.environ.get("O1602_BIN") or ROOT / "bin") / ("open1602.exe" if sys.platform == "win32" else "open1602")

# name: (lowest, highest, default, whole number?)
PARAMS: dict[str, tuple[float, float, float, bool]] = {
    "kontor_pick": (0, 3, 0, True),          # which of the nearest Kontor sites
    "interval": (20, 60, 30, True),          # game seconds between rounds
    "wood_buy": (0, 60, 40, True),           # the Kontor buys wood up to this stock (0: not)
    "tools_buy": (0, 40, 20, True),
    "tools_price": (60, 140, 90, True),
    "cloth_buy": (0, 40, 20, True),
    "food_buy": (0, 30, 15, True),
    "foresters_start": (2, 8, 4, True),      # foresters wanted at once
    "foresters_per_min": (0.0, 1.0, 0.3, False),  # and so many more a game minute
    "foresters_max": (6, 20, 12, True),
    "bare_pct": (0, 40, 15, True),           # a forester below this is torn down (after 8 minutes)
    "min_trees": (10, 50, 30, True),         # a forester only where so many trees are in reach
    "fishers_start": (1, 4, 2, True),
    "residents_per_fisher": (40, 200, 90, True),
    "chapel_at": (2, 25, 8, True),           # houses before the first chapel
    "houses_per_chapel": (10, 40, 20, True),
    "sheep_at": (0, 30, 10, True),           # houses before the sheep farms
    "sheep_farms": (1, 4, 2, True),
    "min_meadow": (8, 55, 24, True),         # a sheep farm only where so much meadow is in reach
    "market2_min": (3, 20, 8, False),        # game minute of the second market
    "market3_min": (8, 28, 16, False),
    "market_ring": (9, 15, 13, True),        # how far from the first market the further ones go
    "market_turn": (20, 90, 50, True),       # degrees between their directions
    "houses_per_round": (2, 12, 6, True),
    "houses_first_until": (0, 30, 10, True),  # below this many houses, houses come before producers
    "wood_reserve": (0, 12, 0, True),
    "tools_reserve": (0, 10, 4, True),
    "stop_houses_min": (24, 30, 27.5, False),  # no new houses after this minute
    "tax_settlers": (112, 176, 128, True),
}


def defaults() -> dict[str, float]:
    return {k: v[2] for k, v in PARAMS.items()}


def clamp(params: dict[str, float]) -> dict[str, float]:
    out = {}
    for k, (lo, hi, default, whole) in PARAMS.items():
        v = min(hi, max(lo, float(params.get(k, default))))
        out[k] = int(round(v)) if whole else round(v, 3)
    return out


def free_port() -> int:
    """A port of this computer nothing listens on: asked from the system, never guessed (a guessed
    number once was another program's port, and the agent waited for its answer for good)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Game:
    """One game alone, started for this run and ended with it."""

    def __init__(self, port: int, seed: int, window: bool = False, difficulty: int = 1, size: str = "800x600"):
        port = port or free_port()
        self.port = port
        env = dict(os.environ)
        if not window:
            env["SDL_VIDEODRIVER"] = "dummy"
        self.proc = subprocess.Popen(
            [str(EXE), "--new-game", str(difficulty), "--seed", str(seed), "--name", f"Rule{port}", "--control",
             str(port), "--no-videos", "--no-sound", "--no-music", "--size", size],
            cwd=str(EXE.parent), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            if self.proc.poll() is not None:
                break  # the game ended (the port was taken, the data is missing)
            answer = self.ctl("state", timeout=3)
            if answer.startswith("time") and f'"Rule{port}"' in answer:  # our game, not another program
                return
            time.sleep(0.25)
        self.close()
        raise RuntimeError(f"no game answers on port {port}")

    def ctl(self, line: str, timeout: float = 120) -> str:
        try:
            # No timeout on the connect: a timed connect waits for the next tick of the Windows timer (15 ms),
            # sixty times what the game needs to answer.
            with socket.create_connection(("127.0.0.1", self.port)) as s:
                s.settimeout(timeout)
                s.sendall((line + "\n").encode("utf-8"))
                parts = []
                while True:
                    chunk = s.recv(65536)
                    if not chunk:
                        break
                    parts.append(chunk)
        except OSError:
            return ""
        return b"".join(parts).decode("utf-8", errors="replace")

    def batch(self, commands: list[str]) -> dict[str, str]:
        if not commands:
            return {}
        text = self.ctl("batch " + " ; ".join(commands))
        answers: dict[str, str] = {}
        current = None
        for row in text.splitlines():
            if row.startswith("### "):
                current = row[4:].strip()
                answers[current] = ""
            elif current is not None:
                answers[current] += row + "\n"
        return answers

    def close(self) -> None:
        try:
            self.proc.kill()
            self.proc.wait(timeout=10)
        except Exception:
            pass


def clock(state: str) -> int:
    m = re.search(r"time (\d+):(\d+):(\d+)", state)
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else -1


def figures(state: str) -> dict:
    m = re.search(r"money (-?\d+).*balance (-?\d+); inhabitants (\d+), residents (\d+)", state)
    if not m:
        return {"money": 0, "balance": 0, "inhabitants": 0, "residents": 0}
    return {"money": int(m[1]), "balance": int(m[2]), "inhabitants": int(m[3]), "residents": int(m[4])}


def apart(a, b) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def opening(g: Game, p: dict, advance):
    """Sails to the nearest big island, founds a city, unloads: ship, island, city, Kontor tile, island size."""
    m = re.search(r"ship (\d+) .*? at world (\d+),(\d+)", g.ctl("ships"))
    if not m:
        return None
    ship, sx, sy = int(m[1]), int(m[2]), int(m[3])
    best = None
    size = {}
    for im in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), .*?cities of: (\w+)", g.ctl("islands")):
        i, x, y, w, h = (int(im[k]) for k in range(1, 6))
        size[i] = (w, h)
        if min(w, h) < 40 or im[6] not in ("nobody", "unknown"):
            continue
        tx, ty = min(max(sx, x), x + w - 1), min(max(sy, y), y + h - 1)  # the island's tile nearest the ship
        d = max(abs(tx - sx), abs(ty - sy))
        if best is None or d < best[0]:
            best = (d, i, tx, ty)
    if best is None:
        return None
    _, island, tx, ty = best
    g.ctl(f"ship-move {ship} {tx} {ty}")
    advance(900, f"until ship {ship}")
    site = None
    for _ in range(3):
        sites = g.ctl(f"kontor-sites {ship} {island}")
        ok = re.findall(r"^\s+(\d+) (\d+): ok", sites, re.M)
        if ok:
            site = ok[min(int(p["kontor_pick"]), len(ok) - 1)]
            break
        far = re.search(r"^\s+\d+ \d+: .*\(world (\d+),(\d+)\)", sites, re.M)
        if not far:
            return None
        g.ctl(f"ship-move {ship} {far[1]} {far[2]}")  # a land tile: the ship takes the sea beside it
        advance(300, f"until ship {ship}")
    if site is None:
        return None
    kx, ky = int(site[0]), int(site[1])
    m = re.search(r"new city: island (\d+) city (\d+)", g.ctl(f"found {ship} {island} {kx} {ky}"))
    if not m:
        return None
    advance(300, f"until ship {ship}")
    g.ctl(f"unload {ship} all")
    return ship, island, int(m[2]), (kx, ky), size[island]


def play(params: dict, port: int, seed: int = 42, minutes: int = 30, window: bool = False, speed: int = 8,
         verbose: bool = False) -> dict:
    """One game; the result: residents, money, balance at the end, and how it went."""
    p = clamp(params)
    g = Game(port, seed, window)
    end = minutes * 60
    log: list[str] = []

    def advance(seconds: int, extra: str = "") -> str:
        seconds = max(1, int(seconds))
        if window:
            return g.ctl(f"advance {seconds} nostop {extra}".strip())
        return g.ctl(" ".join(f"advance {seconds} {extra} fast".split()))

    try:
        if window:
            g.ctl(f"speed {speed}")
        start = opening(g, p, advance)
        if start is None:
            return {"residents": 0, "money": 0, "balance": 0, "note": "opening failed"}
        ship, island, city, (kx, ky), (iw, ih) = start
        first = []
        for ware, tons, price in (("wood", p["wood_buy"], 30), ("tools", p["tools_buy"], p["tools_price"]),
                                  ("cloth", p["cloth_buy"], 50), ("food", p["food_buy"], 26)):
            if tons > 0:
                first.append(f"trade {island} {city} {ware} buy {tons} {price}")
        first.append(f"build marketplace {island} auto {kx} {ky}")
        first.append(f"tax {island} {city} pioneers 192")
        g.batch(first)
        built_at: dict[tuple[int, int], int] = {}  # forester tile -> game second it was first seen
        settlers_taxed = False
        market_no_place = 0   # a further market found no place: the next direction then
        hut_by_market = False
        look = ["state", f"cities {island} {city}", f"economy {island} {city}", f"production {island}",
                f"sites forester {island} 12", f"sites sheep_farm {island} 4"]
        deadline = time.time() + 300  # a game takes seconds; one that takes minutes is broken
        while True:
            a = g.batch(look)
            state = a.get("state", "")
            now = clock(state)
            if now < 0 or now >= end or time.time() > deadline:
                break
            cities = a.get(look[1], "")
            fig = figures(state)
            minute = now / 60.0
            stock = {m[1]: float(m[2]) for m in re.finditer(r"^([a-z_]+) ([\d.]+)/[\d.]+ t", a.get(look[2], ""), re.M)}
            m = re.search(r"houses by class: ([\d/]+)", cities)
            houses = sum(int(x) for x in m[1].split("/")) if m else 0
            m = re.search(r"food supplied (\d+)%", cities)
            food_ok = m is None or int(m[1]) >= 95 or stock.get("food", 0) >= 5
            have: dict[str, list[tuple[int, int, int]]] = {}
            for m in re.finditer(r"^([a-z_0-9]+) at (\d+),(\d+) \(\d+\): [a-z ]+, (\d+)%", a.get(look[3], ""), re.M):
                have.setdefault(m[1], []).append((int(m[2]), int(m[3]), int(m[4])))

            def places(answer: str) -> list[tuple[int, int, int]]:
                """The places of a `sites` answer that can be paid now: (x, y, score), the best first."""
                return [(int(m[1]), int(m[2]), int(m[3]))
                        for m in re.finditer(r"^\s+(\d+) (\d+) \d+ (?:road|no-road) (-?\d+)\s*$", answer, re.M)]

            market_list = have.get("marketplace", [])
            markets = market_list + [(kx, ky, 100)]
            wood = stock.get("wood", 0.0) - p["wood_reserve"]
            tools = stock.get("tools", 0.0) - p["tools_reserve"]
            orders: list[str] = []
            if re.search(r"ship %d .* cargo (?!0\.0 t)" % ship, state):
                orders.append(f"unload {ship} all")
            if not settlers_taxed and re.search(r"^settlers: [1-9]", cities, re.M):
                orders.append(f"tax {island} {city} settlers {p['tax_settlers']}")
                settlers_taxed = True

            producers: list[str] = []
            foresters = have.get("forester", [])
            for f in foresters:
                built_at.setdefault((f[0], f[1]), now)
            # Foresters: more as the game goes on, only where trees stand, apart from one another.
            want = min(p["foresters_max"], p["foresters_start"] + p["foresters_per_min"] * minute)
            bare = [f for f in foresters if f[2] < p["bare_pct"] and now - built_at[(f[0], f[1])] > 480]
            if bare:
                orders.append(f"demolish {island} {bare[0][0]} {bare[0][1]}")
                built_at.pop((bare[0][0], bare[0][1]), None)
            good = [s for s in places(a.get(look[4], "")) if s[2] >= p["min_trees"] and
                    all(apart(s, f) >= 6 for f in foresters)]
            chosen: list[tuple[int, int, int]] = []
            missing = int(want) - len(foresters) + (1 if bare else 0)
            for s in good:
                if len(chosen) < min(2, missing) and all(apart(s, c) >= 6 for c in chosen):
                    chosen.append(s)
                    producers.append(f"build forester {island} auto {s[0]} {s[1]}")
            no_forest = missing > 0 and not good
            # Markets: by the clock, or when the land has no more forest for a forester. They go in a ring
            # around the first one, towards the middle of the island first.
            want_markets = 1 + (minute >= p["market2_min"]) + (minute >= p["market3_min"])
            market_pending = False
            if market_list and (len(market_list) < want_markets or (no_forest and len(market_list) < 5)):
                bx, by, _ = market_list[0]
                base = math.atan2(ih / 2 - by, iw / 2 - bx)
                k = len(market_list) - 1 + market_no_place
                turn = math.radians(p["market_turn"]) * ((k + 1) // 2) * (1 if k % 2 else -1)
                reach = p["market_ring"] * (1 + k // 5)
                tx = min(max(int(round(bx + reach * math.cos(base + turn))), 1), iw - 2)
                ty = min(max(int(round(by + reach * math.sin(base + turn))), 1), ih - 2)
                producers.insert(0, f"build marketplace {island} auto {tx} {ty}")
                market_pending = True
            # Fishers with the people.
            if len(have.get("fishers_hut", [])) < p["fishers_start"] + fig["residents"] // p["residents_per_fisher"]:
                producers.append(f"build fishers_hut {island} auto")
            # Chapels by the markets, so that the houses there can rise.
            chapels = len(have.get("chapel", []))
            if houses >= p["chapel_at"] and chapels < 1 + houses // p["houses_per_chapel"]:
                mx, my, _ = markets[chapels % len(markets)]
                producers.append(f"build chapel {island} auto {mx} {my}")
            # Cloth: sheep farms where meadow is, the weaving hut beside the first (or by a market).
            sheep = have.get("sheep_farm", [])
            if houses >= p["sheep_at"]:
                meadow = [s for s in places(a.get(look[5], "")) if s[2] >= p["min_meadow"]]
                if len(sheep) < p["sheep_farms"] and meadow:
                    producers.append(f"build sheep_farm {island} auto {meadow[0][0]} {meadow[0][1]}")
                if sheep and not have.get("weaving_hut"):
                    spot = min(markets, key=lambda mk: apart(mk, sheep[0])) if hut_by_market else sheep[0]
                    producers.append(f"build weaving_hut {island} auto {spot[0]} {spot[1]}")
            if tools < 1:
                producers = []
            house_orders = []
            house_wood = wood - (10 if market_pending else 0)  # a market costs 10 t: save for it
            if food_ok and minute < p["stop_houses_min"]:
                for _ in range(max(0, min(int(p["houses_per_round"]), int(house_wood // 3)))):
                    house_orders.append(f"build house {island} auto")
            orders += house_orders + producers if houses < p["houses_first_until"] else producers + house_orders
            if orders:
                answers = g.batch(orders)
                for order, answer in answers.items():
                    if "no free place" in answer:
                        market_no_place += order.startswith("build marketplace")
                        hut_by_market = hut_by_market or order.startswith("build weaving_hut")
                if verbose:
                    done = sum(1 for v in answers.values() if not v.startswith("error"))
                    log.append(f"{now // 60:2d}:{now % 60:02d} residents {fig['residents']:3d} money {fig['money']:5d} "
                               f"houses {houses:2d} wood {stock.get('wood', 0):4.0f} | {done}/{len(orders)} orders")
                    log += [f"      {o} -> {v.strip().splitlines()[0][:100]}" for o, v in answers.items()
                            if v.startswith("error") and "short:" not in v]
            advance(min(int(p["interval"]), end - now))
        final = figures(g.ctl("state"))
        final["note"] = "ok"
        final["log"] = log
        return final
    finally:
        g.close()


def fitness(result: dict) -> float:
    """What training maximises: residents, and nothing for a player in debt."""
    if result.get("money", 0) < 0:
        return 0.0
    return float(result.get("residents", 0)) + min(result.get("money", 0), 10000) / 100000.0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--params", default="", help="a JSON file of numbers (train.py writes best.json)")
    ap.add_argument("--port", type=int, default=0, help="the control port (default: a free one)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--minutes", type=int, default=30)
    ap.add_argument("--window", action="store_true", help="play in a window at --speed, to watch")
    ap.add_argument("--speed", type=int, default=8)
    ap.add_argument("--quiet", action="store_true", help="only the result line")
    args = ap.parse_args()
    params = defaults()
    if args.params:
        params.update(json.loads(Path(args.params).read_text(encoding="utf-8")))
    t = time.time()
    result = play(params, args.port, args.seed, args.minutes, args.window, args.speed, verbose=not args.quiet)
    for line in result.pop("log", []):
        print(line)
    print(json.dumps(result), f"fitness {fitness(result):.2f}", f"({time.time() - t:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
