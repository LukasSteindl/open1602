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
        "c": "101,202,303,404,505,606,707,808,909,1010,1111,1212,1313,1414,1515,1616"}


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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name", nargs="+", help="the name the runs are stored under (with --show: several)")
    ap.add_argument("--show", action="store_true", help="only print the stored runs")
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--agent", default="full_agent")
    ap.add_argument("--workers", type=int, default=16, help="games at the same time (1.4 GB each)")
    ap.add_argument("--jitter", action="store_true", help="the old way: the same sixteen worlds, min_money moved")
    args = ap.parse_args()
    if args.show:
        for name in args.name:
            print(summary(name))
        return 0
    name, sets = args.name[0], args.name[1:]
    for floor in (FLOORS if args.jitter else SETS):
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
