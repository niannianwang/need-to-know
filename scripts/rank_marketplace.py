"""Rank SUBLET marketplace listings by how many builders acquired them.

The marketplace page only sorts by points, which mix in price and bonuses.
This counts people instead: save the marketplace page as text (select all,
copy, paste into a file) and run:

    python scripts/rank_marketplace.py page.txt docs/marketplace_ranking.csv
"""
import csv
import re
import sys


def parse(lines):
    rows = []
    for i, line in enumerate(lines):
        m = re.match(r"^(\d+) builders? acquired$", line.strip())
        if not m:
            continue
        seller = title = None
        for j in range(i - 1, max(0, i - 40), -1):
            if seller is None and lines[j].startswith("By "):
                seller = lines[j][3:].strip()
            if lines[j].startswith("Added "):
                title = lines[j + 1].strip()
                break
        rows.append({"builders_acquired": int(m.group(1)), "seller": seller, "listing": title})
    rows.sort(key=lambda r: -r["builders_acquired"])
    prev, rank = None, 0
    for idx, r in enumerate(rows, 1):  # ties share a rank: 1, 2, 2, 2, 5
        if r["builders_acquired"] != prev:
            rank, prev = idx, r["builders_acquired"]
        r["rank"] = rank
    return rows


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    rows = parse(open(src, encoding="utf-8").read().splitlines())
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["rank", "builders_acquired", "seller", "listing"])
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} listings ranked -> {dst}")
    for r in rows[:5]:
        print(f'{r["rank"]:>3}  {r["builders_acquired"]:>3}  {r["seller"]}  {r["listing"][:60]}')
