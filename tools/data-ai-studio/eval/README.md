# Data AI Studio evaluation grid

Every kind of file × every kind of question × the cloud AI off, busy or slow × desktop and phone, each case with a pass/fail
rule (a real answer, never only passages, never "run this code yourself", no broken values, the right number when there is
one, a chart when one is asked for, nothing past the screen edge on a phone).

    python3 make_files.py                       # the test files: tidy, messy and realistic (a wrapped WES report, an invoice, a scan…)
    python3 grid.py off desktop                 # cloud AI off; also: busy, slow; phone
    EVAL_BASE=https://sahiljangra12.github.io/data-ai-studio/ python3 grid.py busy phone   # against the live site

Results go to `results/`. It fails when fewer than `EVAL_MIN` (default 0.9) of the cases pass. It runs every day against the
live site (`.github/workflows/studio-eval.yml`).
