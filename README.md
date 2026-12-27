# GBU · The Good, the Bad and the Ugly

**A three-way standoff for AI agents.** Good, Bad and Ugly start blind, argue on the record, and vote for a rival.

Give them a decision you're stuck on. Get one `gbu-<slug>.md` with your original brief, the call up top and every argument underneath.

[Use the skill](skills/gbu/SKILL.md) · [Run the CLI](#2-run-the-headless-python-cli) · [Read the full demo](docs/offline-demo.md)

### Try one round in chat

Copy this into any chat and swap the first line for a decision you're facing (or run it as-is):

```text
Decision: Should we ship the breaking change this week or hold it for the next major release? I'm leaning toward shipping now to unblock users.

Run one quick round of GBU (simulated in a single chat; no links or setup needed):
- Good: push ambition, craft and non-obvious upside.
- Bad: attack what breaks and what is too generic or forgettable to matter. Why would anyone care or switch?
- Ugly: hunt for unfair leverage, contrarian angles and hacks that use real behavior or distribution channels.

Give each voice 1–2 crisp sentences to commit to a sharp, non-obvious stance that fits the brief and respects its fixed constraints. No polite filler.
End with a Markdown note (100 words max) that leads with one recommendation, then states one thing to check today and which result would flip the call.
```

Want the full multi-round standoff with blind openings, rival-only votes, and a saved decision? [Run the full GBU skill](skills/gbu/SKILL.md).

**Scripted offline demo · No model was called.**

![GBU rejects a self-vote, breaks a three-way tie with a die roll and shows the verdict and signed Standoff](docs/demo.gif)

> **How do we fund a popular open-source CLI without ruining it?**
>
> **Round 1 (blind)**
>
> **Good**: Show a team which of its 500 repos will break before we ship a release.\
> **Ugly**: If an upgrade breaks my build, I pin the old version and go to lunch.
>
> **Round 2**
>
> **Ugly** *(on Good R1, Ugly R1)*: A red check gives me homework. Send me a PR that turns it green.\
> **Bad** *(on Good R1)*: Five hundred repos? Start with one team, one repo, one flat fee.
>
> **The Verdict** · Keep every command free. Sell a green build. Pilot it with one team. For a flat fee, upgrade one repo and deliver a pull request that passes their CI.

Good tries to vote for itself. Python rejects the ballot. The corrected vote splits 1–1–1, and a seeded die roll picks Ugly. [Read all six lines and the ruling](docs/offline-demo.md) · [See the live local example](docs/live-example.md).

**Live local run** · Ollama with `qwen4`; [read the full output](docs/live-example.md).

Its sharpest turn is using the janitorial supply invoice as an anonymous 2am census. Blind openings keep the first pitch from anchoring the others, and rival-only votes make every voice weigh an alternative before the Narrator writes `The Verdict`. This is the design rationale, not a measured advantage; a real single-shot comparison run is not included yet.

## Why give the first idea a head start?

Put three agents in one thread and the first decent answer can become the plan. By the third “great point,” everyone’s polishing it. What would the other two have said if they’d never seen it?

- **Open blind.** A neutral Narrator opens `The Stage`. Good pushes ambition and craft, Bad challenges what breaks or fails to matter, and Ugly looks for leverage in how people behave. Each commits to a distinct stance before seeing anyone else's answer.
- **Argue on one page.** After the blind opening, each voice tests a rival’s idea and proposes one change. Final pitches explain why the idea works and answer the strongest objection raised. GBU shuffles the speaking order each round and credits the turns each writer builds on, as in **Ugly** *(on Good R1, Ugly R1)*.
- **Give each writer one vote.** Each makes a final pitch and must back one of the other two. See who backed whom under `On the Record`. For a 2–1 result, compare the Narrator’s verdict with the exact winning pitch and the dissent, each credited to the lines it used. A concrete warning about the winner stays visible under `Before acting`. The Narrator has no vote or veto.
- **Admit a tie.** At 1–1–1, you decide if a voter flags a specific cost that's hard to undo or a change to the premise. Otherwise the CLI rolls a three-sided die and records the draw. You can see exactly where agreement ran out.

The three-way standoff comes from *The Good, the Bad and the Ugly*. The other influences are [LLM Council](https://github.com/karpathy/llm-council), multi-agent debate, [Ralph](https://github.com/snarktank/ralph)-style loops, Delphi's independent first answers and the shared blackboard.

## 1. Use it in your agent or chat

Open [skills/gbu/SKILL.md](skills/gbu/SKILL.md), choose **Raw**, and paste the instructions into a fresh conversation with your brief. Try the same question as the demo and see where your room lands.

> Run GBU for two rounds. How do we fund a popular open-source CLI without ruining it? Every command must stay free. Return the complete Markdown decision.

| Platform | How to start |
| --- | --- |
| Claude Code | Run `claude plugin marketplace add skvarda/gbu`, then `claude plugin install gbu@skvarda-gbu`. As a fallback, copy [skills/gbu/SKILL.md](skills/gbu/SKILL.md) to `~/.claude/skills/gbu/SKILL.md` and invoke `/gbu`. |
| Codex | Run `codex plugin marketplace add skvarda/gbu`, then `codex plugin add gbu@skvarda-gbu`. |
| Cursor | Attach `skills/gbu/SKILL.md` to the agent conversation and ask it to run GBU. |
| Grok | Attach the file or paste its contents before your brief. |
| Claude or any plain chat | Paste the instructions and brief together. Save the returned Markdown as `gbu-<slug>.md` using a short version of the title. |

Single chat takes no setup and labels the simulated blind opening and tiebreak. Fresh, isolated subagents can open blind and use code for real shuffles, die rolls and ballot checks. The CLI enforces all three even when one model plays every role.

## 2. Run the headless Python CLI

With Git, Python 3.11+ and pipx, try the whole loop offline. The replies are scripted, the seed is fixed, and the same Python code checks every vote in a live run.

```sh
pipx install git+https://github.com/skvarda/gbu.git
gbu --dry-run --out demo.md
cat demo.md
```

Feed the room existing `.md` and `.txt` notes with `--context-dir ./notes` so it knows your context.

<details>
<summary>Install with uv or clone the source</summary>

```sh
uv tool install --python 3.13 git+https://github.com/skvarda/gbu.git
gbu --dry-run --out demo.md
```

Or work from a checkout.

```sh
git clone https://github.com/skvarda/gbu.git
cd gbu
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
gbu --dry-run --out demo.md
```

On Windows PowerShell, use `py -3 -m venv .venv` and `.venv\Scripts\Activate.ps1`. From a checkout, `python3 -m gbu --dry-run` also works without installation.

</details>

### Give it your own brief

Start with a sentence, a UTF-8 file or a pipe. These commands work offline.

```sh
gbu --preview "How can we keep the CLI free?"
gbu --preview --brief-file brief.md --context-dir ./notes --max-rounds 2
printf '%s\n' 'How can we keep the CLI free?' 'No ads.' | gbu --preview -
```

`--preview` shows the destination host, model for each role, maximum calls before retries and the opening Narrator’s system and user messages. It reads the same inputs as a run, including any notes and resumed decision. It needs no API key, makes no requests and writes no decision. **The preview can print private notes to your terminal.** Remove `--preview` to run the debate with those settings.

Use either a positional brief or `--brief-file PATH`. A single `-` or `--brief-file -` reads standard input. An explicit brief takes precedence over the TOML topic. GBU reads the brief once, preserves its line breaks and skips that file when collecting notes for the writers. Keep the output path separate.

### Try a blind vote

The default ballot shows the same shuffled slate to all three voters. If everyone picks the first eligible rival, that alone produces a 2–1 winner. Try this offline experiment.

```sh
gbu --dry-run --blind-vote --out gbu-blind-demo.md
```

Here each scripted voter picks X after Good’s rejected self-vote. Every pitch appears once as X and once as Y, so the result is 1–1–1. Each voter can flag their own pitch Z but cannot vote for it. Inspect the mapping in the Markdown run trace.

Add `--blind-vote` to any live command, or ask the skill for a “blind vote.” Only the voting step masks author labels and replaces citations with neutral line numbers. The prose can still give an author away. The saved decision keeps real names and sources. See [how the rotation works](docs/design.md#blind-voting).

### Run independent calls in parallel

If your endpoint can handle three requests at once, add `--parallel`. The three openings run together, as do the three pitches and then the three votes. Each group finishes before the next stage starts. Debate replies still run one at a time so a writer can respond to the previous turn.

```sh
gbu --parallel --blind-vote --max-rounds 2 "How can we keep the CLI free?"
```

A two-round run still makes 14 calls before retries. A server that queues requests may see little speedup. The default stays sequential for local models and rate-limited providers.

### Choose a model

Run locally with Ollama, LM Studio, vLLM or llama.cpp, or use OpenAI, OpenRouter, Groq or Together. Choose one command below and use a model ID your server offers.

**Local models.** GBU defaults to `qwen2.5:7b` on Ollama for a quick smoke test. Small 7B models can repeat earlier lines and converge on identical pitches. For more distinct voices, try a larger local model (14B–35B+), a stronger hosted model or the [agent skill](skills/gbu/SKILL.md).

Thinking models take longer because they reason before each turn. GBU reads only `message.content`, so Ollama’s separate `message.reasoning` field needs no extra setup.

A two-round sprint makes 14 model calls before retries. Hosted providers may charge for each call. By default, GBU saves to `gbu-<slug>.md` using the run title and adds `-2`, `-3`, and so on when the name is taken. Use `--out <path>` to write to a specific file, replacing it if it exists.

**Check where your notes go.** `OPENAI_BASE_URL` overrides every preset, even local ones. Clear it to use the presets. Keep private material on a local server you control. A hosted endpoint receives your brief and supplied context.

```sh
brief="How do we pay our maintainers while keeping every command free?"

# Local server
gbu --provider ollama --model qwen2.5:7b --max-rounds 2 "$brief"
gbu --provider lmstudio --model qwen2.5-7b-instruct --max-rounds 2 "$brief"

# OpenAI with OPENAI_API_KEY
gbu --provider openai --model gpt-5-mini --no-temperature --max-rounds 2 "$brief"

# OpenRouter with OPENROUTER_API_KEY
gbu --provider openrouter --model openai/gpt-5-mini --no-temperature --max-rounds 2 "$brief"
gbu --provider openrouter --model anthropic/claude-sonnet-4.5 --max-rounds 2 "$brief"
```

<details>
<summary>All eight presets, custom endpoints and role settings</summary>

| Provider | `--provider` | Connection |
| --- | --- | --- |
| Ollama | `ollama` | Local port 11434 |
| LM Studio | `lmstudio` | Local port 1234 |
| vLLM | `vllm` | Local port 8000 |
| llama.cpp | `llamacpp` | Local port 8080 |
| OpenAI | `openai` | `OPENAI_API_KEY` |
| OpenRouter, including Claude | `openrouter` | `OPENROUTER_API_KEY` |
| Groq | `groq` | `GROQ_API_KEY` |
| Together | `together` | `TOGETHER_API_KEY` |

For another OpenAI-compatible server, set `OPENAI_BASE_URL` to its API root and `OPENAI_API_KEY` if required. GBU appends `/chat/completions`. Use `--no-temperature` for models that reject sampling settings. The CLI strips complete `<think>…</think>` blocks before parsing.

Copy [gbu.example.toml](gbu.example.toml) to `gbu.toml` and pass `--config gbu.toml`. One model can play all four roles with different prompts and temperatures. Set `[models]` overrides for `narrator`, `good`, `bad` or `ugly` to mix models on one server.

- Endpoint precedence is `OPENAI_BASE_URL`, TOML `base_url`, `--provider`, TOML `provider`, then Ollama.
- Model precedence is the role override, `--model`, `OPENAI_MODEL`, then TOML `model`.

</details>

<details>
<summary>Run overnight with updated notes</summary>

```sh
gbu --config gbu.toml --mode persistent --interval 1800 --context-dir ./notes --snapshot-dir ./snapshots
```

Persistent mode starts immediately and waits 1,800 seconds between attempts. It keeps updating the file chosen on its first successful pass. To resume a file from an earlier invocation, name it with `--out <path>`. The saved brief carries forward if you supply no new topic. Each pass rereads your notes and the last decision. The opening Narrator also gets up to 4,000 characters of pending flags and six prior lines from `The Standoff`. Snapshots are optional backups. Stop with Ctrl-C before recording a human decision in your notes and clearing its flag.

Inspect a resume with `gbu --preview --mode persistent --out decision.md`. The preview exits after showing the first request and leaves the file and snapshots untouched.

The CLI reads UTF-8 `.md` and `.txt` files recursively, skipping hidden paths, symlinks, its output and configured backups. It has no telemetry or built-in web search. The trace and output may contain sensitive material.

</details>

## What we left out

No scoring rubric. No LLM judge grading its own homework. No Chairman who can overrule the vote. No dashboard to maintain. The room stops after three passes in one round or at the round limit (six by default).

The CLI has **zero runtime dependencies** beyond Python. One Markdown file holds the original brief, stage, verdict, decision record, signed Standoff lines and run trace. That's the entire live state.

[Design and non-goals](docs/design.md) · [Voice prompts](gbu/prompts.py) · [Contributing](CONTRIBUTING.md) · [CI](.github/workflows/ci.yml) · [MIT license](LICENSE)
