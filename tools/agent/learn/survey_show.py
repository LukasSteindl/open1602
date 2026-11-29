"""Print the gold survey: per world where gold lies and whose cities stand on that island; then the totals."""
import collections
import json
import sys

rows = []
for ln in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if ln.startswith("SURVEY "):
        rows.append(json.loads(ln[7:]))
kinds = collections.Counter()
for d in sorted(rows, key=lambda r: r["seed"]):
    gold = [(i["i"], i["size"], i["climate"], i["cities"], [x for x in i["deposits"] if x[0] == "gold"]) for i in d["islands"]
            if any(x[0] == "gold" for x in i["deposits"])]
    unknown = [i["i"] for i in d["islands"] if "unknown" in i["crops"]]
    kind = "no gold found"
    if any(i[0] == d["home"] for i in gold):
        kind = "gold at home"
    elif any(i[3] == "nobody" for i in gold):
        kind = "gold on a free island"
    elif any("6" in i[3].split() and len(i[3].split()) == 1 for i in gold):
        kind = "gold on a natives' island"
    elif gold:
        kind = "gold only where a computer player has a city"
    kinds[kind] += 1
    print(d["seed"], "home", d["home"], "took", d.get("took_min"), "min, not explored", unknown, d.get("note") or "", "|", kind, "|",
          [(i[0], i[1], i[2], "cities " + i[3], [(x[3]) for x in i[4]]) for i in gold])
print(len(rows), "worlds:", dict(kinds))
if rows:
    print(rows[0]["players"])
