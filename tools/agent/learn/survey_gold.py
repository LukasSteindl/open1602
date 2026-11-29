"""Where the gold lies: after the agent has chosen its home, the ship sails to every island of the world, the
nearest first, and explores it (what a player's ship can do); then the islands' list is printed with the known
deposits and whose cities stand there. One line of JSON per world."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import full_agent as fa  # noqa: E402
from rule_agent import Game  # noqa: E402

seed = int(sys.argv[1])
g = Game(0, seed)
ag = fa.Agent(g, fa.clamp(fa.defaults()), seed, 8.0, False, None)
out = {"seed": seed}


def clock() -> int:
    m = re.search(r"time (\d+):(\d+):(\d+)", g.ctl("state"))
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])


def line_of(i: int) -> str:
    return next((ln for ln in g.ctl("islands").splitlines() if ln.startswith(f"island {i}:")), "")


try:
    assert ag.choose_home()
    ship = ag.ship
    todo = {}
    for m in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), (\w+),", g.ctl("islands")):
        i, x, y, w, h = (int(m[k]) for k in range(1, 6))
        todo[i] = (x, y, w, h)
    t0 = clock()
    failed = []
    while todo:
        sm = re.search(rf"ship {ship} .*? at world (\d+),(\d+)", g.ctl("ships"))
        if not sm:
            out["note"] = "ship lost"
            break
        sx, sy = int(sm[1]), int(sm[2])
        i = min(todo, key=lambda k: max(abs(todo[k][0] + todo[k][2] // 2 - sx), abs(todo[k][1] + todo[k][3] // 2 - sy)))
        x, y, w, h = todo.pop(i)
        if "unknown" not in line_of(i) and ", discovered" in line_of(i):
            continue
        # the edge of the island's rectangle on the ship's side first, then the others
        edges = sorted([(x + 1, y + h // 2), (x + w - 2, y + h // 2), (x + w // 2, y + 1), (x + w // 2, y + h - 2)],
                       key=lambda e: max(abs(e[0] - sx), abs(e[1] - sy)))
        done = False
        for tx, ty in edges:
            g.ctl(f"ship-move {ship} {tx} {ty}")
            for _ in range(40):
                ag.advance(15)
                if re.search(rf"ship {ship} [^\n]*idle", g.ctl("ships")):
                    break
            if not g.ctl(f"explore {ship}").startswith("error"):
                for _ in range(12):
                    ag.advance(20)
                    if "unknown" not in line_of(i):
                        break
                done = True
                break
        if not done:
            failed.append(i)
    out["failed"] = failed
    out["took_min"] = (clock() - t0) // 60
    out["home"] = ag.island
    isl = []
    for m in re.finditer(r"island (\d+): world (\d+),(\d+) size (\d+)x(\d+), (\w+), ([a-z ]+), crops:([^;\n]*); "
                         r"cities of:([^;\n]*)(?:; known deposits:(.*))?", g.ctl("islands")):
        dep = re.findall(r"(gold|ore) at (\d+),(\d+) \((big|small)\)", m[10] or "")
        isl.append({"i": int(m[1]), "size": [int(m[4]), int(m[5])], "climate": m[6], "seen": m[7].strip(), "crops": m[8].strip(),
                    "cities": m[9].strip(), "deposits": dep})
    out["islands"] = isl
    out["players"] = [ln.strip()[:70] for ln in g.ctl("diplomacy").splitlines() if re.match(r"\s+\d+:", ln)]
finally:
    g.close()
print("SURVEY " + json.dumps(out))
