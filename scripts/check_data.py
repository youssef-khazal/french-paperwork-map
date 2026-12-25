"""Recompute every number shown on the page and in the README from the published files.

    python scripts/check_data.py
"""
import collections
import json
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
load = lambda name: json.loads((SITE / name).read_text(encoding="utf-8"))
guides, links, paths, topics, english = map(load, ("guides.json", "links.json", "paths.json", "topics.json", "english.json"))
EXPORT = "2026-10-25"

n = len(guides)
index = {g[0]: i for i, g in enumerate(guides)}
edges = [(row[0], b) for row in links for b in row[1:]]
near = collections.defaultdict(set)
for a, b in edges:
    near[a].add(b)
    near[b].add(a)


def distances(start):
    seen, queue = {start: 0}, collections.deque([start])
    while queue:
        u = queue.popleft()
        for v in near[u]:
            if v not in seen:
                seen[v] = seen[u] + 1
                queue.append(v)
    return seen


facts = {
    "guides": n,
    "links": len(edges),
    "areas": sum(len(t) == 1 for t in topics),
    "topics": sum(len(t) == 3 for t in topics),
    "words": sum(g[5] for g in guides),
    "life events": len(paths),
}
area, size = collections.Counter(g[3] for g in guides if g[3] >= 0).most_common(1)[0]
facts["largest area"] = f"{topics[area][0]}: {size} guides ({size / n:.0%})"
target, count = collections.Counter(b for _, b in edges).most_common(1)[0]
facts["most linked guide"] = f"{guides[target][1]}: {count}"
longest = max(guides, key=lambda g: g[5])
facts["longest guide"] = f"{longest[1]}: {longest[5]:,} words"
updated = sum("2026" <= g[6] <= EXPORT for g in guides)
facts["updated in 2026"] = f"{updated} ({updated / n:.0%})"
parent = next(p for p in paths if guides[p[0]][0] == "F16225")
steps = {s[0] for s in parent[2]}
facts["'Je deviens parent'"] = f"{len(steps)} guides, {len({guides[j][3] for j in steps} - {-1})} areas"
facts["pigeons to jacuzzi"] = f"{distances(index['F34920'])[index['F31475']]} links"

main_group = distances(index["F34920"])
total = pairs = far = 0
for i in main_group:
    d = distances(i)
    total += sum(d.values())
    pairs += len(d) - 1
    far = max(far, max(d.values()))
facts["largest connected group"] = f"{len(main_group)} guides, {total / pairs:.2f} links apart on average, {far} at most"

titles = dict(english)
assert all(g[0] in titles for g in guides), "a guide has no English title"
assert len({titles[g[0]] for g in guides}) == n, "two guides share an English title"
assert all(0 <= a < n and 0 <= b < n and a != b for a, b in edges)
for name, value in facts.items():
    print(f"{name:26} {value}")
