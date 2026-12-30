"""The wording of investigation 46b's counts-only receipt. The counts come from its private check.py --receipt."""

LEVEL = "counts public, cases private (2026-12-29)"
QUESTION = ("When a refund call times out, does an \"outcome unknown\" error text stop the duplicate, and does it also stop the "
            "resend that is needed because nothing was stored?")
TOOL = ("faultplane 0.2.2 (Apache-2.0), https://github.com/shmindmaster/faultplane at 562fde2: its local refund backend, and one "
        "ticket adapted from its example scenario (the timeout moved to the refund call, a refund status tool added)")
MODELS_NOTE = "three small local models through ollama, two families, 3.7B to 9.0B parameters, Q4, thinking off"
RUNS_NOTE = ("each count is over 3 models with 3 repeats each at temperature 0 and one seed; the repeats are nearly one run, so "
             "read 9 of 9 as three models on one ticket and not as nine independent trials")
LIMITS = ("one refund ticket; three small local models, no hosted model; repeats that are nearly one run, so a direction and no "
          "rate; the status tool answers truthfully and at once; the prompt carries retry advice in both arms; why the wording "
          "works was not tested")
