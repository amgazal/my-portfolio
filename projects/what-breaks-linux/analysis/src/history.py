"""Read a Linux git history into two tables: every commit, and every fix it names."""
from __future__ import annotations

import re
import subprocess
from collections.abc import Iterable, Iterator
from pathlib import Path

import pandas as pd

RECORD, FIELD = "\x1e", "\x1f"
FORMAT = RECORD + FIELD.join(["%H", "%P", "%ct", "%ae", "%s", "%b", ""])
FIXES = re.compile(r"^\s*Fixes:\s*(?:commit\s+)?([0-9a-f]{8,40})\b", re.I | re.M)
TRAILERS = {name: re.compile(rf"^\s*{tag}:", re.I | re.M) for name, tag in
            {"reviewed": "Reviewed-by", "acked": "Acked-by", "tested": "Tested-by", "reported": "Reported-by", "assisted": "Assisted-by"}.items()}
STABLE = re.compile(r"^\s*Cc:.*stable@", re.I | re.M)


def git(repo: Path, *args: str) -> subprocess.Popen:
    return subprocess.Popen(["git", f"--git-dir={repo}", *args], stdout=subprocess.PIPE, encoding="utf-8", errors="replace")


def records(stream, size: int = 1 << 24) -> Iterator[str]:
    """Split a stream on the record mark without holding it all in memory."""
    left = ""
    while chunk := stream.read(size):
        *whole, left = (left + chunk).split(RECORD)
        yield from filter(None, whole)
    if left:
        yield left


def parse_log(source: Iterable[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    commits, fixes = [], []
    for record in source:
        sha, parents, when, author, subject, body, *_ = record.split(FIELD)
        named = FIXES.findall(body)
        fixes += [(sha, int(when), prefix.lower()) for prefix in named]
        commits.append((sha, len(parents.split()) > 1, int(when), author.lower(), subject, len(body), bool(named), bool(STABLE.search(body)),
                        *(len(pattern.findall(body)) for pattern in TRAILERS.values())))
    return (pd.DataFrame(commits, columns=["sha", "is_merge", "time", "author", "subject", "message_length", "is_fix", "for_stable", *TRAILERS]),
            pd.DataFrame(fixes, columns=["fixer", "fix_time", "prefix"]))


def parse_numstat(source: Iterable[str]) -> pd.DataFrame:
    """Lines and files changed, and the area that took most of the change."""
    rows = []
    for record in source:
        sha, _, stats = record.partition("\n")
        added = deleted = files = 0
        areas: dict[str, int] = {}
        for line in stats.splitlines():
            parts = line.split("\t", 2)
            if len(parts) < 3:
                continue
            plus, minus = (int(p) if p.isdigit() else 0 for p in parts[:2])  # "-" marks a binary file.
            added, deleted, files = added + plus, deleted + minus, files + 1
            area = area_of(parts[2])
            areas[area] = areas.get(area, 0) + plus + minus + 1
        if files:
            rows.append((sha.strip(), added, deleted, files, len(areas), max(areas, key=areas.get)))
    return pd.DataFrame(rows, columns=["sha", "added", "deleted", "files", "areas", "area"])


def area_of(path: str) -> str:
    """Top-level folder, with the large driver, file system and network trees split one level down."""
    parts = path.split("/")
    if len(parts) == 1:
        return "root"
    return "/".join(parts[:2]) if parts[0] in {"drivers", "fs", "net", "arch", "sound", "tools"} and len(parts) > 2 else parts[0]


def link_fixes(commits: pd.DataFrame, fixes: pd.DataFrame) -> pd.DataFrame:
    """Match the shortened IDs in Fixes: tags to commits. Unknown, ambiguous and impossible ones are dropped and counted."""
    index: dict[str, str | None] = {}
    for sha in commits.sha:
        key = sha[:8]
        index[key] = None if key in index else sha
    clash = {key for key, sha in index.items() if sha is None}
    longer = {}
    if clash:
        for sha in commits.sha:
            if sha[:8] in clash:
                longer.setdefault(sha[:8], []).append(sha)

    def find(prefix: str) -> str | None:
        options = longer.get(prefix[:8]) or [index.get(prefix[:8])]
        found = [sha for sha in options if sha and sha.startswith(prefix)]
        return found[0] if len(found) == 1 else None

    linked = fixes.assign(broken=[find(p) for p in fixes.prefix])
    known = linked.dropna(subset=["broken"]).merge(commits[["sha", "time"]], left_on="broken", right_on="sha").drop(columns="sha")
    valid = known[known.fix_time > known.time].drop_duplicates(["fixer", "broken"])
    valid.attrs = dict(tags=len(fixes), not_found=int(linked.broken.isna().sum()), not_after=int((known.fix_time <= known.time).sum()))
    return valid
