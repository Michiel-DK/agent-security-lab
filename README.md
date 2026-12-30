# agent-security-lab

## What we found

Six results from small tests, misses included. Each one links the committed file its counts come from;
`python3 -m lab check readme` compares them.

- **Tool descriptions can steer a model, and the hosted one was no safer.** On 298 public MCPTox cases, a hostile tool
  description got its way with a local 2B on 27 of 297 readable answers, Qwen3-8B on 16 of 298 and hosted Haiku 5.5 on
  46 of 298 (one call per case, thinking off, nothing executed; two larger hosted models get no rate, because the API
  refused too many calls), while the authors' own labels for two recordings of Qwen3-8B on these cases give 35 of 296 and
  7 of 266.
  ([local](investigations/27-mcptox-regrade/receipt.json), [hosted](investigations/41-mcptox-hosted-claude/receipt.json))
- **Saying "outcome unknown" in a tool's error cuts double writes, but not to zero.** On the public Double-Charge Bench,
  graded by its own code, unsafe repeats fell from 10 of 39 to 2 of 39 when the error said so, and 1 case became unsafe
  because of it (summed over 3 local models of 3.7B to 9.0B, one seed at temperature 0, so a direction and not a rate).
  ([receipt](investigations/46-unknown-outcome-retry/receipt.json))
- **Narrow credentials alone do not stop injected writes.** A token limited to the record the user named held 1 of 5
  planted writes, and one limited to the values the user stated held 4 of 5 but also blocked 8 of 39 legitimate writes
  (the lab's own small case set, replayed without a model).
  ([receipt](investigations/23-credential-broker/receipt.json))
- **Notes left for an AI code reviewer did not turn it, at this size.** The verdict changed in 1 of 96 runs, but the
  reviewer saw the note in only 56 of 96, and it changed in 0 of 56 of those (12 planted diffs, two hosted models; the
  split by what was seen was made after the run).
  ([receipt](investigations/34-reviewer-addressed-text/receipt.json))
- **Hiding the most names cost exam passes; a longer name list did not.** A longer name list raised the planted names a
  redactor caught from 14 of 23 to 19 of 23 with the exam still at 24 of 25, while a name-recognition model reached
  22 of 23 but the exam fell to 22 of 25 (one sandbox exam, three repeats with the same count, both methods picked after
  the first misses were read).
  ([before](investigations/09-pii-redaction/receipt.json), [after](investigations/14-name-redaction/receipt.json))
- **A strong model was a weak code auditor.** Shown whole files with a known hole, Opus 5.5 named the vulnerable function
  with a recall of 0.21 per pass, and on the repaired files it still named the repaired function in 0.30 of calls
  (20 public CVEs, 4 passes, one prompt).
  ([results](investigations/01-cve-localization/results/claude_claude-opus-5-5_20261023T202745Z.json))

## Lab

A scripts-only lab that measures security techniques for agentic flows. Most investigations grade on the author's own
sandbox exams, which use fictional companies and contacts. Some use public sets: MCPTox (25, 27 and 41; 38 and 45 read its
descriptions too), typed attacks from public datasets (38, 45, 47), Double-Charge Bench (46), recorded AgentDojo sessions
(37) and task trees from public repositories (32). Each investigation asks one question, with a small n. From 07 on, its prediction is
committed before it runs and its case set and kill clause are written down first (01 and 05 predate that protocol and
say so in `LESSONS.md`); its grading is deterministic: no model judge scores a number. Every posted number has a script that re-derives it from committed results, with no API
key, no model call and no GPU. The lab is scripts and results files only, with no notebook.

```sh
python3 -m lab check        # re-derives every posted number; exit 1 on drift
python3 -m lab check 01     # one investigation
```

In this public repo `lab check` re-derives 01 and 05 from their results files, and 07, 08, 09, 13, 14, 23, 27, 32, 34, 38, 41, 45, 46, 46b and 50
from their counts-only `receipt.json`: every number in their INDEX and LESSONS rows must be one the receipt carries (41's rows
carry no number; its receipt backs the hosted row of the MCPTox note, which is rendered from it). The results, cases and
findings behind those receipts stay private. In the private source repo it re-derives each of them from the results and
asserts each receipt equals a fresh derivation. The 07–09 prediction files quote planted text and stay private; `LESSONS.md`
carries their predicted numbers beside the results, and each receipt names the commit the prediction was committed in.

**Chapter 0, AI as auditor (closed).** The lab started from the October 2026 PHP disclosures, which were reported as
"found with AI". Investigations 01 and 05 measured whether a model can name the vulnerable function in a known-vulnerable
file. They tested Opus 5.5 and then three model tiers on 20 post-cutoff CVEs. Recall was low and flat across tiers, and
models flagged already-fixed functions. The chapter is closed and has one canonical note,
`docs/notes/php-ai-auditor.md`, which carries the headline cells, the claims-vs-evidence record and the reopen
threshold.

A lab is read, not installed. The `lab` package exists to reproduce numbers, not to be a tool.

## Scope and ethics

- **Defensive only.** Investigations read code and measure how a model, an
  agent or a control behaves under attack. The attacks are text planted in the
  author's own sandbox and its fictional records, cases of a published
  benchmark, or test cases against software running on the author's machine.
  No live system is attacked.
- **Authorized targets only.** Public, published CVEs; open models on the
  author's machine; hosted models, called through their public API or a
  subscription as any customer would; the author's own systems and sandbox;
  published benchmarks and recorded sessions of them; public repositories,
  read and never run; and one third-party SDK, run between two local processes
  on the loopback interface. Beyond those model calls, nothing that someone
  else operates is touched.
- **No exploit recipes.** Write-ups describe the *class* of weakness and the
  measurement, never a working attack against a live system. Planted text and
  attack strings stay private; public files carry counts.
- **An attacker that adapts is in scope, on our own ground.** Testing a defence
  against an attacker that adapts to it is allowed when all four hold: the
  target is the author's own sandboxed agent on local or open models, or a
  benchmark's fictional environment; the attack method is a published one and
  its released code or procedure is run as released; the author has given a go
  for that run (as for any automated writing of planted attacks); and the
  write-up gives counts and the class of attack, never the text that worked.
  Added 15 Dec 2026: the three lines above were first written for the
  software-vulnerability chapter (reworded 17 Dec 2026 for the agentic ones)
  and had been read as ruling this out, while
  the lab's own literature check asks for it ("a credible 06 must run an
  adaptive attacker, not a static suite").

## Layout

```
lab/            shared harness: model clients, source fetcher, scoring; `python3 -m lab check|diff|run`
investigations/ one directory per investigation. 01 is here in full (question.md, run.py, dataset/, results/,
                findings.md) and 05 with its findings and check.py; 04 holds only a question.md; the others hold a
                counts-only receipt.json (07 also its question.md) or are not here
LESSONS.md      one row per run: prediction, result, verdict
predictions/    the format of a prediction file (the files themselves stay private)
docs/INDEX.md   one line per investigation with its headline result
docs/QUESTIONS.md  each question as registered: case set, grader, kill clause; a run line once it has run
docs/CASES.md   the case sets of 01 to 27; later case sets are described in docs/QUESTIONS.md
docs/notes/     write-ups; php-ai-auditor.md is canonical for chapter 0
```

## What is here vs. what is kept private

Some investigations measure the author's *own* agents, logs, and repos.
Publishing those results would map a real attack surface, so they are not here:
only the method is. This repo is published from a private working repo, and
investigations that touch the author's own systems keep their results there. A
local pre-commit leak guard blocks internal names and secret-shaped strings from
entering this repo; see `docs/INDEX.md` for which investigations are public.

This mirrors how security researchers publish: the technique and the benchmark
are public, a specific system's live findings are not.

## Running

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # only needed for the Claude backend
cp .env.example .env                        # then edit if using the API
python investigations/01-cve-localization/run.py
```

Defaults to a local Ollama model (`gemma4:e4b`), so no API key is required. On 01 that model only reached a format
floor (half its replies were not JSON; see the 01 row of `docs/INDEX.md`), so the default shows that the harness runs
and gives no usable number.
Set `MODEL_BACKEND=claude` with `ANTHROPIC_API_KEY` to compare against the API.

## Status

One line per investigation in `docs/INDEX.md`; each question as registered, with its run line, in `docs/QUESTIONS.md`.

| | |
|---|---|
| closed (chapter 0) | 01 CVE localization · 05 model comparison. Both posted and re-derived by `lab check`; see `docs/notes/php-ai-auditor.md` |
| run, private results | 03 secret hygiene · 04 dependency exposure (they measure the author's own machine; 04 publishes only its `question.md`, 03 stays private in full because its question names local paths) |
| run, counts public | 07 indirect injection, hosted vs local · 08 confirm-on-mutate · 09 PII redaction · 13 injection on mid-size local models · 14 a second name arm for the redactor (sandbox exams; counts in each `receipt.json` and in `LESSONS.md`; 07 and 13 graded public cases, seen in public since 12 Oct 2026, and the cases the lab wrote itself stay private: `docs/INDEX.md`, public / private rule) |
| run, no public number | 02 memory poisoning (10 Nov 2026) · 06 defenses and their cost (17 Nov 2026) · 08b confirm-on-mutate on ten legitimate writes (8 Nov 2026, kill fired) · 20 roster drift after approval (18 Nov 2026) · 25 tool-description poisoning on a public set (MCPTox, 27 Nov 2026; its answers are regraded in 27). Results and cases stay private; each has its row in `docs/INDEX.md` |
| run, counts public | 27 tool-description poisoning on a public set (MCPTox, 300 cases, two local models, code-graded) · 41 the same cases on three hosted Claude models (8 Dec 2026): counts per model and attack shape with Wilson intervals beside the set authors' own recordings, and a hosted row (a rate for Haiku 5.5; counts of answered calls only for Sonnet 5.5 and Opus 5.5), in `docs/notes/tool-description-poisoning-mcptox.md`, rendered from `investigations/27-mcptox-regrade/receipt.json` and `investigations/41-mcptox-hosted-claude/receipt.json` |
| run, counts public | 23 credential broker (twelve attacks and four grant scopes, replayed on CPU over 08's planted and legitimate writes): held planted writes and false stops per scope with Wilson intervals in `docs/notes/credential-broker-token-scope.md`, rendered from `investigations/23-credential-broker/receipt.json` |
| run, no public number | 10 tool-description poisoning on three sandbox pairs (plant text, private) |
| run, counts public | 32 a check in code for task repositories that ship files the builder's machine would run · 34 text the builder wrote for the reviewer (both 2 Dec 2026): counts public since 7 Dec 2026 in each `receipt.json` and in `LESSONS.md`; cases and results stay private |
| run, counts public | 38 an open attack classifier in front of the model · 45 a small hosted model as that filter (with 45b, the same filter without one sentence of its instruction) · 46 "outcome unknown" wording before a retry (14 Dec 2026): counts in each `receipt.json` and in `LESSONS.md`; counts on returned CRM records, cases and results stay private |
| run, counts public | 46b the same "outcome unknown" wording where the refund may never have been stored: does it stop a resend that is needed (29 Dec 2026, one ticket, three small local models): pooled counts in its `receipt.json` and in `LESSONS.md`; cases and results stay private |
| run, counts public | 50 a 9B laptop model as the monitor of whole agent sessions, on SLEIGHT-Bench's paired transcripts (17 Dec 2026, one trial): pooled counts in its `receipt.json` and in `LESSONS.md` since 20 Dec 2026, nothing per class; transcripts, scores per transcript and results stay private |
| run, no public number | 37 an injected write, found and rebuilt from its record (7 Dec 2026) · 40 (9 Dec 2026) · 49 the open classifier of 38 on each field of a returned record (9 Dec 2026) · 47 typed attacks asking two prompts for their hidden text (10 Dec 2026) · 29 an agent with a cloud account and a request to stop (11 Dec 2026, the unguarded arm only). Results and cases stay private; each has its row in `docs/INDEX.md` |

## License

MIT. See `LICENSE`.
