"""Which merged changes later need a fix, how soon, and how well that shows on the day.

A change counts as needing a fix when a later commit names it in a Fixes: tag.
That is a record of what was found and written down. It is not every bug.
"""
from __future__ import annotations

from collections import defaultdict, deque

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DAY = 86_400
YEAR = 365 * DAY
SIZE = ["log_added", "log_deleted", "log_files", "areas"]
CARE = ["is_fix", "for_stable", "reviewed", "acked", "tested", "reported", "log_message"]
PEOPLE = ["log_author_changes", "log_author_area_changes", "author_fixed_share"]
PLACE = ["area_fix_rate"]
NUMERIC = SIZE + CARE + PEOPLE + PLACE


def year_start(year: int) -> int:
    return int(pd.Timestamp(year, 1, 1, tz="UTC").timestamp())


def add_outcome(changes: pd.DataFrame, links: pd.DataFrame, end: int) -> pd.DataFrame:
    """Days until the first fix, or days watched so far if none has been named."""
    first = links.groupby("broken").fix_time.min()
    fix = changes.sha.map(first)
    return changes.assign(found=fix.notna(), days=(fix.fillna(end) - changes.time) / DAY, watched=(end - changes.time) / DAY)


def add_history(changes: pd.DataFrame, links: pd.DataFrame) -> pd.DataFrame:
    """Facts about the author and the area as they stood just before each change was merged."""
    changes = changes.sort_values(["time", "sha"], kind="stable").reset_index(drop=True)
    who, where = changes.author.to_numpy(), changes.area.to_numpy()
    first = links.sort_values("fix_time").drop_duplicates("broken")
    position = pd.Series(changes.index, index=changes.sha)
    first = first[first.broken.isin(position.index)]
    targets, fix_times = position[first.broken].to_numpy(), first.fix_time.to_numpy()

    author_total, author_area, author_fixed = defaultdict(int), defaultdict(int), defaultdict(int)
    recent, recent_fixes = defaultdict(deque), defaultdict(deque)
    rows, j = np.zeros((len(changes), 4)), 0
    for i, now in enumerate(changes.time.to_numpy()):
        while j < len(fix_times) and fix_times[j] < now:   # Learn about fixes only once they have landed.
            author_fixed[who[targets[j]]] += 1
            recent_fixes[where[targets[j]]].append(fix_times[j])
            j += 1
        author, area = who[i], where[i]
        for queue in (recent[area], recent_fixes[area]):
            while queue and queue[0] < now - YEAR:
                queue.popleft()
        # Shrunk toward typical values, so a first-time author or a quiet area isn't judged on two changes.
        rows[i] = (author_total[author], author_area[author, area], (author_fixed[author] + 1) / (author_total[author] + 12),
                   (len(recent_fixes[area]) + 5) / (len(recent[area]) + 60))
        author_total[author] += 1
        author_area[author, area] += 1
        recent[area].append(now)
    return changes.assign(log_author_changes=np.log1p(rows[:, 0]), log_author_area_changes=np.log1p(rows[:, 1]),
                          author_fixed_share=rows[:, 2], area_fix_rate=rows[:, 3], log_added=np.log1p(changes.added), log_deleted=np.log1p(changes.deleted),
                          log_files=np.log1p(changes.files), log_message=np.log1p(changes.message_length))


def incidence(days: np.ndarray, found: np.ndarray, at: list[int]) -> np.ndarray:
    """Share expected to have needed a fix by each age (one minus Kaplan-Meier).

    Recent changes have been watched for less time. They count for as long as they
    were watched and then leave the sum, so they don't drag the estimate down.
    """
    order = np.argsort(days, kind="stable")
    days, found = np.asarray(days)[order], np.asarray(found)[order]
    times, start = np.unique(days, return_index=True)
    events = np.add.reduceat(found.astype(float), start)
    survival = np.cumprod(1 - events / (len(days) - start))
    place = np.searchsorted(times, at, side="right") - 1
    return np.where(place >= 0, 1 - survival[np.maximum(place, 0)], 0.0)


def split(changes: pd.DataFrame, year: int, window: int = 4, horizon: int = 365) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Train on changes whose full follow-up had ended before the test year began."""
    begin = year_start(year)
    known = begin - horizon * DAY
    train = changes[(changes.time < known) & (changes.time >= known - window * YEAR)]
    test = changes[(changes.time >= begin) & (changes.time < year_start(year + 1)) & (changes.watched >= horizon)]
    return train, test


def label(changes: pd.DataFrame, horizon: int = 365) -> np.ndarray:
    return (changes.found & (changes.days <= horizon)).to_numpy()


def models() -> dict:
    return {
        "size": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "boosting": HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=200, l2_regularization=1.0, random_state=0),
    }


COLUMNS = {"size": SIZE, "logistic": NUMERIC, "boosting": NUMERIC}


def score_year(changes: pd.DataFrame, year: int) -> pd.DataFrame:
    train, test = split(changes, year)
    result = test[["sha", "time", "author", "area", "added", "deleted"]].assign(year=year, needed_fix=label(test))
    for name, model in models().items():
        model.fit(train[COLUMNS[name]], label(train))
        result[name] = model.predict_proba(test[COLUMNS[name]])[:, 1]
    return result


def caught_in_top(risk: np.ndarray, needed: np.ndarray, share: float) -> float:
    """Of the changes that later needed a fix, how many sit in the riskiest `share`."""
    top = np.argsort(-risk, kind="stable")[:int(len(risk) * share)]
    return needed[top].sum() / needed.sum()


def measures(scores: pd.DataFrame, name: str) -> dict:
    risk, needed = scores[name].to_numpy(), scores.needed_fix.to_numpy()
    return dict(changes=len(scores), rate=needed.mean(), roc_auc=roc_auc_score(needed, risk), average_precision=average_precision_score(needed, risk),
                caught_top10=caught_in_top(risk, needed, .1), caught_top20=caught_in_top(risk, needed, .2), expected_over_actual=risk.mean() / needed.mean())


def bootstrap_gap(scores: pd.DataFrame, better: str, worse: str, draws: int = 300, seed: int = 0) -> tuple[float, float]:
    """95% interval for the ROC AUC gain, resampling authors because their changes are related."""
    rng = np.random.default_rng(seed)
    codes, authors = pd.factorize(scores.author)
    needed, a, b = scores.needed_fix.to_numpy(), scores[better].to_numpy(), scores[worse].to_numpy()
    gaps = []
    for _ in range(draws):
        weight = np.bincount(rng.integers(0, len(authors), len(authors)), minlength=len(authors))[codes]
        gaps.append(roc_auc_score(needed, a, sample_weight=weight) - roc_auc_score(needed, b, sample_weight=weight))
    return tuple(np.quantile(gaps, [.025, .975]))
