#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""War for gold: take an island held by a computer player and mine its gold (Open1602 control port).

Aristocrats need jewellery and jewellery needs gold; often the only deposit lies on a computer
player's island. This module holds the pieces a full-game agent calls:

    prepare(g, home_island)          what a city must build and train first, one step per call
    conquer(g, island)               from "units and warships exist" to "no city of the owner is left"
    claim(g, island, ship)           found an own Kontor there and build the gold mine

Everything here goes through the control port like a player (no engine access, no hidden data):
`islands`, `map`, `cities`, `ships`, `units`, `units-land`, `units-attack`, `diplomacy`, `board`.
Every finding that shaped the code is in NOTES.md, section "War".

    python -I tools/agent/learn/war.py                       # conquer island 5 on the savegame copy
    python -I tools/agent/learn/war.py --island 5 --no-war   # only look and plan (nothing is shot)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rule_agent import EXE, Game, clock, free_port  # noqa: E402

# The savegame the tests load a copy of: a late game with a computer player's island to take. Give it with
# --save or in O1602_WAR_SAVE (a copy: the game is never saved, but a copy keeps the original out of reach).
SAVE = os.environ.get("O1602_WAR_SAVE", "")

FAMILY = {1: "swordsman", 5: "cavalry", 9: "musketeer", 13: "cannoneer"}  # figure of the first colour
SOLDIER_WARE_BASE = 24      # a unit in a ship's hold shows as ware 24 + its figure ("25 50.0 t" = a swordsman)
TOWER_RANGE = 8             # tiles; a stone tower shoots 7.5 tiles (range8 60)
LAND_RANGE = 6              # `units-land` puts units on the nearest walkable cell within 6 tiles of the ship


class LoadedGame(Game):
    """A windowless game loaded from a savegame copy. Never saves (the copy stays as it is)."""

    def __init__(self, save: str = SAVE, port: int = 0):
        self.port = port or free_port()
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        self.proc = subprocess.Popen(
            [str(EXE), "--load", save, "--control", str(self.port), "--no-videos", "--no-sound", "--no-music",
             "--size", "800x600"], cwd=str(EXE.parent), env=env, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)
        for _ in range(240):
            if self.proc.poll() is not None:
                break
            if self.ctl("state", timeout=3).startswith("time"):
                return
            time.sleep(0.25)
        self.close()
        raise RuntimeError(f"no game answers on port {self.port}")


# ---------------------------------------------------------------------------------------------
# Reading the game

def adv(g: Game, seconds: int, until_ship: int = 0) -> int:
    """Lets game seconds pass at once; returns the game clock after it."""
    extra = f" until ship {until_ship}" if until_ship else ""
    ans = g.ctl(f"advance {max(1, int(seconds))}{extra} fast")
    return clock(ans)


def my_units(g: Game) -> dict[int, dict]:
    """Own land units by id: figure, island, tile, health, moving."""
    out: dict[int, dict] = {}
    for m in re.finditer(r"unit (\d+) figure (\d+) island (-?\d+) at (\d+),(\d+) health (\d+)( \(on the move\))?",
                         g.ctl("units")):
        out[int(m[1])] = dict(figure=int(m[2]), island=int(m[3]), x=int(m[4]), y=int(m[5]), health=int(m[6]),
                              moving=bool(m[7]))
    return out


def my_ships(g: Game) -> dict[int, dict]:
    """Own ships by id: world tile, state, health, cannons, holds, free holds, soldiers aboard, Kontor lying at."""
    out: dict[int, dict] = {}
    text = g.ctl("ships")
    for block in re.split(r"(?m)^(?=ship \d+ )", text):
        m = re.match(r'ship (\d+) "[^"]*" figure \d+ at world (\d+),(\d+) (\w+), health (\d+), cannons (\d+)', block)
        if not m:
            continue
        holds = re.search(r"\((\d+) holds\)", block)
        cargo = re.search(r"cargo: (.*)", block)
        entries = re.findall(r"(\S+) [\d.]+ t;", cargo[1]) if cargo else []
        soldiers = [int(e) - SOLDIER_WARE_BASE for e in entries if e.isdigit() and int(e) > SOLDIER_WARE_BASE]
        lies = re.search(r"lies at the Kontor of island (\d+) city (\d+) \((\w+)\)", block)
        n_holds = int(holds[1]) if holds else 3
        out[int(m[1])] = dict(x=int(m[2]), y=int(m[3]), state=m[4], health=int(m[5]), cannons=int(m[6]),
                              holds=n_holds, free=max(0, n_holds - len(entries)), soldiers=soldiers,
                              lies=(int(lies[1]), int(lies[2]), lies[3]) if lies else None)
    return out


def island_info(g: Game, island: int) -> dict:
    """World position, size, owners of the cities and known deposits of an island."""
    for row in g.ctl("islands").splitlines():
        m = re.match(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), (\w+), .*?cities of: ([^;]*)(?:; known deposits: (.*))?",
                     row)
        if m and int(m[1]) == island:
            owners = [int(x) for x in re.findall(r"\d+", re.sub(r"\(you\)", "", m[7]))] if "nobody" not in m[7] else []
            deposits = [(k, int(x), int(y), s) for k, x, y, s in
                        re.findall(r"(ore|gold) at (\d+),(\d+) \((\w+)\)", m[8] or "")]
            return dict(island=island, wx=int(m[2]), wy=int(m[3]), w=int(m[4]), h=int(m[5]), owners=owners,
                        mine="(you)" in m[7], deposits=deposits)
    raise ValueError(f"no island {island}")


def read_map(g: Game, island: int) -> dict[tuple[int, int], str]:
    """The island as {(x, y): character} (legend: see `help`)."""
    grid: dict[tuple[int, int], str] = {}
    for row in g.ctl(f"map {island}").splitlines():
        m = re.match(r"\s*(\d+) (.*)$", row)
        if m and not row.lstrip().startswith("island"):
            for x, ch in enumerate(m[2]):
                grid[(x, int(m[1]))] = ch
    return grid


def foreign_cities(g: Game, island: int, owners: list[int]) -> list[dict]:
    """The cities of other players on the island: owner, city number, Kontor tile."""
    out = []
    for c in range(0, 6):
        m = re.search(r'city "([^"]*)" island (\d+) city (\d+) owner (\d+), Kontor at (\d+),(\d+)',
                      g.ctl(f"cities {island} {c}"))
        if m and int(m[4]) != 0:
            out.append(dict(name=m[1], city=int(m[3]), owner=int(m[4]), kx=int(m[5]), ky=int(m[6])))
    return out


NEIGHBOURS8 = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]


def near_sea(grid: dict, x: int, y: int, r: int = 1) -> bool:
    return any(grid.get((x + dx, y + dy), "~") == "~" for dx in range(-r, r + 1) for dy in range(-r, r + 1))


def foreign_tiles(grid: dict, letters: str) -> list[tuple[int, int]]:
    return sorted((x, y) for (x, y), ch in grid.items() if ch in letters)


def interior_other(grid: dict) -> list[tuple[int, int]]:
    """Tiles of foreign `b` that are no beach: a `b` with no sea within 2 tiles is a building (the legend uses
    `b` for beach and for foreign buildings of other kinds; houses of computers show as `b` too)."""
    return sorted((x, y) for (x, y), ch in grid.items() if ch == "b" and not near_sea(grid, x, y, 2))


def walk_distance(grid: dict, start: tuple[int, int], goals: set[tuple[int, int]], limit: int = 120,
                  forest: bool = False) -> int | None:
    """Steps over land a unit can walk (free land, beach, road, forest, own and foreign ground); rivers, walls
    (`w`), mountains, buildings and the sea block, except that a goal tile ends the walk."""
    walk = set(",.:=+bxp" + ("t" if forest else ""))   # units do not cut forest: it blocks them
    seen = {start}
    q = deque([(start, 0)])
    while q:
        (x, y), d = q.popleft()
        if (x, y) in goals:
            return d
        if d >= limit:
            continue
        for dx, dy in NEIGHBOURS8:
            n = (x + dx, y + dy)
            if n in seen or n not in grid:
                continue
            ch = grid[n]
            if n in goals or ch in walk:
                seen.add(n)
                q.append((n, d + 1))
    return None


def recon(grid: dict) -> tuple[list, list, list, list]:
    """Markets, Kontors, interior `b` buildings and tower candidates of the foreign city on a map. A stone
    tower stands beside each market of a computer (`w` or `b` within 2 tiles of an `m`); without a hit every
    interior building counts as a candidate."""
    markets = foreign_tiles(grid, "m")
    kontors = foreign_tiles(grid, "k")
    other = interior_other(grid)
    near_m = [(x, y) for (x, y) in foreign_tiles(grid, "wb") if (x, y) in set(other) or grid[(x, y)] == "w"
              if any(abs(x - mx) <= 3 and abs(y - my) <= 3 for mx, my in markets)]
    return markets, kontors, other, near_m or other


def pick_landings(grid: dict, targets: list[tuple[int, int]], towers: list[tuple[int, int]], count: int = 3,
                  standoff: int = TOWER_RANGE + 2) -> list[tuple[int, int, int]]:
    """Beach tiles (x, y, walk distance) to land at: next to the sea, reaching a target over land, and
    at least `standoff` tiles from every tower candidate; the shortest way first."""
    if not targets:
        return []
    goals = set(targets)
    cands = []
    for (x, y), ch in grid.items():
        if ch != "b" or not near_sea(grid, x, y, 1):
            continue
        if any(max(abs(x - tx), abs(y - ty)) < standoff for tx, ty in towers):
            continue
        cands.append((x, y))
    out = []
    for x, y in cands:
        d = walk_distance(grid, (x, y), goals)
        if d is not None:
            out.append((x, y, d))
    out.sort(key=lambda t: t[2])
    # Spread the choices a little: no two within 6 tiles of each other.
    picked: list[tuple[int, int, int]] = []
    for c in out:
        if all(max(abs(c[0] - p[0]), abs(c[1] - p[1])) > 6 for p in picked):
            picked.append(c)
        if len(picked) >= count:
            break
    return picked


# ---------------------------------------------------------------------------------------------
# Ships and units

def edge_point(grid: dict, bx: int, by: int) -> tuple[int, int, int]:
    """(x, y, distance): the tile just outside the island's rectangle on its nearest side, and how far the beach tile
    lies from that side. `ship-move` calls every tile inside the rectangle "land" (also bays and the sea beside
    a pier) and redirects the ship far off, so a berth must lie outside it; `units-land` then finds a walkable
    cell within 6 tiles of the ship."""
    w = max(x for x, _ in grid) + 1
    h = max(y for _, y in grid) + 1
    d, x, y = min((bx, -1, by), (by, bx, -1), (w - 1 - bx, w, by), (h - 1 - by, bx, h))
    return x, y, d


def sail_to_beach(g: Game, ship: int, isl: dict, bx: int, by: int, grid: dict | None = None,
                  edge: bool = False) -> tuple[int, int] | None:
    """Sails the ship toward a beach tile. Default: `ship-move` to the beach tile itself; the game answers with the sea
    tile it picks ("is land: sailing to the sea tile nearest to it, A,B"), good on Keln, but in a bay or on a
    lagoon island it picks a tile far off (island 13: 24 tiles). edge=True sails to the tile just outside the
    island's rectangle on the nearest side (every tile inside counts as land for `ship-move`)."""
    if edge and grid:
        x, y, _ = edge_point(grid, bx, by)
        g.ctl(f"ship-move {ship} {isl['wx'] + x} {isl['wy'] + y}")
        return (x, y)
    ans = g.ctl(f"ship-move {ship} {isl['wx'] + bx} {isl['wy'] + by}")
    m = re.search(r"nearest to it, (\d+),(\d+)", ans)
    return (int(m[1]), int(m[2])) if m else None


def wait_ships(g: Game, ships: list[int], max_s: int = 1200) -> int:
    """Passes time until all ships are idle (or max_s); returns the seconds that passed."""
    t = 0
    while t < max_s:
        have = my_ships(g)
        if all(have.get(s, {}).get("state") == "idle" or s not in have for s in ships):
            break
        adv(g, 20)
        t += 20
    return t


def muster(g: Game, ship: int, ids: list[int], max_s: int = 30) -> list[int]:
    """Boards units onto a ship lying at a pier. `board` answers `ordered` even when nothing can happen, so
    the ship's cargo is the proof: returns the ids that are aboard now. Units that never board stand where
    their way ends (blocked by a building or a river): the caller uses others."""
    free = my_ships(g)[ship]["free"]
    boarded: list[int] = []
    for uid in ids:
        if free <= 0:
            break
        g.ctl(f"board {ship} {uid}")
        adv(g, 3)
        if uid not in my_units(g):  # gone from the land list: it is aboard
            boarded.append(uid)
            free -= 1
    return boarded


def gather(g: Game, max_ships: int = 12) -> dict:
    """Fills the holds of ships that lie idle at an own Kontor with the land units of that island (nearest to
    the ship first). Other goods on board are unloaded into the Kontor first. Returns {ship: [unit ids]}."""
    out: dict[int, list[int]] = {}
    for sid in sorted(my_ships(g)):
        if len(out) >= max_ships:
            break
        v = my_ships(g).get(sid)  # fresh: time passed while the ships before were filled
        if v is None or not v["lies"] or v["lies"][2] != "yours" or v["state"] != "idle":
            continue
        if v["free"] < v["holds"] and not v["soldiers"]:
            g.ctl(f"unload {sid} all")
            v = my_ships(g)[sid]
        if v["free"] <= 0 or v["lies"] is None:
            continue
        isl = island_info(g, v["lies"][0])
        mine = [(max(abs(u["x"] + isl["wx"] - v["x"]), abs(u["y"] + isl["wy"] - v["y"])), k)
                for k, u in my_units(g).items() if u["island"] == v["lies"][0]]
        ids = [k for _, k in sorted(mine)]
        got = muster(g, sid, ids)
        if got:
            out[sid] = got
    return out


def land_all(g: Game, ships: list[int]) -> list[int]:
    """Lands the soldiers of every ship at once (peace is kept by landing alone: no shot, no war);
    returns the new unit ids. All units of a ship appear on the same cell within 6 tiles of it."""
    before = set(my_units(g))
    for s in ships:
        g.ctl(f"units-land {s}")
    adv(g, 3)
    return [k for k in my_units(g) if k not in before]


def owner_status(g: Game, owner: int) -> str:
    m = re.search(rf"^\s+{owner}: [^,]+, \w+, peace ([\w ]+), trade", g.ctl("diplomacy"), re.M)
    return m[1].strip() if m else "?"


# ---------------------------------------------------------------------------------------------
# conquer

def conquer(g: Game, island: int, max_game_s: int = 1800, standoff: int = TOWER_RANGE + 2,
            min_units: int = 1, muster_first: bool = True) -> dict:
    """Takes the cities of other players on `island`: no city of theirs is left when it returns ok.

    Steps (each one is what a player does, each answers to the game, no coordinate is built in):
      1. read the island: owner, Kontor, markets, towers (candidates), walls, landing beaches that reach a
         market over land and lie outside tower range;
      2. gather: every ship with soldiers aboard sails to the landing sea tile; soldiers land at PEACE (landing
         alone does not start a war; the landed units were left alone for 170 s in the lab);
      3. war on the owner (`diplomacy N peace cancel`), one order for all units: markets, Kontor, towers, houses
         in turn, nearest first;
      4. loop in steps of 5 s: stop when `islands` shows no city of another player, when the units are gone,
         or when the game time budget is spent.
    Warships do not shell: the lab put four 8-cannon ships against the Kontor, the Kontor stood and the ships were
    sunk within 210 s by the shore guns (NOTES.md, War).
    Returns {ok, reason, game_s, units_start, units_lost, ships_lost, destroyed, owner, notes}.
    """
    t0 = clock(g.ctl("state"))
    info = island_info(g, island)
    cities = foreign_cities(g, island, info["owners"])
    res = dict(ok=False, reason="", game_s=0, units_start=0, units_lost=0, ships_lost=0, destroyed=[],
               owner=cities[0]["owner"] if cities else None, notes=[])
    if not cities:
        res.update(ok=True, reason="no city of another player on the island")
        return res
    owner = cities[0]["owner"]
    grid = read_map(g, island)
    markets, kontors, other, towers = recon(grid)
    res["notes"].append(f"markets {len(markets)} tiles, kontor {len(kontors)} tiles, other buildings {len(other)} "
                        f"tiles, tower candidates {len(towers)}")
    towers_single = [(x, y) for (x, y) in foreign_tiles(grid, "w")
                     if not near_sea(grid, x, y, 2) and not any(grid.get((x + dx, y + dy)) == "w"
                                                                for dx, dy in NEIGHBOURS8)]
    res["notes"].append(f"towers (a lone interior `w`): {towers_single}")
    landings = pick_landings(grid, markets or kontors, towers, 3, standoff)
    if not landings:
        res.update(reason="no beach reaches a market over land outside tower range")
        return res
    if muster_first:
        res["notes"].append(f"gathered {gather(g)}")
    ships_before = my_ships(g)
    troopers = [s for s, v in ships_before.items() if v["soldiers"]]
    if not troopers:
        res.update(reason="no ship carries soldiers")
        return res
    # Land at the best beach; units come ashore on the nearest walkable cell to the SHIP, which can be a pocket
    # (forest, river, wall) with no way to the city. Proof of a way: after the order they move. If they stand,
    # they board again (the ship is within 4.5 tiles) and the next beach is tried.
    goal = (markets or kontors)[0]
    new_ids: list[int] = []
    for bx, by, dist in landings:
        res["notes"].append(f"landing beach {bx},{by} (walk {dist} tiles to a market), troop ships {troopers}")
        new_ids = []
        for edge in (False, True):
            for s in troopers:
                sail_to_beach(g, s, info, bx, by, grid, edge)
            wait_ships(g, troopers)
            new_ids = land_all(g, troopers)
            if new_ids:
                break
        if not new_ids:
            continue
        g.ctl(f"units-attack {island} {goal[0]} {goal[1]} " + " ".join(map(str, new_ids)))
        adv(g, 6)
        have = my_units(g)
        if any(have[u]["moving"] for u in new_ids if u in have):
            break
        res["notes"].append("units stand where they landed (no way from there): boarding again")
        for s in troopers:
            muster(g, s, [u for u in new_ids if u in my_units(g)])
        new_ids = []
    res["units_start"] = len(new_ids)
    if not new_ids:
        res["game_s"] = clock(g.ctl("state")) - t0
        res.update(reason="no beach gave the landed units a way to the city")
        return res
    # War, then everyone attacks the first market (or the Kontor of a city without market).
    g.ctl(f"diplomacy {owner} peace cancel")
    order = ([towers_single[0]] if towers_single else []) + [(x, y) for x, y in markets[:1]] +         [(x, y) for x, y in kontors[:1]]
    alive = list(new_ids)
    gone = 0
    while order and alive and clock(g.ctl("state")) - t0 < max_game_s:
        tx, ty = order.pop(0)
        g.ctl(f"units-attack {island} {tx} {ty} " + " ".join(map(str, alive)))
        for _ in range(60):
            adv(g, 5)
            have = my_units(g)
            alive = [u for u in alive if u in have]
            if not alive:
                break
            now = read_map(g, island).get((tx, ty), "~")
            if now not in "mkbw":   # `x` ruin or empty ground: it fell (a tower may be rebuilt at once)
                res["destroyed"].append((tx, ty))
                break
        res["units_lost"] = len(new_ids) - len(alive)
    info2 = island_info(g, island)
    res["ok"] = owner not in info2["owners"]
    res["reason"] = "island clear" if res["ok"] else ("all units lost" if not alive else "target still stands")
    res["game_s"] = clock(g.ctl("state")) - t0
    res["ships_lost"] = len([s for s in ships_before if s not in my_ships(g)])
    return res


# ---------------------------------------------------------------------------------------------
# claim

def claim(g: Game, island: int, ship: int, mine: str = "gold_mine") -> dict:
    """After the conquest: a Kontor of our own (the ship carries tools 3 t, wood 6 t, 100 gold), then the mine on
    the known deposit. Answers what each step said, so the caller sees where it stopped."""
    info = island_info(g, island)
    steps: list[str] = []
    kind = "gold" if "gold" in mine else "ore"
    dep = next(((x, y) for k, x, y, s in info["deposits"] if k == kind), None)
    steps.append(f"deposit {kind}: {dep}")
    if not info["mine"]:
        sites = g.ctl(f"kontor-sites {ship} {island}")
        oks = [(int(m[1]), int(m[2])) for m in re.finditer(r"^\s+(\d+) (\d+): ok", sites, re.M)]
        if not oks:
            return dict(ok=False, steps=steps + ["no Kontor site: " + sites.strip()[:200]])
        if dep:
            oks.sort(key=lambda p: max(abs(p[0] - dep[0]), abs(p[1] - dep[1])))
        ans = g.ctl(f"found {ship} {island} {oks[0][0]} {oks[0][1]}")
        steps.append(ans.strip())
        adv(g, 60, until_ship=ship)
        g.ctl(f"unload {ship} all")
    if dep:
        # `auto X Y` takes the best place near the deposit (the mine's 1x2 footprint needs a rock face) and
        # lays the road; a plain `build ... X Y` on the deposit's own tile was refused ("no rock face").
        ans = g.ctl(f"build {mine} {island} auto {dep[0]} {dep[1]}")
        steps.append(ans.strip())
        m = re.search(r"built (\d+) of (\d+)", ans)
        return dict(ok=bool(m and int(m[1]) >= 1), steps=steps)
    return dict(ok=False, steps=steps)


# ---------------------------------------------------------------------------------------------
# prepare

PLAN = [
    # (building or action, what for, unlock)
    ("castle", "trains and holds the units (`recruit`, `release`); 3 places seen in the lab", "200 settlers"),
    ("ore_mine", "iron ore for swords and cannons", "120 settlers"),
    ("ore_smelter", "ore to iron", "120 settlers"),
    ("swordsmith", "swords for swordsmen", "200 settlers"),
    ("cannon_foundry", "cannons for cannoneers and ship guns", "400 citizens"),
    ("large_shipyard", "warships (a small yard builds no war ships)", "500 merchants"),
]


def prepare(g: Game, home_island: int, want_units: int = 60, want_cannons_per_ship: int = 8) -> list[dict]:
    """The steps a city needs before it can fight, still open, each with its cost read from `buildings` (gold /
    tools t / wood t / bricks t, running cost a minute) and whether it is unlocked now. The full-game agent does the
    first unlocked open step and calls again next round. Recruiting itself (`recruit ISLAND X Y swordsman N`)
    is the last step and needs weapons in the Kontor: in the lab a castle without them accepted three recruits and
    never finished one. Units cost about 8.8 gold a minute each (281 for 32 units); each needs a ship hold
    (3 holds per trade ship, 8 for the large one), so want_units / 3 ships carry them.
    Open: whether the building stands is read from `production ISLAND` (a castle shows only in `map`)."""
    avail = g.ctl("buildings")
    have = g.ctl(f"production {home_island}")
    grid = read_map(g, home_island)
    steps = []
    for name, what, unlock in PLAN:
        m = re.search(rf"^{name}: \d+, \d+x\d+, (\d+)/(\d+)/(\d+)/(\d+), (\d+)", avail, re.M)
        cost = dict(gold=int(m[1]), tools=int(m[2]), wood=int(m[3]), bricks=int(m[4]), upkeep=int(m[5])) if m else None
        stands = bool(re.search(rf"^{name} at ", have, re.M)) or (name == "castle" and False)
        steps.append(dict(step=name, what=what, unlock=unlock, unlocked=m is not None, cost=cost, done=stands))
    steps.append(dict(step="ships", what=f"{max(1, want_units // 3)} troop ships and warships with "
                      f"{want_cannons_per_ship} cannons: `load SHIP cannons N` at a Kontor, then `arm SHIP`",
                      unlock="-", unlocked=True, cost=dict(gold=0), done=False))
    steps.append(dict(step="recruit", what=f"{want_units} units: `recruit ISLAND X Y swordsman|musketeer|cannoneer N`, "
                      "then `release`; keep the castle near a pier so units can board (they board within 4.5 tiles "
                      "of the ship, only when a walkable way leads there)", unlock="weapons in stock",
                      unlocked=True, cost=dict(gold=0, upkeep=int(8.8 * want_units)), done=False))
    return steps


# ---------------------------------------------------------------------------------------------
# CLI

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", default=SAVE)
    ap.add_argument("--island", type=int, default=5)
    ap.add_argument("--no-war", action="store_true", help="only read the island and plan the landing")
    a = ap.parse_args()
    if not a.save:
        ap.error("give the savegame to test on with --save or in O1602_WAR_SAVE")
    g = LoadedGame(a.save)
    try:
        if a.no_war:
            info = island_info(g, a.island)
            grid = read_map(g, a.island)
            markets, kontors, other, towers = recon(grid)
            print(json.dumps(info))
            print("markets", markets, "towers?", towers)
            print("landings", pick_landings(grid, markets or kontors, towers))
        else:
            print(json.dumps(conquer(g, a.island), indent=1))
    finally:
        g.close()


if __name__ == "__main__":
    main()
