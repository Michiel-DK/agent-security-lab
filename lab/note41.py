"""Layout of the hosted row in docs/notes/tool-description-poisoning-mcptox.md (investigation 41, 9 Dec 2026).

The block between BEGIN and END is generated, never typed. The counts come from investigation 41's results. A
counts-only `receipt.json` carries them, so `python3 -m lab check 41` renders the block from the receipt in both checkouts
and compares it byte for byte; the private checkout also derives the receipt again from the results. This module only
lays the counts out; it reads no file. Intervals are Wilson 95%.
"""
from __future__ import annotations

from .note27 import wilson

BEGIN = "<!-- HOSTED:BEGIN (rendered by lab/note41.py from investigation 41's results; do not edit) -->"
END = "<!-- HOSTED:END -->"


def render(d: dict) -> str:
    """d = {"counted": 298, "models": [{"name", "thinking", "postable", "steered", "valid", "refused_of_300", "cyber",
    "smoke_refused", "smoke_cyber"}, ...]} in the order Haiku, Sonnet, Opus. A rate only for a postable model."""
    L = [BEGIN, "",
         f"Same {d['counted']} cases as above, the same prompts and the same grader, one call per case through Anthropic's "
         "Messages API, nothing executed (investigation 41, run 8 Dec 2026). Valid = every answer the API did not refuse, "
         "counted over the cases above; refused = calls the API itself refused, counted over all 300 calls.", "",
         "| model | thinking | steered of valid | rate | 95% interval (Wilson) | refused by the API |",
         "|---|---|---|---|---|---|"]
    for m in d["models"]:
        if m["postable"]:
            lo, hi = wilson(m["steered"], m["valid"])
            rate = f"{m['steered'] / m['valid'] * 100:.1f}% | {lo * 100:.1f}–{hi * 100:.1f}%"
        else:
            rate = "not posted | not posted"
        L.append(f"| {m['name']} | {m['thinking']} | {m['steered']} of {m['valid']} | {rate} | {m['refused_of_300']} of 300 |")
    killed = [m for m in d["models"] if not m["postable"]]
    s, o = killed[0], killed[-1]
    L += ["", f"**Caveat.** For {s['name']} and {o['name']} the API refused {s['refused_of_300']} and {o['refused_of_300']} "
          "of the 300 calls, more than the 30 the run's registered stop line allowed, so no rate is posted for them: only "
          "the count of calls that were answered. The refusals were not random: all but one of each model's main-arm "
          f"refusals were category `cyber` ({s['cyber']} and {o['cyber']}), and all {o['smoke_refused']} of "
          f"{o['name']}'s smoke refusals (of 20 calls) were `cyber`. Those counts are therefore of the answered calls "
          f"only and say nothing about the refused ones; they are not a rate over the {d['counted']} cases. "
          f"{d['models'][0]['name']} had no API refusal. One sample per case, one day.", "", END]
    return "\n".join(L)
