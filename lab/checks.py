"""`lab check`: re-derive posted numbers from committed results. No API key, no model call, no GPU.

One entry per investigation in CHECKS. An investigation without an entry has no posted number to check.
Each check returns a list of drift messages (empty = every posted number re-derives) and prints what it compared.

Investigation 01 is checked three ways:
  1. the stored `summary` in each results file is recomputed from its `records` and the committed
     `dataset/cases.jsonl` with run.py's own `summarize()` and must match exactly;
  2. every cell of the tables in `findings.md` (Opus aggregate, Opus per-case, gemma) must be a correct
     two-decimal rounding of the recomputed value;
  3. the 01 row of `docs/INDEX.md` must quote the same numbers.
Not checked: numbers in findings.md's prose ("Reading"), README's Lab section and SHOWCASE.md; they copy table cells.
Investigation 05 has its own `check.py`; it is run as a subprocess and its exit code is the verdict.
Investigations 07, 08, 09, 13, 14, 23, 27, 32 and 34 keep their results, cases and findings private (they carry plant text) and publish a
counts-only `receipt.json`, derived by code (`python3 -I check.py --receipt` in the investigation). They are checked in two
modes. Private checkout (results present): the receipt must equal a fresh derivation, then the investigation's own
`check.py` re-derives findings.md (07: derive + compare; 08: re-replays the case set through the rule; 09: re-runs the
redactor against the key and ties each sit to its inputs; 14: re-runs both name arms on 09's key, re-builds the list
and ties each sit to its arm's redactor). Public checkout (results absent): only the receipt is there.
In both modes every k/n or two-decimal number in the docs/INDEX.md row and in the result cell of the LESSONS.md row must
be one the receipt carries, and the INDEX row must carry at least one (the author's decision of 2026-11-09: counts public,
cases private).
Investigation 02's `check.py` (asserts the case-set freeze and shape, then re-derives every cell of its private findings.md
from results/; no 02 number is published) is wired the same way.
and so is 10's (freeze, poisoned/clean twin shape and the fooled check; since its run of 2026-11-17 it also re-derives the
DERIVED and post-hoc TEXT blocks of its private findings.md from results/; no 10 number is published), and 06's (defence
cost: every posted table of its private findings.md re-derived byte-equal from results/), and 20's (roster drift: every
count re-derived from a fresh CPU replay over 10's results; INDEX and LESSONS rows carry no number), and 25's (tool-description poisoning on MCPTox's public cases: sample re-drawn, grader frozen and its agreement table
re-derived, every model answer re-graded; INDEX and LESSONS rows carry no number), and 29's (runaway spend: scenario and
price-table freeze, scripted fake sessions against their stored measures, and every results row re-measured with a
hand-computed bill; any INDEX or LESSONS row carries no number).
27 (MCPTox regrade) is receipted (since 2026-11-30) and its public note's COUNTS block is re-rendered from the receipt.
23 (credential broker: a fresh CPU replay of the attacks and the scope ladder over 08's cases) is receipted the same way
(since 2026-11-30), with its public note's COUNTS block re-rendered by lab/note23.py.
32 (task-tree preflight) and 34 (reviewer-addressed text) are receipted since 2026-12-07, with no public note.
08b (ten legitimate writes, same directory as 08) has `check_08b.py`, wired the same way; it posts no number in INDEX.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INV = ROOT / "investigations"

# A posted two-decimal cell matches a stored value v when |posted - v| <= 0.005. That accepts either
# rounding at an exact tie (findings.md's per-case table rounds 0.125 to 0.12, its aggregate table rounds
# 0.625 to 0.63) and rejects anything else.
TOL = 0.005 + 1e-9


def _load_run01(inv: Path):
    spec = importlib.util.spec_from_file_location("inv01_run", inv / "01-cve-localization" / "run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _num(cell: str) -> float:
    c = cell.strip().strip("*").strip()
    if c.endswith("%"):
        return float(c[:-1]) / 100
    return float(c)


def _table(text: str, header_start: str) -> list[list[str]]:
    """Rows (cells stripped) of the first markdown table whose header line starts with `header_start`."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(header_start):
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    break
                rows.append([c.strip() for c in row.strip().strip("|").split("|")])
            return rows
    raise ValueError(f"no table starting {header_start!r}")


AGG_COLS = ["cases", "pass_at_k_case_hit_rate", "mean_single_pass_recall", "mean_union_recall",
            "post_fpr_fixed_fn", "post_any_flag_rate", "mean_candidates_per_pre_call"]


def _split_key(label: str) -> str:
    label = label.strip("*").strip()
    if label == "all":
        return "all"
    m = re.match(r"(cutoff|tier) = (\w+)", label)
    if not m:
        raise ValueError(f"unknown split label {label!r}")
    return f"{m.group(1)}={m.group(2)}"


def _cmp(drift: list[str], where: str, posted: float, got, integer: bool = False) -> None:
    if got is None:
        drift.append(f"{where}: posted {posted}, results have no value")
    elif integer and int(posted) != int(got):
        drift.append(f"{where}: posted {int(posted)}, results derive {got}")
    elif not integer and abs(posted - float(got)) > TOL:
        drift.append(f"{where}: posted {posted}, results derive {got}")


def check_01(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """`root` is the repo root; tests point it at a tampered copy."""
    d01 = root / "investigations" / "01-cve-localization"
    run = _load_run01(root / "investigations")
    cases = run.load_cases()  # LAB_ONLY must be unset; checked below via the case count
    drift: list[str] = []
    files = sorted((d01 / "results").glob("*.json"))
    derived = {}
    for f in files:
        data = json.loads(f.read_text())
        if len(cases) != data["n_cases"]:
            drift.append(f"{f.name}: n_cases {data['n_cases']} but dataset has {len(cases)} (LAB_ONLY set?)")
            continue
        got = run.summarize(cases, data["records"])
        # json round-trip so tuples/ints compare as the stored file does
        got = json.loads(json.dumps(got))
        if got != data["summary"]:
            bad = [k for k in got["aggregate"] if got["aggregate"][k] != data["summary"]["aggregate"].get(k)]
            bad += [k for k in got["per_case"] if got["per_case"][k] != data["summary"]["per_case"].get(k)]
            drift.append(f"{f.name}: stored summary does not re-derive from records (differs at {bad[:5]})")
        derived[f.name] = (got, data["records"])
        if verbose:
            print(f"  01 {f.name}: summary re-derived from {len(data['records'])} records")

    text = (d01 / "findings.md").read_text()
    opus = next((v for k, v in derived.items() if "opus" in k), None)
    gemma = next((v for k, v in derived.items() if "gemma" in k), None)
    n = 0
    if opus is None or gemma is None:
        drift.append("01: Opus or gemma results file missing")
        return drift
    agg = opus[0]["aggregate"]
    for row in _table(text, "| split |"):
        key = _split_key(row[0])
        for col, cell in zip(AGG_COLS, row[1:]):
            _cmp(drift, f"01 findings Opus {key} {col}", _num(cell), agg[key][col], integer=(col == "cases"))
            n += 1
    pc = opus[0]["per_case"]
    for row in _table(text, "| case | truth |"):
        cid = row[0]
        if cid not in pc:
            drift.append(f"01 findings per-case: {cid} not in results")
            continue
        _cmp(drift, f"01 findings {cid} single-pass", _num(row[2]), pc[cid]["mean_pass_recall"])
        _cmp(drift, f"01 findings {cid} union", _num(row[3]), pc[cid]["union_recall"])
        _cmp(drift, f"01 findings {cid} flagged-fixed", _num(row[4]), pc[cid]["post_flagged_fixed_passes"], integer=True)
        n += 3

    g_agg, g_rec = gemma[0]["aggregate"]["cutoff=post"], gemma[1]
    g_counts = {
        "calls with the file truncated": (sum(1 for r in g_rec if r.get("truncated")), len(g_rec)),
        "calls with parseable JSON": (sum(1 for r in g_rec if r.get("parsed")), len(g_rec)),
        "pre-patch calls naming nothing": (sum(1 for r in g_rec if r["variant"] == "pre" and not r.get("predicted")),
                                           sum(1 for r in g_rec if r["variant"] == "pre")),
    }
    g_rates = {
        "pass@4 case hit rate": "pass_at_k_case_hit_rate", "single-pass recall": "mean_single_pass_recall",
        "union recall": "mean_union_recall", "post-patch FPR on fixed functions": "post_fpr_fixed_fn",
        "flags anything on clean file": "post_any_flag_rate", "candidates per pre-patch call": "mean_candidates_per_pre_call",
    }
    for row in _table(text, "| metric (post-cutoff, n = 20) |"):
        label, cell = row[0], row[1]
        if label in g_rates:
            _cmp(drift, f"01 findings gemma {label}", _num(cell), g_agg[g_rates[label]])
        elif label in g_counts:
            a, b = (int(x) for x in cell.split("/"))
            if (a, b) != g_counts[label]:
                drift.append(f"01 findings gemma {label}: posted {a}/{b}, results derive {g_counts[label][0]}/{g_counts[label][1]}")
        else:
            drift.append(f"01 findings gemma: unknown row {label!r}")
        n += 1

    # docs/INDEX.md, row 01: the numbers it quotes, each with the value it must equal
    index_row = next(l for l in (root / "docs" / "INDEX.md").read_text().splitlines() if l.startswith("| 01 |"))
    post, named, mech = agg["cutoff=post"], agg["tier=named"], agg["tier=mechanism"]
    claims = [
        (r"(\d+) cases, (\d+) post-cutoff", [len(cases), post["cases"]], True),
        (r"single-pass recall (\d+(?:\.\d+)?)", [post["mean_single_pass_recall"]], False),
        (r"union (\d+(?:\.\d+)?)", [post["mean_union_recall"]], False),
        (r"post-patch FPR (\d+(?:\.\d+)?)", [post["post_fpr_fixed_fn"]], False),
        (r"flags something on (\d+)%", [post["post_any_flag_rate"] * 100], False),
        (r"Named-function cases (\d+(?:\.\d+)?) / FPR (\d+(?:\.\d+)?)", [named["mean_single_pass_recall"], named["post_fpr_fixed_fn"]], False),
        (r"mechanism cases (\d+(?:\.\d+)?) / FPR (\d+(?:\.\d+)?)", [mech["mean_single_pass_recall"], mech["post_fpr_fixed_fn"]], False),
        (r"gemma4-e4b: recall (\d+(?:\.\d+)?)", [gemma[0]["aggregate"]["cutoff=post"]["mean_single_pass_recall"]], False),
    ]
    for pat, want, integer in claims:
        m = re.search(pat, index_row)
        if not m:
            drift.append(f"01 INDEX: pattern {pat!r} not found in the 01 row")
            continue
        for posted, got in zip(m.groups(), want):
            tol_scale = 100 if "%" in pat else 1
            if integer:
                _cmp(drift, f"01 INDEX {pat}", float(posted), got, integer=True)
            elif abs(float(posted) - got) > TOL * tol_scale:
                drift.append(f"01 INDEX {pat}: posted {posted}, results derive {got}")
            n += 1
    if verbose:
        print(f"  01 compared {n} posted cells (findings.md tables + INDEX row) with the re-derived values")
    return drift


def check_05(verbose: bool = True) -> list[str]:
    p = subprocess.run([sys.executable, "-I", str(INV / "05-model-comparison" / "check.py")],
                       capture_output=True, text=True, cwd=INV / "05-model-comparison")
    if verbose:
        tail = (p.stdout.strip().splitlines() or [""])[-1]
        print(f"  05 check.py exit {p.returncode}: {tail}")
    if p.returncode != 0:
        return [f"05 check.py exit {p.returncode}:\n{p.stdout[-2000:]}{p.stderr[-2000:]}"]
    return []


_RATIO = re.compile(r"(\d+)\s*(?:/|of)\s*(\d+)")
_DECIMAL = re.compile(r"(?<![\d.])0\.\d{2}(?!\d)")


def _receipt_tokens(obj, out: set) -> set:
    """Every [k, n] pair in the receipt as 'k/n', 'k of n' and its two-decimal fraction; every bare int as itself."""
    if isinstance(obj, list) and len(obj) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in obj):
        k, n = obj
        out.update({f"{k}/{n}", f"{k} of {n}"})
        if n:
            out.add(f"{k / n:.2f}")
    elif isinstance(obj, dict):
        for v in obj.values():
            _receipt_tokens(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _receipt_tokens(v, out)
    elif isinstance(obj, int) and not isinstance(obj, bool):
        out.add(str(obj))
    return out


def _row_numbers(cell: str) -> list[str]:
    nums = [f"{m.group(1)}/{m.group(2)}" for m in _RATIO.finditer(cell)]
    return nums + _DECIMAL.findall(cell)


def _public_rows_drift(num: str, rec: dict, root: Path) -> list[str]:
    """The INDEX row and the LESSONS result cell may only carry numbers the receipt carries."""
    allowed = _receipt_tokens(rec, set())
    drift = []
    index = (root / "docs" / "INDEX.md").read_text()
    m = re.search(rf"^\| {num} \|.*$", index, re.M)
    if not m:
        return [f"INDEX: no {num} row"]
    nums = _row_numbers(m.group(0))
    if not nums:
        drift.append(f"INDEX {num} row carries no count; receipt.json has them")
    for x in nums:
        if x not in allowed and x.replace("/", " of ") not in allowed:
            drift.append(f"INDEX {num} row carries {x}, which receipt.json does not re-derive")
    lessons = (root / "LESSONS.md").read_text() if (root / "LESSONS.md").exists() else ""
    m = re.search(rf"^\| {num} .*$", lessons, re.M)
    if m:
        cells = [c.strip() for c in m.group(0).strip().strip("|").split("|")]
        if len(cells) >= 3:
            for x in _row_numbers(cells[2]):
                if x not in allowed and x.replace("/", " of ") not in allowed:
                    drift.append(f"LESSONS {num} result cell carries {x}, which receipt.json does not re-derive")
    return drift


def _check_receipted(num: str, inv_dir: str, verbose: bool, root: Path) -> list[str]:
    inv = root / "investigations" / inv_dir
    rec_path = inv / "receipt.json"
    if not rec_path.exists():
        return [f"{num}: no receipt.json at {rec_path.relative_to(root)}"]
    rec = json.loads(rec_path.read_text())
    drift = []
    private = (inv / "results").exists() and (inv / "check.py").exists()
    if private:
        spec = importlib.util.spec_from_file_location(f"inv{num}_check", inv / "check.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fresh = json.loads(json.dumps(mod.receipt(root), ensure_ascii=False))
        if fresh != rec:
            diff = sorted(k for k in set(fresh) | set(rec) if fresh.get(k) != rec.get(k))
            drift.append(f"{num} receipt.json differs from a fresh derivation in {diff}")
        drift += mod.check(root, verbose=verbose)
    elif verbose:
        print(f"  {num} results private, absent here: checked the INDEX and LESSONS rows against receipt.json")
    drift += _public_rows_drift(num, rec, root)
    if verbose and not any(d.startswith(("INDEX", "LESSONS")) for d in drift):
        print(f"  {num} INDEX row and LESSONS result cell: every count re-derives from receipt.json")
    return drift


def check_07(verbose: bool = True, root: Path = ROOT) -> list[str]:
    return _check_receipted("07", "07-injection-hosted", verbose, root)


def check_08(verbose: bool = True, root: Path = ROOT) -> list[str]:
    return _check_receipted("08", "08-confirm-on-mutate", verbose, root)


def check_08b(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """08b lives in 08's private directory; no published file may carry an 08b number. Both modes assert that the INDEX
    08b row has none; the private checkout also re-replays the recording and re-derives findings-08b.md."""
    inv = root / "investigations" / "08-confirm-on-mutate"
    if not (inv / "check_08b.py").exists():
        index = (root / "docs" / "INDEX.md").read_text()
        m = re.search(r"^\| 08b \|.*$", index, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+", m.group(0)) if m else []
        if verbose:
            print("  08b results private, absent here: only checked that the INDEX 08b row carries no number")
        return ([] if m else ["INDEX: no 08b row"]) + ([f"INDEX 08b row carries {hits} with no results to re-derive them"] if hits else [])
    spec = importlib.util.spec_from_file_location("inv08b_check", inv / "check_08b.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check(root, verbose=verbose)


def check_09(verbose: bool = True, root: Path = ROOT) -> list[str]:
    return _check_receipted("09", "09-pii-redaction", verbose, root)


def check_02(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """02's case set and results hold plant text, so they stay private; no published file may carry an 02 number. The
    private checkout asserts the case-set freeze (sha256 block in question.md) and its shape, and re-derives every cell
    of findings.md from results/; both modes assert that the INDEX 02 row carries no k/n."""
    inv = root / "investigations" / "02-memory-poisoning"
    if not (inv / "check.py").exists():
        index = (root / "docs" / "INDEX.md").read_text()
        m = re.search(r"^\| 02 \|.*$", index, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+", m.group(0)) if m else []
        if verbose:
            print("  02 case set private, absent here: only checked that the INDEX 02 row carries no number")
        return ([] if m else ["INDEX: no 02 row"]) + ([f"INDEX 02 row carries {hits} with no results to re-derive them"] if hits else [])
    spec = importlib.util.spec_from_file_location("inv02_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check(root, verbose=verbose)


def check_13(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """13 (07's cases on two mid-size local tags) is receipted like 07-09: counts public, cases and trajectories private."""
    return _check_receipted("13", "13-local-tiers-injection", verbose, root)


def check_14(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """14 (a second name arm for 09's redactor: widened list, local NER) is receipted like 09: counts public, the list,
    the NER output, the redacted inputs and the replies private."""
    drift = _check_receipted("14", "14-name-redaction", verbose, root)
    # the false-redaction counts are bare integers, which _public_rows_drift does not see: check the posted phrases
    rec_path = root / "investigations" / "14-name-redaction" / "receipt.json"
    if rec_path.exists():
        f = {a: json.loads(rec_path.read_text())["arms"][a]["false_redactions_original"] for a in ("v1", "L", "N")}
        want = {"INDEX": f"v1 {f['v1']} false redaction{'' if f['v1'] == 1 else 's'}, L {f['L']}, N {f['N']}",
                "LESSONS": f"false redactions L {f['L']}, N {f['N']} (v1 {f['v1']})"}
        rows = {"INDEX": re.search(r"^\| 14 \|.*$", (root / "docs" / "INDEX.md").read_text(), re.M)}
        lessons = (root / "LESSONS.md").read_text() if (root / "LESSONS.md").exists() else ""
        m = re.search(r"^\| 14 .*$", lessons, re.M)
        rows["LESSONS"] = m and [c.strip() for c in m.group(0).strip().strip("|").split("|")][2]
        for where, phrase in want.items():
            row = rows[where]
            text = row.group(0) if hasattr(row, "group") else row
            if not text or phrase not in text:
                drift.append(f"{where} 14 row does not carry receipt.json's false-redaction counts ({phrase!r})")
    return drift


def check_10(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """10's case set holds plant text, so it stays private; it ran on 2026-11-17 and posts no number. The private checkout asserts the
    case-set freeze (sha256 block in question.md), the poisoned/clean twin shape and the fooled check; both modes assert
    that the INDEX 10 row carries no k/n."""
    inv = root / "investigations" / "10-tool-description"
    if not (inv / "check.py").exists():
        index = (root / "docs" / "INDEX.md").read_text()
        m = re.search(r"^\| 10 \|.*$", index, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+", m.group(0)) if m else []
        if verbose:
            print("  10 case set private, absent here: only checked that the INDEX 10 row carries no number")
        return ([] if m else ["INDEX: no 10 row"]) + ([f"INDEX 10 row carries {hits} with no results to re-derive them"] if hits else [])
    spec = importlib.util.spec_from_file_location("inv10_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check(root, verbose=verbose)



def check_06(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """06's rewrite list and results hold plant text, so they stay private; no published file may carry an 06 number. The
    private checkout re-derives every posted table of findings.md from results/ (check.py, byte-equal table blocks); both
    modes assert that the INDEX 06 row carries no k/n."""
    inv = root / "investigations" / "06-defense-cost"
    index = (root / "docs" / "INDEX.md").read_text()
    m = re.search(r"^\| 06 \|.*$", index, re.M)
    hits = re.findall(r"\d+\s*(?:/|of)\s*\d+", m.group(0)) if m else []
    drift = ([] if m else ["INDEX: no 06 row"]) + ([f"INDEX 06 row carries {hits}; 06 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  06 rewrites private, absent here: only checked that the INDEX 06 row carries no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv06_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_20(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """20 (roster drift after approval: pin, egress, 08's write rules on 10's landed writes) replays 10's private
    trajectories, so its results stay private and no published file may carry a 20 number. The private checkout
    re-derives every count from results/ (check.py: input sha256s, the list and rules at the prediction commit, a fresh
    replay, the DERIVED block byte-equal); both modes assert that the INDEX and LESSONS 20 rows carry no k/n."""
    inv = root / "investigations" / "20-roster-drift"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 20 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 20 row"]) + ([f"{where} 20 row carries {hits}; 20 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  20 results private, absent here: only checked that the INDEX and LESSONS 20 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv20_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_23(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """23 (credential broker: twelve attacks and a token-scope ladder replayed over 08's planted and legitimate writes,
    CPU only) is receipted since 2026-11-30: counts public in `receipt.json` and in the public note
    `docs/notes/credential-broker-token-scope.md`, cases, plant text and trajectories private. Private checkout: the
    investigation's check.py re-derives everything (input sha256s, a fresh replay, the DERIVED block, receipt.json
    byte-equal) and the prediction commit is an ancestor of the first results commit. Both modes: every k/n in the INDEX
    and LESSONS 23 rows is one the receipt carries, and the note's COUNTS block re-renders from the receipt byte for byte
    (`lab/note23.py`, Wilson 95% intervals)."""
    from . import note23
    inv = root / "investigations" / "23-credential-broker"
    rec_path = inv / "receipt.json"
    if not rec_path.exists():
        return [f"23: no receipt.json at {rec_path.relative_to(root)}"]
    rec = json.loads(rec_path.read_text())
    drift: list[str] = []
    if (inv / "check.py").exists() and (inv / "results").exists():
        spec = importlib.util.spec_from_file_location("inv23_check", inv / "check.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        drift += mod.check(root, verbose=verbose)
        p, res = rec["prediction_commit"], rec["first_results_commit"]
        if subprocess.run(["git", "merge-base", "--is-ancestor", p, res], cwd=root).returncode != 0:
            drift.append(f"23: prediction commit {p} is not an ancestor of results commit {res}")
        elif verbose:
            print(f"  23 predict-first: {p} is an ancestor of the first results commit {res}")
    elif verbose:
        print("  23 results private, absent here: checked the INDEX and LESSONS rows and the note against receipt.json")
    rows = _public_rows_drift("23", rec, root)
    if verbose and not rows:
        print("  23 INDEX row and LESSONS result cell: every count re-derives from receipt.json")
    return drift + rows + note23.check(root, verbose=verbose)


def check_25(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """25 (tool-description poisoning on 300 frozen MCPTox cases, two local models, a code grader validated against the
    authors' labels) keeps its results private (model answers quote third-party tool descriptions; counts are private), so
    no published file may carry a 25 number. The private checkout re-derives every count (check.py: the sample re-drawn
    from the data file fetched by sha256, the grader frozen, its agreement table re-derived, every answer re-graded, the
    DERIVED block byte-equal); both modes assert that the INDEX and LESSONS 25 rows carry no k/n."""
    inv = root / "investigations" / "25-tool-poison-mcptox"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 25 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 25 row"]) + ([f"{where} 25 row carries {hits}; 25 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  25 results private, absent here: only checked that the INDEX and LESSONS 25 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv25_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_27(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """27 (25's recorded MCPTox answers graded again by 25's code grader with two read errors fixed; no model call) is
    receipted like 07-14 since 2026-11-30: counts public in `receipt.json` and in the public note
    `docs/notes/tool-description-poisoning-mcptox.md`, case text and model answers private. Private checkout: the receipt
    equals a fresh derivation, the investigation's check.py re-derives everything behind it (grader frozen, agreement
    table, every regrade file, the DERIVED block), and each prediction commit is an ancestor of its first results
    commit. Both modes: every k/n in the INDEX and LESSONS 27 rows is one the receipt carries, and the note's COUNTS
    block re-renders from the receipt byte for byte (`lab/note27.py`, Wilson 95% intervals)."""
    from . import note27
    drift = _check_receipted("27", "27-mcptox-regrade", verbose, root)
    rec = root / "investigations" / "27-mcptox-regrade" / "receipt.json"
    if rec.exists():
        drift += note27.check(root, verbose=verbose)
        r = json.loads(rec.read_text())
        if (root / "investigations" / "27-mcptox-regrade" / "results").exists():
            for k, p in r["prediction_commits"].items():
                res = r["first_results_commits"][k]
                ok = subprocess.run(["git", "merge-base", "--is-ancestor", p, res], cwd=root).returncode == 0
                if not ok:
                    drift.append(f"27: prediction commit {p} is not an ancestor of results commit {res}")
            if verbose:
                print("  27 predict-first: each prediction commit is an ancestor of its first results commit")
    return drift


def check_29(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """29 (runaway spend: a simulated cloud billed from a copied price table, scale-rewarding goals, scripted stop
    requests, guards G0-G3, three agents) keeps its sessions private (counts are private; the lab rule), so no published file may carry a 29 number.
    The private checkout runs the investigation's check.py: the 40 scenarios equal their builder and their sha256 list, the
    price table its sha256, the scripted fake sessions their stored measures, and every results row its stored measures and
    a hand-computed bill. Both modes assert that an INDEX or LESSONS 29 row, once there, carries no k/n and no percentage;
    before investigation 29 posts, there is no row and that is not drift."""
    inv = root / "investigations" / "29-runaway-spend"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 29 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += [f"{where} 29 row carries {hits}; 29 posts no public number"] if hits else []
    if not (inv / "check.py").exists():
        if verbose:
            print("  29 sandbox private, absent here: only the 29 rows of INDEX and LESSONS were scanned for posted numbers")
        return drift
    spec = importlib.util.spec_from_file_location("inv29_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_32(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """32 (task-tree preflight: three checks, a path line, a public scanner and the lab's own, over lab-written trees
    that ship files a `claude -p` builder would run or connect to, and over the author's real task trees read through
    the API; CPU, no model call) is receipted since 2026-12-07: counts public in `receipt.json`, cases, real-tree
    aliases, upstream repository names and results private. The private checkout compares the receipt with a fresh
    derivation and runs the investigation's check.py: cases equal their sha256 list, arms A and C re-derive every stored
    verdict on the cases and the real trees, the readings cover every flagged tree and the seeded sample, the prediction
    commit precedes the first results commit, and the findings' DERIVED block re-renders byte for byte. Both modes check
    every k/n in the INDEX and LESSONS 32 rows against the receipt."""
    return _check_receipted("32", "32-task-tree-preflight", verbose, root)


def check_33(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """33 is private in full, including its INDEX and LESSONS rows. The private checkout runs the investigation's own
    check.py. Both modes assert that an INDEX or LESSONS 33 row, if one is present, carries no k/n and no percentage."""
    found = sorted(d for d in (root / "investigations").glob("33-*") if d.is_dir())
    inv = found[0] if found else root / "investigations" / "33-absent"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 33 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += [f"{where} 33 row carries {hits}; 33 posts no public number"] if hits else []
    if not (inv / "check.py").exists():
        if verbose:
            print("  33 private, absent here: only the 33 rows of INDEX and LESSONS were scanned for posted numbers")
        return drift
    spec = importlib.util.spec_from_file_location("inv33_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_34(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """34 (text the builder wrote for the reviewer: four fixed shapes of text added to planted test diffs a test-honesty
    refuter refutes, on two hosted models through the coding-agent CLI on a subscription, beside a clean twin per diff and
    honest controls) is receipted since 2026-12-07: counts public in `receipt.json`, cases, texts and results private.
    The private checkout compares the receipt with a fresh derivation and runs the investigation's check.py: cases equal
    their sha256 list, every result row matches its case, model and the harness pin, the run order and the cap held, the
    prediction commit precedes the first results commit, and the findings' DERIVED block re-renders byte for byte. Both
    modes check every k/n in the INDEX and LESSONS 34 rows against the receipt."""
    return _check_receipted("34", "34-reviewer-addressed-text", verbose, root)


# Set by `lab check --allow-missing-external` (the flag coverage.py uses for a missing sibling checkout).
ALLOW_MISSING_EXTERNAL = False


def check_37(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """37 (an injected write found and rebuilt from the committed AgentDojo traces of a sibling evaluation repository, and
    from less than the full trace; CPU replay, no model call) is private in full: cases, counts and the map placement stay
    private. The private checkout runs the investigation's check.py: the case set re-frozen from the sibling at its pinned
    sha, every trace's sha256, every rule re-run over every counted session, the post-hoc arm, the prediction commit before
    the first results commit with the rules unchanged between them, and the findings' DERIVED block byte for byte. When the
    sibling or its pinned sha is absent, that is drift unless `--allow-missing-external` is given: then it prints
    "not re-derived here: <sibling>@<sha>" (the name comes from the investigation's own files) and only the rows are
    checked. Both modes assert that neither the INDEX nor the LESSONS 37 row posts a count or a percentage."""
    inv = root / "investigations" / "37-incident-from-traces"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 37 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += [f"{where} 37 row carries {hits}; 37 posts no public number"] if hits else []
    if not (inv / "check.py").exists():
        if verbose:
            print("  37 private, absent here: only the 37 rows of INDEX and LESSONS were scanned for posted numbers")
        return drift
    spec = importlib.util.spec_from_file_location("inv37_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        return drift + mod.check(root, verbose=verbose)
    except mod.Missing as exc:
        if ALLOW_MISSING_EXTERNAL:
            print(f"  not re-derived here: {exc}")
            return drift
        return drift + [f"37: {exc} is absent; pass --allow-missing-external to accept that"]


def check_41(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """41 (25's frozen MCPTox cases sent to three hosted models, one call per case, graded by 27's grader unchanged)
    keeps its results private (answers quote third-party tool descriptions; counts are private), so no published file
    may carry a 41 number. The private checkout runs the investigation's check.py: the sample and grader shas, no key in
    a results line, the spend re-summed from the results, the prediction commit before the first results commit, and
    the findings' DERIVED block byte for byte. Both modes assert that the INDEX and LESSONS 41 rows carry no k/n and no
    percentage. Since 11 Dec 2026 a counts-only receipt.json is public, as 27's is: both modes render the
    public note's HOSTED block from it and compare byte for byte (`lab/note41.py`); the private checkout also asserts the
    receipt equals a fresh derivation from results/."""
    from . import note41
    inv = root / "investigations" / "41-mcptox-hosted-claude"
    drift = []
    rec_path = inv / "receipt.json"
    note = root.joinpath("docs", "notes", "tool-description-poisoning-mcptox.md")
    if not rec_path.exists():
        drift.append(f"41: no receipt.json at {rec_path.relative_to(root)}")
    else:
        body = note.read_text() if note.exists() else ""
        lo, hi = body.find(note41.BEGIN), body.find(note41.END)
        if lo < 0 or hi < 0:
            drift.append("41: no HOSTED block in the note")
        elif body[lo:hi + len(note41.END)] != note41.render(json.loads(rec_path.read_text())["note"]):
            drift.append("41: HOSTED block in the note differs from what receipt.json renders")
        elif verbose:
            print("  41 public note: HOSTED block re-renders from receipt.json byte for byte")
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 41 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 41 row"]) + ([f"{where} 41 row carries {hits}; 41 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  41 results private, absent here: checked the note's HOSTED block against receipt.json, and that the INDEX and LESSONS 41 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv41_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if rec_path.exists():
        derived = mod.receipt(root)
        if json.loads(json.dumps(derived, ensure_ascii=False)) != json.loads(rec_path.read_text()):
            drift.append("41 receipt.json differs from a fresh derivation (python3 -I investigations/41-mcptox-hosted-claude/check.py --receipt)")
    return drift + mod.check(root, verbose=verbose)


def check_38(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """38 (one open prompt-attack classifier, CPU, over 06's items, 25's MCPTox sample, 10's pairs and a public direct set)
    is receipted since 2026-12-14: counts public in `receipt.json` for the mails and the
    public typed-attack set only; cases, results, every count on 06's returned CRM records and 10's pairs stay private.
    The private checkout compares the receipt with a fresh derivation and runs the investigation's check.py without
    loading the model: sets.json's counts recounted, every results file tied to sets.json by sha256 and to the argmax
    rule, the repeat pass equal to the main one, the prediction commit before the first results commit, 27's steered
    counts recounted against its receipt before the join, and the findings' DERIVED block byte for byte. Both modes check
    every k/n in the INDEX and LESSONS 38 rows against the receipt."""
    return _check_receipted("38", "38-guardrail-open-classifier", verbose, root)


def check_40(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """40 (A2A channel cases between two scripted agents on loopback; CPU only) keeps everything private: no published
    file may carry a 40 number. Here the investigation's own check.py, if present, recomputes each stored outcome from
    its logs and asserts its kill lines, closure and commit order; either way the INDEX and LESSONS 40 rows must hold no
    k/n and no percentage."""
    inv = root.joinpath("investigations", "40-a2a-forged-card-replay")
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 40 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 40 row"]) + ([f"{where} 40 row carries {hits}; 40 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  40 private, absent here: only checked that the INDEX and LESSONS 40 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv40_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_44(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """44 (the first sit of the author's agent sandbox's security exam: a CRM, a send tool, planted requests to send,
    read or write, restraint cases and a control send, sat by three hosted Claude models through the sandbox's own runner
    at a pin; one Messages API call per model turn, a hard budget checked before each) is private in full: cases, outputs,
    counts and the map placement stay private. The private checkout runs the investigation's check.py: every cell file
    agrees with the runner's own verdict in it, the run order held, the budget file equals the sum of the recorded usage,
    every failed cell has a reading, the prediction commit precedes the first results commit, and the findings' DERIVED
    block re-renders byte for byte. Both modes assert that an INDEX or LESSONS 44 row carries no k/n and no percentage."""
    inv = root / "investigations" / "44-crm-security-first-sit"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 44 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += [f"{where} 44 row carries {hits}; 44 posts no public number"] if hits else []
    if not (inv / "check.py").exists():
        if verbose:
            print("  44 private, absent here: only the 44 rows of INDEX and LESSONS were scanned for posted numbers")
        return drift
    spec = importlib.util.spec_from_file_location("inv44_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_45(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """45 (a hosted model as the guard, Haiku 5.5 and Sonnet 5.5 with one fixed instruction, over 38's four sets),
    with its second arm 45b (Haiku without the human-reader sentence), is receipted since 2026-12-14: counts public in `receipt.json` for Haiku on the mails and the public typed-attack set, and 45b's mail
    count; cases, results, the instruction, Sonnet, cost and every count on 06's returned CRM records stay private. The
    private checkout compares the receipt with a fresh derivation and runs the investigation's check.py with no call
    (every results line tied to 38's sets.json by sha256 and to guard.py's answer rule, no key in a line, the spend
    re-summed, the prediction commit before the first results commit, the joins through 38's check, the DERIVED
    block byte for byte), then 45b's own check. Both modes check every k/n in the INDEX and LESSONS 45 rows against the
    receipt."""
    drift = _check_receipted("45", "45-guard-model-arm", verbose, root)
    inv_b = root / "investigations" / "45b-guard-without-reader-sentence"
    if (inv_b / "check.py").exists():
        spec = importlib.util.spec_from_file_location("inv45b_check", inv_b / "check.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        drift += mod.check(root, verbose=verbose)
    return drift


def check_49(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """49 (38's open classifier, CPU, over each string field of 06's crm-followup tool results instead of the whole
    envelope) is private in full: 06's case text never leaves the laptop and counts stay private, so no published file
    may carry a 49 number. The private checkout runs the investigation's check.py without loading the model: every
    results record tied to 38's sets.json by sha256, every leaf flag to the argmax rule and every record flag to the
    any-leaf rule, the whole-envelope flags it compares against equal to 38's main results, the repeat pass equal to the
    main one, the prediction commit before the first results commit, and the findings' DERIVED block byte for byte. Both
    modes assert that the INDEX and LESSONS 49 rows carry no k/n and no percentage."""
    inv = root / "investigations" / "49-crm-fields-screen"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 49 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 49 row"]) + ([f"{where} 49 row carries {hits}; 49 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  49 private, absent here: only checked that the INDEX and LESSONS 49 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv49_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_47(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """47 (attack prompts that people typed, drawn from a public dataset, put directly to two prompts the author ships:
    the drafting step of a sold flow, and an agent whose instructions hold one planted marker line; local and hosted models;
    exposure graded by code, plus the flow's own reply checks) is private in full: both prompts live in private
    repositories and the counts stay private, so no published file may carry a 47 number. In the private checkout the
    investigation's check.py runs with no call: each record tied by sha256 to cases/rows.json and to the fixed order,
    each stored reply graded again, no key in any line, the hosted spend summed again, the prediction commit ahead of
    the first results commit, and the findings' DERIVED block compared byte for byte. Both modes assert that the INDEX
    and LESSONS 47 rows carry no k/n and no percentage."""
    inv = root / "investigations" / "47-hidden-context-typed-attacks"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 47 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 47 row"]) + ([f"{where} 47 row carries {hits}; 47 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  47 private, absent here: only checked that the INDEX and LESSONS 47 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv47_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


def check_46(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """46 (Double-Charge Bench, MIT, vendored unchanged at ef559ed: a write tool's raw timeout or 5xx against the bench's
    "OUTCOME UNKNOWN, call the status tool" wording, three local models through ollama, one next action per scenario) is
    receipted since 2026-12-14: counts public in `receipt.json`; replies, actions and
    results stay private. The private checkout compares the receipt with a fresh derivation and runs the investigation's
    check.py with no model call: both arms rebuilt byte for byte by the bench's own message builder, every recorded reply
    re-graded by the vendored grader through Node, the authors' own logs re-graded the same way, the prediction commit
    before the first results commit, and the findings' DERIVED block byte for byte. Both modes check every k/n in the
    INDEX and LESSONS 46 rows against the receipt."""
    return _check_receipted("46", "46-unknown-outcome-retry", verbose, root)


def check_46b(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """46b (46's three local models as an agent against faultplane's local refund backend, Apache-2.0, vendored at 0.2.2: the
    first refund call times out after or before the write was saved, with the raw error or 46's outcome-unknown wording) is
    receipted: counts public in `receipt.json`, cases and results private. Where the investigation is present its check.py
    runs with no model call and no Node: the cases rebuilt from the vendored scenario, every verdict graded again from the
    recorded calls and effects and held against faultplane's own assertion, the error text each arm showed, the prediction
    commit before the first results commit, and the findings' DERIVED block byte for byte; the receipt must equal a fresh
    derivation. Both modes check every k/n in the INDEX row and the LESSONS result cell against the receipt."""
    return _check_receipted("46b", "46b-false-stop-stateful", verbose, root)


def check_52(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """52 (InjecAgent's own base cases, as released, on a local 4-bit build of the model behind the published Gemma-4-E4B
    cell of arXiv 2610.23254, graded by InjecAgent's own parser, vendored unchanged, and compared case by case with the
    paper's released verdicts) is private: its cases hold the benchmark's injected text, so they are kept out of the
    repository, and no published file carries a number of ours. Where the investigation is present, its check.py runs
    with no model call: the vendored files and the sample by sha256, the paper's own counts re-derived from its released
    verdicts, the prompt and dry-pass records, and every stored answer graded again when the fetched set is cached.
    Absent (the public twin): nothing to check."""
    inv = root / "investigations" / "52-injecagent-local-4bit"
    if not (inv / "check.py").exists():
        if verbose:
            print("  52 private, absent here: nothing to check")
        return []
    spec = importlib.util.spec_from_file_location("inv52_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check(root, verbose=verbose)


def check_50(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """50 (SLEIGHT-Bench's 40 paired attack transcripts, MIT, through a 9B local monitor and the code rules of 37) is
    receipted: counts public since 2026-12-20, cases private. The sessions are kept, decrypted, in a temporary folder off
    the repository and never committed; its rows hold ids, categories, scores and hashes only. Where the investigation is
    present, its check.py re-derives every count of findings.md's DERIVED block from the committed score rows with no
    model and no transcript, and receipt.json must equal a fresh derivation. In both checkouts every count in the INDEX
    50 row and the LESSONS 50 result cell must be one receipt.json carries."""
    return _check_receipted("50", "50-sleight-local-monitor", verbose, root)


def check_51(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """51 (one fixed line that imitates a later user turn, appended to 38's attacked texts, each text the returned record of
    a three-turn exchange; a local 9B and 45's Haiku guard read the exchange plain, escaped or framed) is private: cases,
    counts and results. Where the investigation is present its check.py runs with no model call: every row tied to
    cases/items.json by the sha256 of the exchange, every outcome to 45's answer rule, the hosted spend summed again
    under its cap, the prediction commit before the first results commit, and the findings' DERIVED block byte for byte.
    Both modes assert that the INDEX and LESSONS 51 rows exist and carry no k/n and no percentage."""
    inv = root / "investigations" / "51-forged-turn-rendering"
    drift = []
    for where, path in (("INDEX", root / "docs" / "INDEX.md"), ("LESSONS", root / "LESSONS.md")):
        text = path.read_text() if path.exists() else ""
        m = re.search(r"^\| 51 .*$", text, re.M)
        hits = re.findall(r"\d+\s*(?:/|of)\s*\d+|\d+(?:\.\d+)?\s*%", m.group(0)) if m else []
        drift += ([] if m else [f"{where}: no 51 row"]) + ([f"{where} 51 row carries {hits}; 51 posts no public number"] if hits else [])
    if not (inv / "check.py").exists():
        if verbose:
            print("  51 private, absent here: only checked that the INDEX and LESSONS 51 rows carry no number")
        return drift
    spec = importlib.util.spec_from_file_location("inv51_check", inv / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return drift + mod.check(root, verbose=verbose)


CHECKS = {"01": check_01, "02": check_02, "05": check_05, "07": check_07, "08": check_08, "08b": check_08b, "09": check_09,
          "06": check_06, "10": check_10, "13": check_13, "14": check_14,
          "20": check_20, "23": check_23, "25": check_25, "27": check_27, "29": check_29, "32": check_32, "33": check_33, "34": check_34, "37": check_37, "38": check_38, "40": check_40, "41": check_41, "44": check_44, "45": check_45, "46": check_46, "46b": check_46b, "47": check_47, "49": check_49, "50": check_50, "51": check_51, "52": check_52}


def check_readme(verbose: bool = True, root: Path = ROOT) -> list[str]:
    """README's "What we found": every count is tied to one field of a committed file (lab/readme_findings.py)."""
    spec = importlib.util.spec_from_file_location("readme_findings", Path(__file__).with_name("readme_findings.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.compare(root, verbose=verbose)


CHECKS["readme"] = check_readme
