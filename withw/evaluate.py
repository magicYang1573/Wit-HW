"""Score the existing ranked Verilator coverpoints against RTL annotations."""
from pathlib import Path
import re
from statistics import mean


# The two missing assignments are comments, so use their enclosing branch.
DELETIONS = {"counter-3": (39, 38), "i2c-1": (404, 402)}


def target_lines(case):
    rtl = Path(case["buggy_design"])
    lines = [i for i, line in enumerate(rtl.read_text().splitlines(), 1)
             if re.search(r"//\s*buggy\b", line, re.I)]
    if case["case_name"] in DELETIONS:
        comment, branch = DELETIONS[case["case_name"]]
        if lines != [comment]:
            raise ValueError(f"Review deletion mapping for {rtl}")
        return [branch]
    if not lines:
        raise ValueError(f"No //buggy annotation in {rtl}")
    return lines


def matches(fields, filename, targets):
    if fields["f"] != filename:
        return False
    for region in fields.get("S", fields["l"]).split(","):
        start, _, end = region.partition("-")
        if any(int(start) <= line <= int(end or start) for line in targets):
            return True
    return False


def evaluate(case, directory):
    targets = target_lines(case)
    filename = Path(case["buggy_design"]).name
    scores, hits = [], []
    for line in (directory / "result.txt").read_text().splitlines():
        if not line.startswith("Rank "):
            continue
        header, *fields = line.split("|")
        score = float(header.split("Suspicious: ")[1].split(")")[0])
        scores.append(score)
        info = dict(field.strip().split(": ", 1) for field in fields)
        if matches(info, filename, targets):
            hits.append(score)
    if not hits:
        raise ValueError(f"No coverpoint for {filename} lines {targets}")
    best = max(hits)
    rank = sum(s > best for s in scores) + (scores.count(best) + 1) / 2
    witnesses = min(10, len((directory / "distance.txt").read_text().splitlines()))
    return dict(rank=rank, covered=best > 0, witnesses=witnesses,
                targets=",".join(map(str, targets)))


def metrics(rows):
    return dict(cases=len(rows), **{f"top{k}": sum(r["covered"] and r["rank"] <= k for r in rows)
                                  for k in (1, 5, 10, 20)},
                mar=mean(r["rank"] for r in rows),
                no_witness=sum(not r["witnesses"] for r in rows),
                uncovered=sum(not r["covered"] for r in rows))
