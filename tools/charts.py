"""Write the static charts on the project pages from the analysis repositories' reports.

    python3 tools/charts.py ../national-parks-visitation-analysis ../what-breaks-linux ../what-gets-fixed

Charts are plain SVG that take their colors from the page, so they follow the theme and need no script.
"""
from pathlib import Path
import csv
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
W, H, LEFT, RIGHT, TOP, BOTTOM = 860, 420, 72, 150, 20, 56


def rows(path):
    return [{k: float(v) if v.replace(".", "", 1).replace("-", "", 1).replace("e", "", 1).isdigit() else v for k, v in r.items()} for r in csv.DictReader(open(path))]


class Chart:
    def __init__(self, title, x, y, unit="%"):
        self.x0, self.x1, (self.y0, self.y1), self.unit = x[0], x[1], y, unit
        self.parts = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{title}">']

    def px(self, x): return LEFT + (x - self.x0) / (self.x1 - self.x0) * (W - LEFT - RIGHT)
    def py(self, y): return TOP + (self.y1 - y) / (self.y1 - self.y0) * (H - TOP - BOTTOM)

    def grid(self, values):
        for v in values:
            y = self.py(v)
            self.parts.append(f'<line class="chart-grid" x1="{LEFT}" x2="{W - RIGHT}" y1="{y:.1f}" y2="{y:.1f}"/><text class="chart-label" x="{LEFT - 10}" y="{y + 6:.1f}" text-anchor="end">{str(v).replace("-", "−")}{self.unit}</text>')
        return self

    def ticks(self, labels):
        for v, label in labels:
            self.parts.append(f'<text class="chart-label" x="{self.px(v):.1f}" y="{H - 14}" text-anchor="middle">{label}</text>')
        return self

    def line(self, points, kind, label="", shift=0):
        path = " ".join(f"{'M' if i == 0 else 'L'}{self.px(x):.1f} {self.py(y):.1f}" for i, (x, y) in enumerate(points))
        self.parts.append(f'<path class="line {kind}" d="{path}"/>')
        if label:
            x, y = points[-1]
            self.parts.append(f'<text class="end {kind}" x="{self.px(x) + 12:.1f}" y="{self.py(y) + 6 + shift:.1f}">{label}</text>')
        return self

    def band(self, low, high):
        points = [*low, *reversed(high)]
        self.parts.append(f'<path class="band" d="{" ".join(f"{chr(77) if i == 0 else chr(76)}{self.px(x):.1f} {self.py(y):.1f}" for i, (x, y) in enumerate(points))}Z"/>')
        return self

    def done(self): return "".join(self.parts) + "</svg>"


def put(page, name, svg):
    text = page.read_text()
    start, end = f"<!-- {name} -->", f"<!-- /{name} -->"
    head, rest = text.split(start); _, tail = rest.split(end)
    page.write_text(head + start + svg + end + tail)


def parks(repo):
    page, reports = ROOT / "projects/beyond-the-crowds/index.html", repo / "reports"
    errors = rows(reports / "forecast_errors_by_year.csv")
    chart = Chart("Median forecast miss each year from 2008 to 2025 for the model and for last year's value", (2008, 2025), (10, 24)).grid([10, 15, 20]).ticks([(2008, 2008), (2012, 2012), (2016, 2016), (2020, 2020), (2025, 2025)])
    for key, kind, label, shift in (("same_month_last_year", "quiet", "Last year", 0), ("boosting", "main", "Model", 6)):
        before = [(r["target_year"], r[key] * 100) for r in errors if r["target_year"] < 2020]
        after = [(r["target_year"], r[key] * 100) for r in errors if r["target_year"] > 2022]
        chart.line(before, kind).line(after, kind, label, shift)
    put(page, "forecast-chart", chart.done())
    recovery, placebo = rows(reports / "recovery.csv"), rows(reports / "recovery_placebos.csv")
    ages = range(1, 7)
    chart = Chart("Median change from the three-year base for 2020 to 2025, against 33 earlier periods", (1, 6), (-40, 25)).grid([-40, -20, 0, 20])
    ends = {a: [r["median_gap"] * 100 for r in placebo if r["years_after"] == a] for a in ages}
    chart.band([(a, min(ends[a])) for a in ages], [(a, max(ends[a])) for a in ages]).ticks([(a, 2019 + a) for a in ages])
    chart.line([(r["years_after"], r["median_gap"] * 100) for r in recovery], "main", "After 2019")
    chart.parts.append(f'<text class="end quiet" x="{chart.px(6) + 12:.0f}" y="{chart.py(10):.0f}">Earlier</text><text class="end quiet" x="{chart.px(6) + 12:.0f}" y="{chart.py(10) + 28:.0f}">periods</text>')
    put(page, "recovery-chart", chart.done())


def kernel(repo):
    page, reports = ROOT / "projects/what-breaks-linux/index.html", repo / "reports"
    results = rows(reports / "forecast_results.csv")
    chart = Chart("Share of later-fixed changes found in the riskiest fifth, by test year", (2020, 2025), (0, 70)).grid([0, 20, 40, 60]).ticks([(y, y) for y in range(2020, 2026)])
    chart.line([(2020, 20), (2025, 20)], "quiet", "At random")
    for method, kind, label, shift in (("size", "other", "Size only", 10), ("boosting", "main", "Model", -4)):
        chart.line([(r["year"], r["caught_top20"] * 100) for r in results if r["method"] == method], kind, label, shift)
    put(page, "risk-chart", chart.done())
    tagging = [r for r in rows(reports / "tagging_by_year.csv")]
    chart = Chart("Share of commits that name a change they fix, 2015 to 2026", (2015, 2026), (0, 40)).grid([0, 10, 20, 30, 40]).ticks([(y, y) for y in (2015, 2018, 2021, 2024, 2026)])
    chart.line([(r["year"], r["share_with_tag"] * 100) for r in tagging], "main", f'{tagging[-1]["share_with_tag"] * 100:.0f}% in 2026')
    put(page, "tagging-chart", chart.done())
    source = json.loads((reports / "rates_for_page.json").read_text())
    (ROOT / "projects/what-breaks-linux/rates.v1.json").write_text(json.dumps(source, separators=(",", ":")))


def fixed(repo):
    page, reports = ROOT / "projects/what-gets-fixed/index.html", repo / "reports"
    table = rows(reports / "essentials.csv")
    chart = Chart("Reports fixed within a year: 9 in 100 with none of the five details, 11 with one, 13 with two, 12 with three or more", (-.3, 3.3), (0, 18)).grid([0, 5, 10, 15]).ticks([(0, "None"), (1, "One"), (2, "Two"), (3, "Three or more")])
    for r in table:
        x, low, high, y = chart.px(r["essentials"]), chart.py(r["low"] * 100), chart.py(r["high"] * 100), chart.py(r["adjusted"] * 100)
        chart.parts.append(f'<path class="line quiet" d="M{x:.1f} {low:.1f} V{high:.1f}"/><circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="9"/><text class="end main" x="{x + 16:.1f}" y="{y + 6:.1f}">{r["adjusted"] * 100:.0f}</text>')
    put(page, "details-chart", chart.done())
    size = rows(reports / "length.csv")
    spot = {r["words"]: i for i, r in enumerate(size)}
    chart = Chart("Reports fixed within a year by length: flat at about 10 in 100 from 15 words to 400", (0, 5), (0, 18)).grid([0, 5, 10, 15]).ticks([(i, f"{int(w)} words" if not i else int(w)) for w, i in spot.items()])
    chart.band([(spot[r["words"]], r["low"] * 100) for r in size], [(spot[r["words"]], r["high"] * 100) for r in size]).line([(spot[r["words"]], r["rate"] * 100) for r in size], "main", "Fixed")
    put(page, "length-chart", chart.done())


if __name__ == "__main__":
    parks(Path(sys.argv[1]))
    if len(sys.argv) > 2:
        kernel(Path(sys.argv[2]))
    if len(sys.argv) > 3:
        fixed(Path(sys.argv[3]))
