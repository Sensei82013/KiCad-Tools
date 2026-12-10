"""drcdiff.py base.json new.json -- show violations in new that aren't in base (by type+desc+pos)"""
import json, sys, collections
def key(v):
    return (v["type"], tuple(sorted((i.get("description",""), round(i["pos"]["x"],2), round(i["pos"]["y"],2)) for i in v["items"])))
B = json.load(open(sys.argv[1])); N = json.load(open(sys.argv[2]))
bk = collections.Counter(key(v) for v in B["violations"])
new = []
for v in N["violations"]:
    k = key(v)
    if bk[k] > 0: bk[k] -= 1
    else: new.append(v)
print("new violations:", len(new), collections.Counter(v["type"] for v in new))
skip = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else set()
for v in new:
    if v["type"] in skip: continue
    print(" ", v["type"], "|", " / ".join(f'{i["description"][:70]} @({i["pos"]["x"]:.2f},{i["pos"]["y"]:.2f})' for i in v["items"]))
ub = collections.Counter(i["items"][0]["description"].split("[")[1].split("]")[0] for i in B["unconnected_items"] if "[" in i["items"][0]["description"])
un = collections.Counter(i["items"][0]["description"].split("[")[1].split("]")[0] for i in N["unconnected_items"] if "[" in i["items"][0]["description"])
print("unconnected base", sum(ub.values()), "new", sum(un.values()))
print("  delta:", {k: un[k]-ub[k] for k in set(ub)|set(un) if un[k] != ub[k]})
