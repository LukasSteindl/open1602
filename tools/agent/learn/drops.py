#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""How steady a town is: the collapses in the timelines of gate runs.

A collapse is half an hour in which the settlers and citizens of a world fall by a quarter or more (from 80 up).
The cause is read from the timeline's `why` at the end of that half hour: cloth below 90 %, food below 90 %, else
unknown. The final score swings by chance; the number of collapses says more directly whether a change made the
supply steadier.

    python -I tools/agent/learn/drops.py gates/e2-default.json gates/f1-cloth30.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def collapses(result: dict) -> list[tuple[str, str]]:
    out = []
    tl = result.get("timeline", [])
    for a, b in zip(tl, tl[1:]):
        before, after = a["settlers"] + a["citizens"], b["settlers"] + b["citizens"]
        if before >= 80 and after < 0.75 * before:
            why = b.get("why", "")
            cloth = re.search(r"cloth (\d+)%", why)
            food = re.search(r"food (\d+)%", why)
            cause = "cloth" if cloth and int(cloth[1]) < 90 else "food" if food and int(food[1]) < 90 else "?"
            out.append((b["time"], cause))
    return out


def main() -> int:
    print(f"{'file':<28} {'score':>6} {'dead':>4} {'collapses':>9} {'cloth':>5} {'food':>4} {'?':>3} "
          f"{'citizens':>8} {'merchants':>9}")
    for name in sys.argv[1:]:
        data = json.loads(Path(name).read_text(encoding="utf-8"))
        results = data["results"]
        events = [e for r in results for e in collapses(r)]
        ok = [r for r in results if str(r.get("note", "")).startswith("ok") and r.get("money", 0) >= 0]
        score = sum(r.get("score", 0.0) for r in ok) / len(results)
        print(f"{Path(name).stem:<28} {score:>6.2f} {len(results) - len(ok):>4} {len(events):>9} "
              f"{sum(1 for e in events if e[1] == 'cloth'):>5} {sum(1 for e in events if e[1] == 'food'):>4} "
              f"{sum(1 for e in events if e[1] == '?'):>3} {sum(r.get('citizens', 0) for r in results):>8} "
              f"{sum(r.get('merchants', 0) for r in results):>9}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
