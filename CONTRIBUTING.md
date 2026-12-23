# Contributing to GBU

Start with the [portable skill](skills/gbu/SKILL.md) and [design](docs/design.md), especially Section 8. Keep the skill usable on its own and the CLI standard-library only. Both use an append-only Standoff, one vote per writer and one Markdown file for live state.

For changes to the decision rules, check the skill against [the prompts](gbu/prompts.py) and [the engine](gbu/loop.py). Distinguish simulated chat behavior from checks enforced in code.

## Local checks

From your checkout with Python 3.11 or newer, run the following.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
python -m pytest -q
python -m gbu --dry-run --out demo.md
```

For the Claude Code plugin manifests, run `claude plugin validate .`.

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The tests and demo use no live model or credentials.

## Issues and pull requests

Include the command, Python version, expected result and actual result. Add a regression test for behavioral changes. For compatibility reports, name the server and model, and distinguish a live run from an offline fixture. Replace private prompts with a minimal fictional example. Never attach credentials, personal notes or unreviewed output.
