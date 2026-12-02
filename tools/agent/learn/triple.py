#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A configuration of an agent played three times over the sixteen worlds, with a number jittered that should
not matter: the measure to judge a change by.

One run of sixteen worlds is good to about +-3 points of mean score: the purse's floor at 1,990 or 2,010 instead
of 2,000 moved the mean from 15.8 to 12.3 and to 19.0 (2026-11-20). So a change is played three times, on three sets of
sixteen different worlds (48 games, about 4 minutes; at first with `min_money` jittered on the same sixteen,
which repeats the same game on many worlds), and judged by the average of the three means, the
worlds that end bankrupt and the collapses (drops.py). Even so the average carries about +-2: only clear
differences count, and a change that is right by its mechanism may be kept on that ground alone, said as such.

    python -I tools/agent/learn/triple.py r0                       # the agent as it is
    python -I tools/agent/learn/triple.py r1-cloth cloth_hold=80   # one number changed
    python -I tools/agent/learn/triple.py --show r0 r1-cloth       # the stored runs side by side

The results go to gates/NAME-a.json, -b.json, -c.json (with --jitter: -1990.json, -2000.json, -2010.json).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from drops import collapses  # noqa: E402

FLOORS = (1990, 2000, 2010)   # the first way (--jitter): the same sixteen worlds, the purse's floor moved
# The second way (the default since 2026-11-20, 13:40): three sets of sixteen different worlds. The jittered runs
# turned out not to be independent: a world far above the floor plays the same game three times.
SETS = {"a": "42,7,1602,11,23,99,314,2718,5,13,77,123,256,500,999,4242",
        "b": "3,8,21,34,55,89,144,233,377,610,987,1597,2584,4181,6765,10946",
        "c": "101,202,303,404,505,606,707,808,909,1010,1111,1212,1313,1414,1515,1616",
        # Three more sets since 2026-11-30: one run of 48 worlds does not show a change below about eight points.
        "d": "17,29,31,37,41,43,47,53,59,61,67,71,73,79,83,97",
        "e": "1009,1013,1019,1021,1031,1033,1039,1049,1051,1061,1063,1069,1087,1091,1093,1097",
        "f": "2003,2011,2017,2027,2029,2039,2053,2063,2069,2081,2083,2087,2089,2099,2111,2113"}


def summary(name: str) -> str:
    means, dead, games, events = [], 0, 0, []
    people = dict.fromkeys(("settlers", "citizens", "merchants", "aristocrats"), 0)
    parts = [k for k in SETS if (HERE / "gates" / f"{name}-{k}.json").exists()] or list(FLOORS)
    for floor in parts:
        path = HERE / "gates" / f"{name}-{floor}.json"
        if not path.exists():
            continue
        results = json.loads(path.read_text(encoding="utf-8"))["results"]
        alive = [r for r in results if str(r.get("note", "")).startswith("ok") and r.get("money", 0) >= 0]
        means.append(sum(r.get("score", 0.0) for r in alive) / len(results))
        dead += len(results) - len(alive)
        games += len(results)
        events += [e for r in results for e in collapses(r)]
        for k in people:
            people[k] += sum(r.get(k, 0) for r in alive)
    if not means:
        return f"{name}: no runs stored"
    by = {cause: sum(1 for e in events if e[1] == cause) for cause in ("cloth", "food", "?")}
    return (f"{name:<18} mean {sum(means) / len(means):6.2f} ({' '.join(f'{m:.1f}' for m in means)})  "
            f"dead {dead}/{games}  collapses {len(events)} (cloth {by['cloth']}, food {by['food']}, ? {by['?']})  "
            + "  ".join(f"{k} {v}" for k, v in people.items()))


def ledger(name: str, top: int = 6) -> str:
    """Where the game hours of the stored runs went: per class the houses would rise to, what the step waited for
    (the agents' ledger), and when the steps of the ladder were reached."""
    results = [r for k in SETS for path in [HERE / "gates" / f"{name}-{k}.json"] if path.exists()
               for r in json.loads(path.read_text(encoding="utf-8"))["results"]]
    if not results:
        return f"{name}: no runs stored"
    hours: dict[str, dict[str, float]] = {}
    for r in results:
        for key, seconds in (r.get("ledger") or {}).items():
            stage, what = key.split(" | ", 1)
            hours.setdefault(stage, {})[what] = hours.setdefault(stage, {}).get(what, 0.0) + seconds / 3600
    lines = [f"{name}: {len(results)} games"]
    steps = ("bricks", "100 settlers", "tavern", "school", "citizens", "150 citizens", "church", "bathhouse",
             "merchants", "college", "theatre", "aristocrats", "colony", "colony goods", "ship lost", "bakery",
             "bread line", "world known", "tailor", "gold claimed", "gold mine", "jewellery", "ships off the gold",
             "gold attacked", "gold lost", "material lock", "ore mine", "toolmaker", "ore dug out", "felled for houses")
    for step in steps:
        at = sorted(int(t.split(":")[0]) * 60 + int(t.split(":")[1][:2]) for r in results
                    for t in [(r.get("marks") or {}).get(step)] if t)
        if at:
            mid = at[len(at) // 2]
            lines.append(f"  {step:<13} on {len(at):>2} worlds, median {mid // 60}:{mid % 60:02d}, first {at[0] // 60}:{at[0] % 60:02d}")
    for stage in ("settlers", "citizens", "merchants", "aristocrats", "top"):
        if stage in hours:
            total = sum(hours[stage].values())
            lines.append(f"  the step up to {stage}: {total:.0f} game hours waited for")
            for what, h in sorted(hours[stage].items(), key=lambda kv: -kv[1])[:top]:
                lines.append(f"      {h:6.1f} h  {what}")
    # what the towns made themselves of what they used, over the half-hour samples with settlers or more
    made: dict[str, list[float]] = {}
    for r in results:
        for t in r.get("timeline") or []:
            if t.get("settlers", 0) + t.get("citizens", 0) + t.get("merchants", 0) + t.get("aristocrats", 0) > 0:
                for good, (own, use) in (t.get("flow") or {}).items():
                    made.setdefault(good, [0.0, 0.0])
                    made[good][0] += own
                    made[good][1] += use
    if made:
        lines.append("  made by the towns themselves, of what they used (t/min, mean of the samples): " + ", ".join(
            f"{good} {own / max(use, 0.01):.0%}" for good, (own, use) in made.items() if use > 0))
    # what the colony waited for at the end of each game
    waits: dict[str, int] = {}
    for r in results:
        last = ((r.get("timeline") or [{}])[-1]).get("colony")
        if last:
            waits[last.split(",")[0]] = waits.get(last.split(",")[0], 0) + 1
    if waits:
        lines.append("  the colony at the end: " + "; ".join(
            f"{n} worlds: {what}" for what, n in sorted(waits.items(), key=lambda kv: -kv[1])))
    waits = {}
    for r in results:
        last = ((r.get("timeline") or [{}])[-1]).get("bread")
        if last:
            key = re.sub(r"\d+(\.\d+)?", "N", last)
            waits[key] = waits.get(key, 0) + 1
    if waits:
        lines.append("  the bread at the end: " + "; ".join(
            f"{n} worlds: {what}" for what, n in sorted(waits.items(), key=lambda kv: -kv[1])))
    waits = {}
    for r in results:
        last = ((r.get("timeline") or [{}])[-1]).get("jewel")
        if last:
            key = re.sub(r"\d+(\.\d+)?", "N", last)
            waits[key] = waits.get(key, 0) + 1
    if waits:
        lines.append("  the gold at the end: " + "; ".join(
            f"{n} worlds: {what}" for what, n in sorted(waits.items(), key=lambda kv: -kv[1])))
    waits = {}
    for r in results:
        last = ((r.get("timeline") or [{}])[-1]).get("tools")
        if last:
            key = re.sub(r"\d+(\.\d+)?", "N", last)
            waits[key] = waits.get(key, 0) + 1
    if waits:
        lines.append("  the tool chain at the end: " + "; ".join(
            f"{n} worlds: {what}" for what, n in sorted(waits.items(), key=lambda kv: -kv[1])))
    locked = sorted(((r.get("timeline") or [{}])[-1].get("lock") or ["", 0])[1] for r in results)
    if locked and locked[-1]:
        lines.append(f"  building material locked: {sum(1 for m in locked if m)} worlds, median {locked[len(locked) // 2]} "
                     f"minutes of a game, most {locked[-1]}")
    # the gold a minute by kind, for towns of settlers and for towns with citizens or more
    for label, pick in (("settlers at most", lambda t: t.get("settlers", 0) > 0 and t.get("citizens", 0) + t.get("merchants", 0) == 0),
                        ("citizens or more", lambda t: t.get("citizens", 0) + t.get("merchants", 0) > 0)):
        rows = [t for r in results for t in r.get("timeline") or [] if len(t.get("gold") or []) == 4 and pick(t)]
        if rows:
            taxes, running, sales, bought = (sum(t["gold"][k] for t in rows) / len(rows) for k in range(4))
            purse = sorted(t["money"] for t in rows)[len(rows) // 2]
            lines.append(f"  gold a minute, towns of {label} ({len(rows)} samples): taxes {taxes:.0f}, running costs "
                         f"{running:.0f}, sales {sales:.0f}, purchases {bought:.0f}; median purse {purse}")
    return "\n".join(lines)


def pairs(first: str, second: str) -> str:
    """Two stored runs world by world (the games are deterministic: a world the change never touched comes out
    the same): every world whose score differs, with the colony's state and marks of the second run."""
    def load(name: str) -> dict:
        return {r["seed"]: r for k in SETS for path in [HERE / "gates" / f"{name}-{k}.json"] if path.exists()
                for r in json.loads(path.read_text(encoding="utf-8"))["results"]}
    a, b = load(first), load(second)
    rows = []
    for seed in sorted(set(a) & set(b)):
        ra, rb = a[seed], b[seed]
        marks = rb.get("marks") or {}
        last = (rb.get("timeline") or [{}])[-1]
        rows.append((rb["score"] - ra["score"], seed, ra["score"], rb["score"], (rb.get("note") or "")[:22],
                     (last.get("colony") or "")[:46], marks.get("colony"), marks.get("colony goods"), marks.get("ship lost")))
    lines = [f"{first} -> {second}: {len(rows)} worlds, {sum(1 for r in rows if abs(r[0]) <= 0.01)} identical, "
             f"sum of the differences {sum(r[0] for r in rows):+.1f}"]
    if len(rows) > 1:
        # The judge of a change: the same worlds under both rules. Mean difference per world and its standard
        # error; a mean within two standard errors of zero is not told apart from chance.
        diffs = [r[0] for r in rows]
        mean = sum(diffs) / len(diffs)
        error = (sum((d - mean) ** 2 for d in diffs) / (len(diffs) - 1)) ** 0.5 / len(diffs) ** 0.5
        lines.append(f"  mean difference per world {mean:+.2f}, standard error {error:.2f} ({mean / error if error else 0:+.1f} "
                     f"errors from zero); better on {sum(1 for d in diffs if d > 0.01)}, worse on "
                     f"{sum(1 for d in diffs if d < -0.01)}")
    for r in sorted(rows):
        if abs(r[0]) > 0.01:
            lines.append(f"  {r[1]:5d} {r[2]:6.1f} -> {r[3]:6.1f} {r[4]:22s}| {r[5]:46s} colony {r[6]} goods {r[7]} "
                         f"ship lost {r[8]}")
    with_colony = [r for r in rows if r[6]]
    if with_colony:
        lines.append(f"  worlds with a colony: {len(with_colony)}, mean difference "
                     f"{sum(r[0] for r in with_colony) / len(with_colony):+.1f}; the others changed by "
                     f"{sum(r[0] for r in rows if not r[6]):+.1f} together")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name", nargs="+", help="the name the runs are stored under (with --show: several)")
    ap.add_argument("--show", action="store_true", help="only print the stored runs")
    ap.add_argument("--pairs", action="store_true", help="compare two stored runs world by world: --pairs A B")
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--agent", default="full_agent")
    ap.add_argument("--workers", type=int, default=16, help="games at the same time (1.4 GB each)")
    ap.add_argument("--jitter", action="store_true", help="the old way: the same sixteen worlds, min_money moved")
    ap.add_argument("--ledger", action="store_true", help="print where the game hours of the stored runs went")
    args = ap.parse_args()
    if args.pairs:
        print(pairs(args.name[0], args.name[1]))
        return 0
    if args.ledger:
        for name in args.name:
            print(ledger(name))
        return 0
    if args.show:
        for name in args.name:
            print(summary(name))
        return 0
    name, sets = args.name[0], args.name[1:]
    for floor in (FLOORS if args.jitter else SETS):
        if (HERE / "gates" / f"{name}-{floor}.json").exists():
            continue   # stored already: a run of 48 is extended to 96 by its name, a set is repeated by deleting it
        cmd = [sys.executable, "-I", str(HERE / "gate.py"), "--agent", args.agent, "--hours", str(args.hours),
               "--workers", str(args.workers), "--out", str(HERE / "gates" / f"{name}-{floor}.json")]
        cmd += ["--set", f"min_money={floor}"] if args.jitter else ["--seeds", SETS[floor]]
        for item in sets:
            cmd += ["--set", item]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    print(summary(name) + (f"  [{' '.join(sets)}]" if sets else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
