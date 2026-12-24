"""Draws the SVG figures in the README, one for each GitHub theme, and checks the README's numbers.

    python showcase/figures.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
evidence = json.loads((ROOT / "docs" / "evidence.json").read_text(encoding="utf8"))
ci = json.loads((ROOT / "docs" / "ci.json").read_text(encoding="utf8"))
SANS, SERIF = "Segoe UI,Helvetica,Arial,sans-serif", "Georgia,serif"
THEMES = {
    "dark": dict(card="#1d080e", edge="#4a2028", text="#faf1ea", muted="#cdb2ab", rose="#f0b9a3", wax="#f0566f", bare="#7d5a5c"),
    "light": dict(card="#fdf6f1", edge="#e5cbc0", text="#2a0c13", muted="#7a5a57", rose="#a85a43", wax="#a3182f", bare="#c9aaa3"),
}
raw = [v for lib in evidence["survival"]["raw"].values() for v in lib.values()]
ours = [v for lib in evidence["survival"]["colpass"].values() for v in lib.values()]
tours, cost, verdicts, registry = (evidence[k] for k in ("tours", "cost", "verdicts", "registry"))


def save(name, height, label, draw):
    for theme, c in THEMES.items():
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" '
               f'aria-label="{label}">{draw(c)}</svg>\n')
        (ROOT / "assets" / f"{name}-{theme}.svg").write_text(svg, encoding="utf8", newline="\n")


cards = [(f"{raw.count('kept')} of {len(raw)}", "cases where a bare library keeps the unit", "muted"),
         (f"{len(ours)} of {len(ours)}", "kept or refused with colpass", "rose"),
         (f"{tours['intact']} of {tours['borders']}", "engine crossings intact", "wax"),
         (f"{ci['total']:,}", "test runs, none failing", "rose")]


def stats(c):
    out = ""
    for i, (value, label, color) in enumerate(cards):
        x = 6 + i * 299
        out += (f'<rect x="{x}" y="6" width="291" height="158" rx="14" fill="{c["card"]}" stroke="{c["edge"]}"/>'
                f'<circle cx="{x + 145}" cy="6" r="5" fill="{c[color]}"/>'
                f'<text x="{x + 145}" y="86" text-anchor="middle" font-family="{SERIF}" font-size="46" fill="{c[color]}">{value}</text>'
                f'<text x="{x + 145}" y="128" text-anchor="middle" font-family="{SANS}" font-size="15.5" fill="{c["muted"]}">{label}</text>')
    return out


save("stats", 170, ", ".join(f"{v} {l}" for v, l, _ in cards), stats)


def bars(c):
    most = max(cost[lib][k] for lib in ("pandas", "polars") for k in ("bare", "ours"))
    out = f'<rect x="1" y="1" width="1198" height="250" rx="14" fill="{c["card"]}" stroke="{c["edge"]}"/>'
    for x, k, text in ((250, "bare", "library alone"), (430, "rose", "through colpass")):
        out += (f'<rect x="{x}" y="30" width="14" height="14" rx="3" fill="{c[k]}"/>'
                f'<text x="{x + 24}" y="43" font-family="{SANS}" font-size="17" fill="{c["muted"]}">{text}</text>')
    for i, (lib, name) in enumerate((("pandas", "pandas"), ("polars", "Polars"))):
        y = 76 + i * 84
        out += f'<text x="60" y="{y + 34}" font-family="{SANS}" font-size="21" fill="{c["text"]}">{name}</text>'
        for k, (key, color) in enumerate((("bare", "bare"), ("ours", "rose"))):
            w = cost[lib][key] / most * 780
            out += (f'<rect x="250" y="{y + k * 28}" width="{w:.0f}" height="21" rx="3" fill="{c[color]}"/>'
                    f'<text x="{262 + w:.0f}" y="{y + 16 + k * 28}" font-family="{SANS}" font-size="16" fill="{c["text"]}">{cost[lib][key]:.1f} ms</text>')
    return out


save("cost", 252, "Median time to stack, add and aggregate two million rows", bars)

# The README is written by hand, so every number in it is looked up here.
words = {"file": "write and read", "select": "select", "rename": "rename", "filter": "filter", "join": "join", "agg": "sum by group",
         "product": "multiply", "mixed": "stack kg on lb"}
readme = (ROOT / "README.md").read_text(encoding="utf8")
survival = evidence["survival"]
wanted = [f"{raw.count('kept')} of {len(raw)}", f"{raw.count('lost')} lost it", f"{tours['tours']} orders", f"{tours['borders']} crossings",
          f"{verdicts['pairs']} ordered pairs", f"{registry['units']:,} units", f"{registry['currencies']} currency codes",
          f"{ci['total']:,} test runs", f"{evidence['demo']['naive']:.2f}", f"{evidence['demo']['fixed']:.2f}",
          f"{evidence['demo']['too_high_percent']:.0f}% too high", evidence["demo"]["error"].split(". ")[0], evidence["cost"]["passport"],
          f"{len(evidence['cost']['passport'].encode())} bytes", f"{cost['pandas']['extra']:.1f} ms on pandas",
          f"{cost['polars']['extra']:.1f} ms on Polars", f"{cost['import_ms']:.0f} ms", f"{cost['first_unit_ms']:.0f} ms", ci["url"]]
for op in survival["operations"]:
    cells = [survival["raw"][lib][op] for lib in ("pandas", "polars", "duckdb", "pyarrow")] + [survival["colpass"]["pandas"][op]]
    assert len({survival["colpass"][lib][op] for lib in survival["colpass"]}) == 1, op
    wanted.append(f"| {words[op]} | " + " | ".join(cells) + " |")
missing = [w for w in wanted if w not in readme]
if missing:
    sys.exit("The README does not say:\n" + "\n".join(missing))
print(f"{len(wanted)} statements in the README match the evidence")
