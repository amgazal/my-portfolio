"""Measure how often changes need a fix, test the forecasts year by year, and write reports and figures."""
from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import risk as r  # noqa: E402

TEST_YEARS = list(range(2020, 2026))
AGES = [30, 90, 365, 730, 1825]
INK, BLUE, ORANGE, GRAY, GREEN = "#1b2530", "#1f5fa8", "#c2571a", "#8a96a3", "#2f7a4d"
LABELS = {"size": "Size of the change only", "logistic": "Logistic regression, all facts", "boosting": "Gradient boosting, all facts"}


def style(ax, title, xlabel="", ylabel=""):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=INK, pad=12)
    ax.set_xlabel(xlabel, color=INK); ax.set_ylabel(ylabel, color=INK)
    ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", color="#e3e7eb"); ax.set_axisbelow(True)


def save(fig, name):
    fig.tight_layout(); fig.savefig(ROOT / "figures" / f"{name}.png", dpi=160); plt.close(fig)


def main() -> None:
    reports = ROOT / "reports"
    changes = pd.read_parquet(ROOT / "data/changes.parquet")
    links = pd.read_parquet(ROOT / "data/links.parquet")
    changes["year"] = pd.to_datetime(changes.time, unit="s").dt.year
    changes = changes[changes.year >= 2015]
    source = json.loads((reports / "source.json").read_text())

    # ---- What the tags record ------------------------------------------
    says_fix = changes.subject.str.contains(r"\bfix", case=False)
    tagging = pd.DataFrame({"changes": changes.groupby("year").size(), "share_with_tag": changes.groupby("year").is_fix.mean(),
                            "share_with_tag_when_subject_says_fix": changes[says_fix].groupby("year").is_fix.mean()})
    helped = changes.assisted.gt(0)
    tagging["share_declaring_ai_help"] = helped.groupby(changes.year).mean()
    tagging["share_of_fixes_declaring_ai_help"] = helped[changes.is_fix].groupby(changes.year[changes.is_fix]).mean()
    age = links.assign(year=pd.to_datetime(links.fix_time, unit="s").dt.year, years=(links.fix_time - links.time) / r.YEAR)
    age = age[age.year >= 2015].groupby("year").years
    tagging = tagging.join(pd.DataFrame({"fixes_linked": age.size(), "median_age_years": age.median(), "share_older_than_5": age.apply(lambda y: (y > 5).mean())}))
    tagging.round(4).to_csv(reports / "tagging_by_year.csv")

    # ---- How often, and how soon ---------------------------------------
    def table(group, frame=changes):
        rows = {}
        for key, g in frame.groupby(group, observed=True):
            share = r.incidence(g.days.to_numpy(), g.found.to_numpy(), AGES)
            longest = g.watched.max()
            rows[key] = dict(changes=len(g), **{f"by_{a}_days": s if longest >= a else np.nan for a, s in zip(AGES, share)})
        return pd.DataFrame(rows).T
    cohorts = table("year"); cohorts.round(4).to_csv(reports / "fix_rate_by_merge_year.csv", index_label="year")
    recent = changes[changes.year.between(2020, 2025)].copy()
    recent["lines"] = pd.cut(recent.added + recent.deleted, [-1, 3, 10, 30, 100, 300, 1000, np.inf], labels=["0-3", "4-10", "11-30", "31-100", "101-300", "301-1000", "1001+"])
    by_size = table("lines", recent); by_size.round(4).to_csv(reports / "fix_rate_by_size.csv", index_label="lines")
    big = recent.area.value_counts().head(30).index
    by_area = table("area", recent[recent.area.isin(big)]).sort_values("by_365_days"); by_area.round(4).to_csv(reports / "fix_rate_by_area.csv", index_label="area")

    # ---- Could you tell on the day? ------------------------------------
    scores = pd.concat([r.score_year(changes, year) for year in TEST_YEARS], ignore_index=True)
    rows = [dict(year=y, method=m, **r.measures(g, m)) for y, g in scores.groupby("year") for m in r.COLUMNS]
    results = pd.DataFrame(rows); results.round(4).to_csv(reports / "forecast_results.csv", index=False)
    gaps = {y: [round(v, 4) for v in r.bootstrap_gap(g, "boosting", "size")] for y, g in scores.groupby("year")}
    bins = []
    for y, g in scores.groupby("year"):
        cut = pd.qcut(g.boosting, 10, labels=False, duplicates="drop")
        bins.append(g.groupby(cut).agg(expected=("boosting", "mean"), actual=("needed_fix", "mean"), changes=("sha", "size")).assign(year=y))
    calibration = pd.concat(bins).reset_index(names="tenth"); calibration.round(4).to_csv(reports / "calibration.csv", index=False)

    # ---- Table behind the "try it" on the write-up ----------------------
    group = recent.area.map(lambda a: next((n for p, n in GROUPS if a == p or a.startswith(p + "/")), "Everything else"))
    demo = {}
    for (g, lines), part in recent.assign(group=group).groupby(["group", "lines"], observed=True):
        demo.setdefault(g, []).append([round(float(r.incidence(part.days.to_numpy(), part.found.to_numpy(), [365])[0]) * 100, 1), int(len(part))])
    (reports / "rates_for_page.json").write_text(json.dumps(dict(lines=list(by_size.index), rates=demo), indent=1) + "\n")

    test = results.set_index(["year", "method"])
    summary = dict(source=source, changes_since_2015=int(len(changes)), rate_within_year={int(y): round(v, 4) for y, v in cohorts.by_365_days.dropna().items()},
                   rate_by_size=by_size.by_365_days.round(4).to_dict(), tagging=tagging.round(4).to_dict("index"),
                   forecast={int(y): {m: {k: round(float(v), 4) for k, v in test.loc[(y, m)].items()} for m in r.COLUMNS} for y in TEST_YEARS}, auc_gain_interval=gaps)
    (reports / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")

    # ---- Figures --------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 5.4))
    days = np.arange(0, 2191, 10)
    for y, color in zip((2016, 2018, 2020, 2022, 2024), ("#b9d3ee", "#86b1de", "#4f89c6", BLUE, "#0f3560")):
        g = changes[changes.year == y]; reach = days[days <= g.watched.min()]
        curve = r.incidence(g.days.to_numpy(), g.found.to_numpy(), reach) * 100
        ax.plot(reach / 365, curve, color=color, lw=2.4); ax.text(reach[-1] / 365 + .04, curve[-1] + (.35 if y in (2022, 2024) else 0), str(y), color=color, fontweight="bold", va="center")
    style(ax, "Share of changes that had needed a fix, by age and year merged", "Years since the change was merged", "% of changes"); ax.set_ylim(0); ax.set_xlim(0, 6.4)
    save(fig, "fix_rate_by_age")

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5))
    axes[0].bar(by_size.index, by_size.by_365_days * 100, color=BLUE, width=.7); axes[0].tick_params(axis="x", labelsize=9)
    style(axes[0], "Bigger changes need more fixing", "Lines added and removed", "% needing a fix within a year, 2020–2025")
    shown = pd.concat([by_area.head(7), by_area.tail(8)])
    axes[1].barh(shown.index, shown.by_365_days * 100, color=[GRAY] * 7 + [ORANGE] * 8); axes[1].grid(axis="y", visible=False)
    style(axes[1], "Lowest and highest of the 30 busiest areas", "% needing a fix within a year"); axes[1].grid(axis="y", visible=False)
    save(fig, "fix_rate_by_size_and_area")

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5))
    for m, color in zip(("size", "boosting"), (GRAY, BLUE)):
        axes[0].plot(TEST_YEARS, results[results.method == m].caught_top20 * 100, marker="o", lw=2.4, color=color, label=LABELS[m])
    axes[0].axhline(20, color=INK, lw=1, ls=":"); axes[0].text(2020, 21, "Picking at random", fontsize=9, color="#55606b"); axes[0].set_ylim(0, 65); axes[0].legend(frameon=False, loc="lower right")
    style(axes[0], "Reviewing the riskiest fifth of changes", "Year tested", "% of later-fixed changes found in it")
    for y, color in zip((2021, 2023, 2024, 2025), ("#b9d3ee", "#5b93cd", BLUE, ORANGE)):
        c = calibration[calibration.year == y]; axes[1].plot(c.expected * 100, c.actual * 100, marker="o", color=color, lw=2, label=str(y))
    top = max(calibration.expected.max(), calibration.actual.max()) * 100
    axes[1].plot([0, top], [0, top], color=INK, lw=1, ls=":"); axes[1].legend(frameon=False, title="Year tested", loc="upper left")
    style(axes[1], "Predicted risk against what happened", "Predicted % needing a fix", "Actual %")
    save(fig, "forecast_results")

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(tagging.index, tagging.share_with_tag_when_subject_says_fix * 100, marker="o", color=GRAY, lw=2.2, label="Commits titled “fix” that name the change they fix")
    ax.plot(tagging.index, tagging.share_with_tag * 100, marker="o", color=ORANGE, lw=2.6, label="All commits that name a change they fix"); ax.set_ylim(0); ax.legend(frameon=False)
    style(ax, "Record-keeping changed, and so did the hunt for bugs", ylabel="%"); save(fig, "tagging")
    print(json.dumps({k: v for k, v in summary.items() if k != "tagging"}, indent=1)); print(tagging.round(3)); print(cohorts.round(3)); print(by_area.round(3).to_string())


GROUPS = [("net", "Networking"), ("drivers/net", "Networking"), ("fs", "File systems"), ("drivers/gpu", "Graphics drivers"), ("arch", "Processor support"), ("mm", "Memory management"),
          ("kernel", "Core kernel"), ("sound", "Sound"), ("tools", "Tools and tests"), ("Documentation", "Documentation"), ("drivers", "Other drivers")]

if __name__ == "__main__":
    main()
