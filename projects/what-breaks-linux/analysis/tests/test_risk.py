import io

import numpy as np
import pandas as pd
import pytest

from src import history as h, risk as r

A, B, C = "a" * 40, "b" * 40, "c" * 40


def entry(sha, when, body="", author="dev@x.org", parents="0" * 40, subject="net: change"):
    return h.RECORD + h.FIELD.join([sha, parents, str(when), author, subject, body, "\n"])


def read(text):
    return h.parse_log(h.records(io.StringIO(text), size=7))  # A tiny buffer checks records split across reads.


def test_reads_trailers_and_fix_tags():
    commits, fixes = read(entry(B, 200, f'Text.\n\nFixes: {A[:12]} ("net: change")\nReviewed-by: One <1@x>\nReviewed-by: Two <2@x>\nCc: stable@vger.kernel.org\n') + entry(A, 100))
    row = commits.set_index("sha").loc[B]
    assert (row.reviewed, row.is_fix, row.for_stable) == (2, True, True)
    assert fixes.prefix.tolist() == [A[:12]]


def test_a_mention_of_fixes_in_prose_is_not_a_tag():
    assert read(entry(A, 1, "This also Fixes: nothing\nIt fixes deadbeef00 as well"))[1].empty


def test_links_drop_unknown_ambiguous_and_backwards_references():
    twin = "a" * 8 + "9" * 32
    text = (entry(C, 50, "Fixes: bbbbbbbbbbbb") + entry(B, 300, f"Fixes: {A[:12]}\nFixes: {A[:12]}\nFixes: aaaaaaaa\nFixes: dddddddddddd") + entry(A, 100) + entry(twin, 90))
    links = h.link_fixes(*read(text))
    assert links[["fixer", "broken"]].to_numpy().tolist() == [[B, A]]
    assert links.attrs == dict(tags=5, not_found=2, not_after=1)


def test_numstat_counts_binary_files_and_names_the_main_area():
    stats = h.parse_numstat(h.records(io.StringIO(f"{h.RECORD}{A}\n\n10\t2\tdrivers/net/x.c\n-\t-\tMakefile\n1\t1\tmm/slab.c\n")))
    assert stats.iloc[0].tolist() == [A, 11, 3, 3, 3, "drivers/net"]
    assert h.area_of("net/core/dev.c") == "net/core" and h.area_of("kernel/fork.c") == "kernel"


def make(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    time = np.sort(rng.integers(r.year_start(2016), r.year_start(2023), n))
    added = np.exp(rng.normal(3, 1.4, n)).astype(int) + 1
    chance = 1 / (1 + np.exp(3.6 - .5 * np.log(added)))
    broken = rng.random(n) < chance
    changes = pd.DataFrame(dict(sha=[f"{i:040x}" for i in range(n)], time=time, author=rng.choice([f"p{i}" for i in range(60)], n), area=rng.choice(["mm", "net/core", "fs/ext4"], n),
                                added=added, deleted=added // 3, files=1 + added // 60, areas=1, message_length=300, is_fix=False, for_stable=False, reviewed=0, acked=0, tested=0, reported=0, assisted=0))
    links = pd.DataFrame(dict(fixer="f" * 40, broken=changes.sha[broken], fix_time=time[broken] + (rng.exponential(200, broken.sum()) * r.DAY).astype(int) + 1))
    end = r.year_start(2023)
    links = links[links.fix_time <= end]
    return r.add_history(r.add_outcome(changes, links, end), links), links


@pytest.fixture(scope="module")
def data():
    return make()


def test_history_uses_only_what_had_already_happened(data):
    changes, links = data
    cut = r.year_start(2019)
    early = r.add_history(r.add_outcome(changes[changes.time < cut][list(changes.columns[:16])], links, cut), links[links.fix_time < cut])
    full = changes[changes.time < cut].reset_index(drop=True)
    pd.testing.assert_frame_equal(early[r.PEOPLE + r.PLACE], full[r.PEOPLE + r.PLACE])


def test_training_changes_were_fully_watched_before_the_test_year(data):
    train, test = r.split(data[0], 2021)
    assert train.time.max() + 365 * r.DAY < r.year_start(2021) <= test.time.min()
    late = r.split(data[0], 2022)[1]
    assert (late.watched >= 365).all()


def test_incidence_matches_a_hand_calculation():
    # Five changes. Fixed on days 1 and 3, watched but unfixed until days 2, 4 and 4.
    result = r.incidence(np.array([1, 2, 3, 4, 4]), np.array([True, False, True, False, False]), [0, 1, 2, 3, 9])
    assert result == pytest.approx([0, .2, .2, 1 - .8 * 2 / 3, 1 - .8 * 2 / 3])


def test_incidence_recovers_the_truth_when_recent_changes_are_barely_watched():
    rng = np.random.default_rng(3)
    life, watched = rng.exponential(1000, 40_000), rng.uniform(0, 1500, 40_000)
    estimate = r.incidence(np.minimum(life, watched), life <= watched, [365])[0]
    truth, naive = 1 - np.exp(-.365), ((life <= watched) & (life <= 365)).mean()
    assert estimate == pytest.approx(truth, abs=.01) and naive < truth - .02


def test_scores_beat_chance_and_are_calibrated(data):
    scores = r.score_year(data[0], 2021)
    result = r.measures(scores, "logistic")
    assert result["roc_auc"] > .6 and .7 < result["expected_over_actual"] < 1.3
    assert r.caught_in_top(np.array([3, 2, 1, 0]), np.array([True, False, True, False]), .5) == .5
