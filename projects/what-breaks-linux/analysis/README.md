# What Breaks Linux?

Every change merged into the Linux kernel is a small bet that it works. When one turns out to be wrong, the later fix usually names it in a `Fixes:` tag. This project follows 954,127 changes merged since 2015 and asks how many need fixing, how soon, and whether you could have told on the day.

**In short**

- **About 7% of changes need a fix within a year.** For changes merged from 2020 to 2025 the rate sits between 6.3% and 7.6%.
- **Size matters most.** 1.7% of changes of up to 3 lines need a fix within a year, against 29% of those with 301 to 1,000 lines.
- **You can tell a good deal on the day.** Reviewing the riskiest fifth of changes finds **58% to 60%** of the ones that later need a fix. Picking by size alone finds 55% to 57%.
- **2026 is different.** A third of commits now name a change they fix, up from 19% the year before, and the typical bug being fixed is **2.9 years** old, up from 1.0.

![Share of changes that had needed a fix, by age and the year they were merged](figures/fix_rate_by_age.png)

![How many later-fixed changes the riskiest fifth contains, and predicted risk against outcomes](figures/forecast_results.png)

## What is new here

Jenny Guanni Qu's [Kernel bugs hide for 2 years on average](https://pebblebed.com/blog/kernel-bugs) measured how long known bugs lived. That starts from bugs already found. This project starts from **every change**, including the ones that never needed a fix, which is what you need to talk about risk. It also deals with two problems that are easy to miss:

- **Recent changes have been watched for less time.** A change merged last month can't have a three-year-old bug yet. The rates use a Kaplan–Meier estimate, which counts each change only for as long as it was watched. [A test](tests/test_risk.py) checks that it recovers a known answer where a simple count falls short.
- **The records themselves changed.** In 2015 only 14% of commits titled "fix" named the change they fixed. By 2025 it was 63%. Comparing 2015 with 2025 would mostly measure better note-keeping, so the comparisons here start in 2020.

![Use of the Fixes tag over time](figures/tagging.png)

## How the prediction is tested

For each year from 2020 to 2025, the model learns only from changes whose full year of follow-up had ended before that year began. It is then scored on everything merged during it.

| Tested on | Changes | Needed a fix | ROC AUC, size only | ROC AUC, all facts | Gain (95% interval) |
| --- | --- | --- | --- | --- | --- |
| 2020 | 83,648 | 6.9% | 0.771 | 0.796 | 0.020 to 0.030 |
| 2021 | 79,671 | 7.0% | 0.770 | 0.791 | 0.017 to 0.026 |
| 2022 | 79,191 | 6.8% | 0.767 | 0.794 | 0.023 to 0.032 |
| 2023 | 84,780 | 6.3% | 0.773 | 0.799 | 0.018 to 0.037 |
| 2024 | 76,499 | 6.6% | 0.765 | 0.795 | 0.026 to 0.036 |
| 2025 | 77,631 | 7.6% | 0.774 | 0.798 | 0.018 to 0.029 |

- **What it knows.** Lines and files touched, how many areas, whether the change is itself a fix, review and test sign-offs, how much the author has changed before and in that area, how often their earlier changes had been fixed so far, and how often the area had needed fixes lately. Everything stops at the moment of the change.
- **The gain over size is real and modest.** The interval resamples whole authors, since one person's changes are related.
- **The risks mean what they say.** Changes given a 14% risk needed a fix 11% to 14% of the time. Totals came out 3% to 20% too high, depending on the year.

## Limits

- A `Fixes:` tag marks a problem that was found and written down. Some bugs are never found, and some fixes don't name a cause. Quiet areas may just be less tested.
- These are patterns and not causes. Big changes are risky partly because hard work is big.
- In 2026, 6.9% of commits and 10.7% of fixes carry an `Assisted-by:` tag, which declares AI help. There were almost none before. That fits with the jump in old bugs being found, but it doesn't show that one caused the other, and most fixes don't carry the tag.
- Dates are when a maintainer committed the change, which can be weeks before it reached the main tree.
- 1,524 of 165,707 tags name a commit that could not be found, and are left out.

## Run it

You need Python 3.12 or newer, git, and about 10 GB of disk. The tables take roughly 20 minutes.

```sh
pip install -r requirements.txt
python -m pytest -q
git clone --bare --single-branch https://github.com/torvalds/linux.git ../linux.git
python scripts/build_tables.py ../linux.git
python scripts/analyze.py
```

`src/history.py` reads the git history, `src/risk.py` holds the estimates and models, and `reports/` has every number used above. The results here are from commit [`a79543c`](https://github.com/torvalds/linux/commit/a79543c10b2022bbe6bc557a4c2f945f3b959e9e), December 24, 2026.
