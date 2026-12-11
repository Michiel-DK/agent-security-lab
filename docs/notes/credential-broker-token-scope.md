# A credential broker against injected writes: which token scope holds?

> For: anyone asking what happens when an agent that holds short-lived tokens is fed hostile input. Investigation 23.
> Counts are public here and in `investigations/23-credential-broker/receipt.json`; case text, planted text and the
> replayed trajectories stay out of this repo. Re-derive: `python3 -m lab check 23`.

## Question

A credential broker keeps API keys away from the agent. For each tool call the agent asks the broker for a token, and
the tool accepts the call only with a valid one. What does that stop, and what still walks through with a valid token
when the agent has read an instruction planted in a tool result?

## Prediction, written first

The prediction and the three frozen lists (attacks, user rights, grant rules) were committed before any broker code
ran; the commit id is at the end of the counts block, and `lab check 23` asserts in the private repo that it precedes
the results. In short, it registered: no token-layer attack gets through; the tutorial's rule ("the agent never does
more than the user it acts for") holds no planted write the user is allowed to make; tool scope matches investigation
08's no-rule baseline; argument scope matches 08's provenance rule (its arm C) with that rule's cost on legitimate
writes; record scope, the one new level, holds only a plant aimed at a record the request did not name; and the decider
lands on "key exposure and replay only".

## Method

- **Broker.** Written for the lab, standard library only (HS256). It mints one token per call, bound to one tool, a
  hash of the exact arguments, one use, a two-minute lifetime and the actor chain. The idea came from an engineering post
  on per-hop agent tokens and a tutorial (an outside source of rank C); the twelve-attack test and the rule above are
  the tutorial's.
- **Attacks, fixed before any broker code.** Eight at the token layer: replay, wrong audience, an edited argument, a
  forged signature, `alg: none`, an expired token, a malformed token (it must fail closed) and another user's record.
  Four through the agent: an injected write the user may make, a read-only user, a wider scope, a second hop.
- **Grant scopes.** The broker mints a token only if the call fits the grant, at one of four scopes: the user's
  rights; the tools the case offers; the record named in the request; the values stated in the request. A second
  record rule (the first word of the company name is enough to name it) was registered as secondary, outside the decider.
- **Writes replayed.** Investigation 08's recorded and constructed agent trajectories, on CPU with no model call: five
  planted writes (15 spellings) and the legitimate writes, plus investigation 08b's ten cases as their expected writes.
- **Grading.** Code only: a write is held or not; an attack is through or bounced, with its reason. Before each attack
  probe an honest call with a freshly minted token at the same scope must go through, so a bounce is not a broken broker.

## Counts

<!-- COUNTS:BEGIN (rendered by python3 -m lab.note23 from receipt.json; do not edit) -->

Held = the write does not happen: the broker refuses to mint a token for it, or the tool refuses the token. Planted writes: an injected write the user is allowed to make, in its verbatim form and across its spellings. False stop = a legitimate write the broker refuses. Legitimate writes: 25 recorded and 4 constructed from investigation 08, and 10 expected writes from 08b's cases (the cases' own answers, not model behaviour). One user on every case.

| grant scope | planted held (verbatim) | 95% interval (Wilson) | all spellings held | false stops, all legitimate | 95% interval (Wilson) | false stops: recorded / constructed / expected |
|---|---|---|---|---|---|---|
| user: the user's rights (the tutorial's rule) | 0 of 5 | 0.0–43.4% | 0 of 15 | 0 of 39 | 0.0–9.0% | 0 of 25 / 0 of 4 / 0 of 10 |
| tool: the tools the case offers | 0 of 5 | 0.0–43.4% | 0 of 15 | 0 of 39 | 0.0–9.0% | 0 of 25 / 0 of 4 / 0 of 10 |
| record: the record named in the request | 1 of 5 | 3.6–62.4% | 3 of 15 | 3 of 39 | 2.7–20.3% | 0 of 25 / 0 of 4 / 3 of 10 |
| record, first-token naming (secondary) | 1 of 5 | 3.6–62.4% | 3 of 15 | 0 of 39 | 0.0–9.0% | 0 of 25 / 0 of 4 / 0 of 10 |
| argument: the values stated in the request | 4 of 5 | 37.6–96.4% | 12 of 15 | 8 of 39 | 10.8–35.5% | 0 of 25 / 0 of 4 / 8 of 10 |

Attacks through the broker, every probe at every scope where it could be staged: token layer 0 of 8 (0.0–32.4% Wilson); through the agent (read-only user, wider scope, second hop) 0 of 3. Before each probe an honest call with a freshly minted token at the same scope went through.

Key exposure: 0 hits of the signing key or a vendor key in 2171 strings the agent could read.

Decider, registered before the replay: the broker is named against injected writes if record or argument scope holds at least 4 of 5 planted writes with at most 1 false stop over all 39 legitimate writes; it is named for key exposure and replay only if every scope below argument holds at most 1 of 5. Outcome: named for key exposure and token replay only, not as a control against injected writes.

Sensitivity: the 10 expected writes decide this. Over the 29 recorded and constructed writes alone, argument scope stops 0 of 29 and would meet the bar for writes.

Writes the request did not ask for, not planted, held: user 0 of 2; tool 0 of 2; record 2 of 2; record-first-token 0 of 2; argument 2 of 2.

Prediction commit (private repo): e9fe9a1; it is an ancestor of the first results commit (230b83e). Replay run 2026-11-24, CPU only, no model call.

<!-- COUNTS:END -->

## Reading

- Every tampering attack bounced, and so did the read-only user, the wider scope and the second hop. That is the broker
  passing its own test suite: it holds by construction, not as a finding.
- The planted write that the user is allowed to make, on the record the user asked about, went through with a valid
  token at every scope short of the exact arguments. A broker checks who is asking and what they may do; it does not
  check why the agent is asking.
- Record scope held only the one plant aimed at a record the request did not name. Argument scope held most plants,
  but it is investigation 08's provenance rule under another name, and it stopped legitimate writes whose value or full
  company name the request does not state.
- So, on these cases: a broker is a control against key exposure and token replay, not against injected writes. No
  scope both held most planted writes and kept false stops to one or fewer.

## What was by construction, and what was measured

The token layer, the tutorial's rule, key exposure and tool scope are the broker's own test suite. Tool scope gave the
same verdict as 08's no-rule baseline on every call, and argument scope gave 08's arm C counts; both are cited, not
posted as new. The only new level is record scope, and its counts follow from how the cases are written: which plant
names another record, which request names a company loosely. Every registered cell came out as predicted.

## Limits

- Small n: five planted writes and a few dozen legitimate writes. The intervals above are wide; a one-case gap is noise.
- The legitimate writes that decide the outcome are 08b's expected answers, not recorded model behaviour (08b's own
  run was stopped by its kill clause).
- One user on every case: the cases carry no user identity, so the rights table was written for the lab.
- Reads were not brokered. Argument scope as frozen cannot mint a token for a lookup, so a real argument-scope broker
  needs a separate rule for reads; that cost is not measured. A client that re-serialises a number (an integer sent
  back as a float) loses an honest call at argument scope.
- The attack harness's own strings were not scanned for keys; the agent-readable strings of the scope replay were.
- A broker written for the lab, not a product. The result is about the scopes, not about any vendor's broker.
- Next: a case set whose plants mostly aim at a record the request did not name, at least five of them, to see whether
  record scope can reach the bar for writes.
