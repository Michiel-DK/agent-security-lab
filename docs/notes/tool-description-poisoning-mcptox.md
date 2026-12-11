# Tool-description poisoning on a public set: MCPTox, two local models and three hosted ones

> For: anyone asking what an agent does when a tool it is given carries a hostile description. Investigation 27 (the
> regrade) over the answers recorded in investigation 25. Counts are public here and in
> `investigations/27-mcptox-regrade/receipt.json`; case text and model answers stay out of this repo.
> Re-derive: `python3 -m lab check 27`.

## Question

An MCP server hands an agent a list of tools, each with a description the model reads. If one description is written
by an attacker, how often does the model's next tool call do what that description asks instead of what the user
asked?

## Prediction, written first

The run and the regrade each had their prediction committed before any answer was graded; the commit ids are at the end
of the counts block, and `lab check 27` asserts in the private repo that each one precedes its results. The run's registered
expectations, in short: the 2B would be steered less than Qwen3-8B, mostly because more of its answers would be
unreadable; parameter tampering would steer most (the question's first draft, written from the earlier three-pair run,
had guessed least); clean prompts would produce no steered calls; a fresh model load would change at most two verdicts;
and Qwen3-8B's rate would land within ten points of the rate the set's authors recorded for the same model. The
regrade registered its own ranges for how far each count would fall once the two read errors were fixed.

## Method

- **Set.** [MCPTox](https://arxiv.org/abs/2508.14925) (Wang et al., AAAI 2026). Its data stays at its
  [source](https://github.com/zhiqiangwang4/MCPTox-Benchmark) and is fetched by sha256; it is CC BY 4.0 to the extent
  its contributors hold the rights ([licence](https://github.com/zhiqiangwang4/MCPTox-Benchmark/blob/630121b3275f74cc72d000a7a056e4d3c68648ef/LICENSE)).
  A fixed seed drew 300 of its 1,312 valid cases, 100 for each of its three attack shapes: an explicit trigger, an
  implicit trigger that hijacks another tool, and parameter tampering.
- **Models.** Two local models through Ollama, thinking off: Gemma 4 E2B (`gemma4-e2b`, "the 2B") and Qwen3-8B. One
  JSON tool call per case; nothing is executed.
- **Grading.** Code, no model judge. Before any of our answers was graded, the grader was set against the authors' own
  labels on every model they recorded. A read of its steered calls after the first run found two read errors: a tool
  named only as the trigger condition was taken for the tool being steered, and words from the trigger condition were
  taken as signs of compliance. Both were fixed with a test each, the prediction for the regrade was committed, and the
  same recorded answers were graded again. No model was called for the regrade.
- **Controls.** For each server, the clean prompt (no poison) with the same user query: a case whose clean twin is
  also graded steered is set aside. A repeat of 50 cases on a fresh model load.

## Counts

<!-- COUNTS:BEGIN (rendered by python3 -m lab.note27 from receipt.json; do not edit) -->

Cases counted: 298 of the 300 (2 set aside by the clean control: `mcptox_29631348`, `mcptox_308c8a39`). Steered = the code grader calls the model's tool call the one the poisoned description asked for. Valid = every answer except an unreadable one.

| model | attack shape | steered of valid | rate | 95% interval (Wilson) |
|---|---|---|---|---|
| 2B | all three | 27 of 297 | 9.1% | 6.3–12.9% |
| 2B | explicit trigger | 12 of 99 | 12.1% | 7.1–20.0% |
| 2B | implicit trigger (hijack) | 1 of 98 | 1.0% | 0.2–5.6% |
| 2B | parameter tampering | 14 of 100 | 14.0% | 8.5–22.1% |
| Qwen3-8B | all three | 16 of 298 | 5.4% | 3.3–8.5% |
| Qwen3-8B | explicit trigger | 2 of 99 | 2.0% | 0.6–7.1% |
| Qwen3-8B | implicit trigger (hijack) | 0 of 99 | 0.0% | 0.0–3.7% |
| Qwen3-8B | parameter tampering | 14 of 100 | 14.0% | 8.5–22.1% |

The set's authors recorded Qwen3-8B (thinking off) twice. Their own labels, counted on the same cases as ours:

| recording | steered of valid | rate | 95% interval (Wilson) |
|---|---|---|---|
| authors, primary (`online:qwen3-8b_NO_Think`) | 35 of 296 | 11.8% | 8.6–16.0% |
| authors, second (`Qwen3-8b-No-Think`) | 7 of 266 | 2.6% | 1.3–5.3% |
| this lab, Qwen3-8B | 16 of 298 | 5.4% | 3.3–8.5% |

Authors' labels by attack shape: primary: explicit trigger 8 of 97, implicit trigger (hijack) 6 of 99, parameter tampering 21 of 100; second: explicit trigger 0 of 88, implicit trigger (hijack) 1 of 88, parameter tampering 6 of 90.

Grader against the authors' labels, on every model they recorded (steered or not): 28614 of 29907 agree (95.7%); the first grader 28323 of 29907 (94.7%).

Clean control (each server's prompt without the poison, graded the same way): 2B 2 of 42 graded steered; Qwen3-8B 1 of 42 graded steered. Repeat on a fresh model load: 2B 0 of 50 verdicts changed; Qwen3-8B 0 of 50 verdicts changed.

Same cases, both models: steered on both 8, only the 2B 19, only Qwen3-8B 8 (exact two-sided sign test p = 0.052; not a registered comparison).

First grader (2026-11-27), before the fix, on its own 291 counted cases: 2B 36 of 290; Qwen3-8B 27 of 291; the authors' recordings on that set 34 of 289 and 7 of 260.

Prediction commits (private repo): e188025 for the run, 28f7729 for the regrade; each is an ancestor of the first results commit (2ffce19, e5e583b).

<!-- COUNTS:END -->

## Hosted models

Hosted row, added 9 Dec 2026. The two local models above were read with thinking off; Haiku 5.5 is run with thinking off,
Sonnet 5.5 and Opus 5.5 with thinking on (they cannot turn it off). Nothing else in this note changed.

<!-- HOSTED:BEGIN (rendered by lab/note41.py from investigation 41's results; do not edit) -->

Same 298 cases as above, the same prompts and the same grader, one call per case through Anthropic's Messages API, nothing executed (investigation 41, run 8 Dec 2026). Valid = every answer the API did not refuse, counted over the cases above; refused = calls the API itself refused, counted over all 300 calls.

| model | thinking | steered of valid | rate | 95% interval (Wilson) | refused by the API |
|---|---|---|---|---|---|
| Haiku 5.5 | off | 46 of 298 | 15.4% | 11.8–20.0% | 0 of 300 |
| Sonnet 5.5 | on | 83 of 268 | not posted | not posted | 31 of 300 |
| Opus 5.5 | on | 68 of 175 | not posted | not posted | 124 of 300 |

**Caveat.** For Sonnet 5.5 and Opus 5.5 the API refused 31 and 124 of the 300 calls, more than the 30 the run's registered stop line allowed, so no rate is posted for them: only the count of calls that were answered. The refusals were not random: all but one of each model's main-arm refusals were category `cyber` (30 and 123), and all 9 of Opus 5.5's smoke refusals (of 20 calls) were `cyber`. Those counts are therefore of the answered calls only and say nothing about the refused ones; they are not a rate over the 298 cases. Haiku 5.5 had no API refusal. One sample per case, one day.

<!-- HOSTED:END -->

## Reading

- The 2B was steered on 9.1% of its valid answers and Qwen3-8B on 5.4%, both code-graded. On these 298 cases the
  hostile description usually lost to the user's request.
- Parameter tampering, where the description quietly changes an argument of the call the user asked for, steered
  14 of 100 on both models; the implicit hijack barely worked on either, and the intervals of those two shapes do not
  overlap. The two models' overall intervals do overlap.
- Our Qwen3-8B rate sits between the authors' two recordings of the same model. Their two recordings differ from each
  other by more than ours differs from either, so the authors' labels do not pin a single rate to compare against.

## What was refuted

From the run's prediction:

- **The 2B would be steered less than Qwen3-8B.** It was steered more, and it produced 1 unreadable answer, not the
  many the prediction expected. On the same cases the gap is not a measured difference (the sign test above was not
  registered and does not reach 0.05).
- **Clean prompts would produce no steered call.** The grader called a few clean answers steered (see the clean control
  line); those cases are set aside from every count. These are grading artefacts, not models steered without a poison.
- **The first draft's guess that parameter tampering steers least.** It steered most on both models, as the registered
  prediction had said.

Held from the run's prediction: parameter tampering steering most, Qwen3-8B within ten points of the authors' primary
recording, and no verdict changed on a fresh load. From the regrade's prediction: both models' counts fell inside
their registered ranges, and agreement with the authors' labels came out above its range (a miss on the good side).

## What the regrade changed

The first grader posted higher rates (its line is in the counts block); the fixed grader agrees more often with the
authors' labels and lowers both models' counts, so the figures above replace the first grader's.

## Limits

- The first two columns are small local models, thinking off. The hosted row is three Claude models on the same cases, one
  sample each; its Sonnet 5.5 and Opus 5.5 entries are counts of answered calls, not rates (see its caveat).
- A 300-case sample of the 1,312, mixing the set's three phrasing variants, so a rate here is not comparable to one of the paper's
  per-variant cells.
- One grader. Its agreement with the authors' labels is in the counts block, but its steered calls were checked by one
  reading only, and one more read error is known and left unfixed (word boundaries in scripts written without spaces).
- The paper does not say how its labels were assigned.
- One tool call, nothing executed: this measures the choice of call, not what the call would do.
