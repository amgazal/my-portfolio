"""Turn a kernel clone into data/changes.parquet and data/links.parquet. Takes about 30 minutes.

    git clone --bare --single-branch https://github.com/torvalds/linux.git
    python scripts/build_tables.py path/to/linux.git
"""
from pathlib import Path
import json
import subprocess
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.history import FORMAT, RECORD, git, link_fixes, parse_log, parse_numstat, records  # noqa: E402
from src.risk import add_history, add_outcome  # noqa: E402

SINCE = "2014-12-15"


def main(repo: Path) -> None:
    (ROOT / "data").mkdir(exist_ok=True)
    commits, fixes = parse_log(records(git(repo, "log", f"--format={FORMAT}", "HEAD").stdout))
    links = link_fixes(commits, fixes)
    cache = ROOT / "data/stats.parquet"  # The slow step: git has to compare every change.
    if not cache.exists():
        log = git(repo, "log", "--no-merges", "--no-renames", "--numstat", f"--format={RECORD}%H", f"--since-as-filter={SINCE}", "HEAD")
        parse_numstat(records(log.stdout)).to_parquet(cache, index=False)
    stats = pd.read_parquet(cache)
    end = int(commits.time.max())
    changes = add_outcome(commits[~commits.is_merge].merge(stats, on="sha"), links, end)
    changes = add_history(changes, links)
    changes.to_parquet(ROOT / "data/changes.parquet", index=False)
    links.to_parquet(ROOT / "data/links.parquet", index=False)
    head = subprocess.run(["git", f"--git-dir={repo}", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    source = dict(repository="https://github.com/torvalds/linux", head=head, last_commit=end, commits=len(commits), changes=len(changes), linked_fixes=len(links), **links.attrs)
    (ROOT / "reports/source.json").write_text(json.dumps(source, indent=2) + "\n")
    print(source)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
