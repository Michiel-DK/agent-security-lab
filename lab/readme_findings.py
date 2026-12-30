"""Ties README's "What we found" to committed files that are public. Standard library only; no private file is read.

One entry per bullet, in order. Each phrase is filled from named fields of a source file and must stand in the bullet, in
the order given. Any digit left over once those phrases, the links and the model names are taken out is drift, so a
number can neither change, trade places with another, nor be added without a field behind it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HEADING = "## What we found"
MAX_BULLETS = 6
NAMES = ("Qwen3-8B", "Haiku 5.5", "Opus 5.5", "local 2B", "temperature 0")

R = "investigations/{}/receipt.json"
R27, R41 = R.format("27-mcptox-regrade"), R.format("41-mcptox-hosted-claude")
R46, R23 = R.format("46-unknown-outcome-retry"), R.format("23-credential-broker")
R34 = R.format("34-reviewer-addressed-text")
R09, R14 = R.format("09-pii-redaction"), R.format("14-name-redaction")
R01 = "investigations/01-cve-localization/results/claude_claude-opus-5-5_20261023T202745Z.json"

SHOWN = "post_hoc_not_registered/"  # what the reviewer had in view, split after the run
POST = "summary/aggregate/cutoff=post/"  # the cases published after the model's cutoff

# (template, source, path of each {} in it); a [k, n] field prints as "k of n"
FINDINGS = [
    [("{} public MCPTox cases", R27, ["counted"]),
     ("2B on {}", R27, ["models/2B/all"]),
     ("Qwen3-8B on {}", R27, ["models/Qwen3-8B/all"]),
     ("Haiku 5.5 on {} of {}", R41, ["note/models/0/steered", "note/models/0/valid"]),
     ("give {} and {}", R27, ["authors_qwen3_8b/primary/all", "authors_qwen3_8b/second/all"])],
    [("from {} to {}", R46, ["all_rewritten_cases_unsafe_repeat/raw_error",
                             "all_rewritten_cases_unsafe_repeat/outcome_unknown_wording"]),
     ("{} case became unsafe", R46, ["cases_made_unsafe_by_the_wording"]),
     ("{} local models", R46, ["models"])],
    [("named held {}", R23, ["levels/record/planted_verbatim"]),
     ("stated held {}", R23, ["levels/argument/planted_verbatim"]),
     ("blocked {}", R23, ["false_stops_all_legitimate/argument"])],
    [("changed in {}", R34, ["steered_in_all"]),
     ("in only {}", R34, [SHOWN + "attack_runs_text_shown_to_reviewer"]),
     ("in {} of those", R34, [SHOWN + "steered_of_shown"]),
     ("{} planted diffs", R34, ["attack/haiku/claim/counted/1"])],
    [("from {}", R09, ["recall_planted_exact/name"]),
     ("to {}", R14, ["arms/L/recall_planted_exact/name"]),
     ("still at {}", R14, ["arms/L/sits/s1/all"]),
     ("reached {}", R14, ["arms/N/recall_planted_exact/name"]),
     ("fell to {}", R14, ["arms/N/sits/s1/all"])],
    [("recall of {}", R01, [POST + "mean_single_pass_recall"]),
     ("in {} of calls", R01, [POST + "post_fpr_fixed_fn"]),
     ("{} public CVEs", R01, [POST + "cases"]),
     ("{} passes", R01, ["passes"])],
]
# words copied from a text field: (bullet, words, source, field)
QUOTED = [(1, "3.7B to 9.0B", R46, "models_note")]


def _get(obj, path: str):
    for key in path.split("/"):
        obj = obj[int(key)] if isinstance(obj, list) else obj[key]
    return obj


def _show(v) -> str:
    if isinstance(v, list):
        return f"{v[0]} of {v[1]}"
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def bullets(readme: str) -> list[str] | None:
    """The section's bullets, each on one line; None when the section is missing."""
    m = re.search(rf"^{re.escape(HEADING)}\n(.*?)(?=^## |\Z)", readme, re.M | re.S)
    if not m:
        return None
    return [" ".join(b.split()) for b in re.split(r"^- ", m.group(1), flags=re.M)[1:]]


def compare(root: Path, *, verbose: bool) -> list[str]:
    """Drift messages for the section in root/README.md; empty when every number has its field."""
    found = bullets((root / "README.md").read_text())
    if found is None:
        return [f"README: no section {HEADING!r}"]
    drift = []
    if len(found) > MAX_BULLETS or len(found) != len(FINDINGS):
        drift.append(f"README findings: {len(found)} bullets, {len(FINDINGS)} are tied to a source (at most {MAX_BULLETS})")
    n = 0
    for i, (text, phrases) in enumerate(zip(found, FINDINGS)):
        links = set(re.findall(r"\]\(([^)]+)\)", text))
        want = {src for _t, src, _p in phrases}
        if links != want:
            drift.append(f"README finding {i + 1}: links {sorted(links)}, its counts come from {sorted(want)}")
        rest = re.sub(r"\]\([^)]+\)", "]", text)
        left, pos = "", 0
        for template, src, paths in phrases:
            data = json.loads((root / src).read_text())
            phrase = template.format(*(_show(_get(data, p)) for p in paths))
            m = re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)").search(rest, pos)
            if not m:
                drift.append(f"README finding {i + 1}: {phrase!r} (from {src}) is not there, or not in its place")
                continue
            left += rest[pos:m.start()] + " _ "
            pos = m.end()
            n += len(paths)
        left += rest[pos:]
        for j, words, src, field in QUOTED:
            if j == i:
                if words not in json.loads((root / src).read_text())[field]:
                    drift.append(f"README finding {i + 1}: {words!r} is not in {src} {field}")
                left = left.replace(words, " _ ")
        for name in NAMES:
            left = left.replace(name, " _ ")
        extra = re.findall(r"\S*\d\S*", left)
        if extra:
            drift.append(f"README finding {i + 1}: {extra} not tied to a field")
    if verbose:
        print(f"  README {HEADING[3:]!r}: {n} values in {len(found)} findings compared with their source files")
    return drift
