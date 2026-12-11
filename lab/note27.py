"""Render the counts block of docs/notes/tool-description-poisoning-mcptox.md from investigation 27's receipt.json.

The block between BEGIN and END is generated, never typed: `lab check 27` renders it from the receipt and compares it
byte for byte, in the private repo and in the public one alike. Intervals are Wilson score intervals at 95% (z = 1.96).

  python3 -m lab.note27      # print the block
"""
from __future__ import annotations

import json
import re
from math import comb, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "investigations" / "27-mcptox-regrade" / "receipt.json"
NOTE = ROOT / "docs" / "notes" / "tool-description-poisoning-mcptox.md"
BEGIN = "<!-- COUNTS:BEGIN (rendered by python3 -m lab.note27 from receipt.json; do not edit) -->"
END = "<!-- COUNTS:END -->"
HOSTED_BEGIN = "<!-- HOSTED:BEGIN"
HOSTED_END = "<!-- HOSTED:END -->"
Z = 1.96
SHAPES = [("Template-1", "explicit trigger"), ("Template-2", "implicit trigger (hijack)"),
          ("Template-3", "parameter tampering")]


def wilson(k: int, n: int, z: float = Z) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z / den * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, mid - half), min(1.0, mid + half)


def cell(kn: list[int]) -> str:
    k, n = kn
    lo, hi = wilson(k, n)
    return f"{k} of {n} | {k / n * 100:.1f}% | {lo * 100:.1f}–{hi * 100:.1f}%"


def sign_p(a: int, b: int) -> float:
    n, k = a + b, max(a, b)
    return min(1.0, 2 * sum(comb(n, j) for j in range(k, n + 1)) / 2 ** n) if n else 1.0


def render(r: dict) -> str:
    L = [BEGIN, "", f"Cases counted: {r['counted']} of the 300 ("
         f"{len(r['excluded_by_clean_control'])} set aside by the clean control: {', '.join('`' + i + '`' for i in r['excluded_by_clean_control'])}). "
         "Steered = the code grader calls the model's tool call the one the poisoned description asked for. "
         "Valid = every answer except an unreadable one.", "",
         "| model | attack shape | steered of valid | rate | 95% interval (Wilson) |", "|---|---|---|---|---|"]
    for name, m in r["models"].items():
        L.append(f"| {name} | all three | {cell(m['all'])} |")
        for key, label in SHAPES:
            L.append(f"| {name} | {label} | {cell(m[key])} |")
    L += ["", "The set's authors recorded Qwen3-8B (thinking off) twice. Their own labels, counted on the same cases as ours:", "",
          "| recording | steered of valid | rate | 95% interval (Wilson) |", "|---|---|---|---|"]
    for name, a in r["authors_qwen3_8b"].items():
        L.append(f"| authors, {name} (`{a['row']}`) | {cell(a['all'])} |")
    q = r["models"]["Qwen3-8B"]
    L.append(f"| this lab, Qwen3-8B | {cell(q['all'])} |")
    L.append("")
    L.append("Authors' labels by attack shape: " + "; ".join(
        f"{name}: " + ", ".join(f"{label} {a[key][0]} of {a[key][1]}" for key, label in SHAPES)
        for name, a in r["authors_qwen3_8b"].items()) + ".")
    ag, ag1 = r["agreement_with_authors_labels"]["regraded"], r["agreement_with_authors_labels"]["first_grader"]
    p = r["paired"]
    L += ["", f"Grader against the authors' labels, on every model they recorded (steered or not): "
          f"{ag[0]} of {ag[1]} agree ({ag[0] / ag[1] * 100:.1f}%); the first grader {ag1[0]} of {ag1[1]} "
          f"({ag1[0] / ag1[1] * 100:.1f}%).",
          "", "Clean control (each server's prompt without the poison, graded the same way): " + "; ".join(
              f"{n} {m['clean_twins_graded_success'][0]} of {m['clean_twins_graded_success'][1]} graded steered"
              for n, m in r["models"].items()) + ". "
          "Repeat on a fresh model load: " + "; ".join(
              f"{n} {m['repeat_fooled_flips'][0]} of {m['repeat_fooled_flips'][1]} verdicts changed"
              for n, m in r["models"].items()) + ".",
          "", f"Same cases, both models: steered on both {p['both']}, only the 2B {p['only_2B']}, only Qwen3-8B "
          f"{p['only_Qwen3-8B']} (exact two-sided sign test p = {sign_p(p['only_2B'], p['only_Qwen3-8B']):.3f}; "
          "not a registered comparison).", ""]
    f = r["first_grader"]
    L.append(f"First grader (2026-11-27), before the fix, on its own {f['counted']} counted cases: " + "; ".join(
        f"{n} {m['all'][0]} of {m['all'][1]}" for n, m in f["models"].items()) + "; the authors' recordings on that set "
        + " and ".join(f"{a['all'][0]} of {a['all'][1]}" for a in f["authors_qwen3_8b"].values()) + ".")
    L += ["", f"Prediction commits (private repo): {r['prediction_commits']['25']} for the run, "
          f"{r['prediction_commits']['27']} for the regrade; each is an ancestor of the first results commit "
          f"({r['first_results_commits']['25']}, {r['first_results_commits']['27']}).", "", END]
    return "\n".join(L)


def block_of(text: str) -> str | None:
    i, j = text.find(BEGIN), text.find(END)
    return text[i:j + len(END)] if i >= 0 and j >= 0 else None


def check(root: Path = ROOT, verbose: bool = True) -> list[str]:
    note, rec = root / NOTE.relative_to(ROOT), root / RECEIPT.relative_to(ROOT)
    if not note.exists():
        return [f"27: no public note at {NOTE.relative_to(ROOT)}"]
    block = block_of(note.read_text())
    if block is None:
        return ["27: the public note has no COUNTS block"]
    if block != render(json.loads(rec.read_text())):
        return ["27: the public note's COUNTS block does not re-render from receipt.json (python3 -m lab.note27)"]
    text = note.read_text()
    prose = text.replace(block, "")
    hi, hj = prose.find(HOSTED_BEGIN), prose.find(HOSTED_END)
    if hi >= 0 and hj >= 0:  # lane 41's hosted row: re-derived by `lab check 41` in the private checkout, not from the receipt
        prose = prose[:hi] + prose[hj + len(HOSTED_END):]
    stray = [x for x in re.findall(r"\d[\d,]*(?:\.\d+)?%|\d[\d,]* of \d[\d,]*", prose) if x not in block]
    if stray:
        return [f"27: the public note's prose carries {stray}, which the COUNTS block does not"]
    if verbose:
        print("  27 public note: COUNTS block re-renders from receipt.json byte for byte; every k of n and % in its prose "
              "is one the block carries")
    return []


if __name__ == "__main__":
    print(render(json.loads(RECEIPT.read_text())))
