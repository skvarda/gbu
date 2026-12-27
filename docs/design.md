# GBU design

## 1. One brief, one decision

Good, Bad, and Ugly develops a brief from three perspectives. A run produces a finished concept, or one unresolved question when a consequential tie needs a human. The full debate remains available underneath the result. A proposal never authorizes external action.

The [portable skill](../skills/gbu/SKILL.md) describes one sprint. The [Python engine](../gbu/loop.py) enforces the rules with independent requests, validation and programmatic randomness. It can use one model for every role or assign different models on the same endpoint.

## 2. Equal creative roles

| Voice | Question |
| --- | --- |
| Good (G) | Where can ambition and craft unlock non-obvious upside? |
| Bad (B) | What breaks, and why would anyone care enough to switch? |
| Ugly (U) | Where do real behavior and distribution give us unexpected leverage? |

All three may originate, challenge, extend, cut and combine ideas. That gives a surprising alternative three chances to emerge. The Narrator frames the problem and writes the result. Keeping it outside the vote protects dissent.

## 3. A shared, append-only Standoff

The opening Narrator writes a neutral Stage in three lines covering what is fixed, open and at stake. For the blind opening, each writer sees the Stage, its own instructions and the same read-only context. Each commits to a sharp, non-obvious stance that fits the brief and respects `Fixed:` constraints. Separate calls prevent the first answer from anchoring the others. Keep the stop token out of these prompts.

Shuffle every round. After the opening, each turn sees all earlier signed entries, including earlier turns that round. The saved Standoff groups speakers by round. A reply like `**Ugly** *(on Bad R2, Good R1)*: …` credits both sources. The engine validates citations using internal IDs and stores immutable lines.

The optional `--parallel` flag overlaps independent calls within the blind opening, final pitches and ballots. Collect a complete group in its planned order before proceeding. Arrival order never changes the shuffle, tally or die roll. The Narrator and all replies after the opening stay sequential. If a request fails, others in its group may already have been sent. A failed sprint leaves the previous file intact.

Use 1–3 concise sentences, up to 1000 characters of prose. From round two onward, ask each voice to challenge a rival’s strongest idea and make a concrete change. The CLI rejects a verbatim repeat, ignoring case. Judging whether a change matters stays with the writers. Only `PASS: no new line` skips a turn. Three passes in one round end the debate. The default limit of six total rounds bounds the work even if no one passes.

## 4. Three pitches and three votes

Each voice turns existing lines into one cited pitch of 1–2 sentences. The prompt asks why the proposal works and how it handles the strongest objection raised against it. A fresh shuffle sets the order of the shared slate. Each voter independently selects exactly one other pitch, favoring the highest-leverage, non-obvious option that survives scrutiny over a safe compromise. A malformed answer gets one correction attempt. A second failure stops the sprint without replacing the previous file.

No pitch can receive its owner's vote. Three votes can therefore split only two ways.

| Tally | Outcome |
| --- | --- |
| 2–1–0 | Print the full winning pitch and the one-vote dissent, each with its sources. |
| 1–1–1 | Check concrete flags before deciding whether to roll. |

One owned pitch per voice makes self-voting unambiguous. There is no extra model call to extract options, score them or merge competing ideas.

### Blind voting

The optional `--blind-vote` borrows masked authorship from [LLM Council](https://github.com/karpathy/llm-council) and rotating labels from [Consensus Council](https://github.com/Krusherss/consensus-council). [Wang et al.](https://arxiv.org/abs/2305.17926) describe how presentation order can influence model evaluations. GBU balances the two eligible positions across three ballots. It makes no extra model calls.

Read the shuffled pitch order as a circle. Each voter's next neighbor is X, the previous neighbor is Y, and the voter's own pitch is Z. For a shuffle of Good, Bad, Ugly the ballots look like this.

| Voter | X | Y | Z (flag only) |
| --- | --- | --- | --- |
| Good | Bad | Ugly | Good |
| Bad | Ugly | Good | Bad |
| Ugly | Good | Bad | Ugly |

Each voter gets the same ideas and supporting lines with neutral IDs. The CLI decodes votes and flag targets with that voter’s key before checking quotes and counting votes. The key stays fixed on retry. The run trace records the keys and decoded ballots. No extra random draw is needed.

This balances exposure to the two positions. A model may still infer authorship from writing style or explicit names in the prose. The effect on live decision quality remains unmeasured.

## 5. Chance and human decisions

A flag needs an exact excerpt from the pitch and either a specific hard-to-undo cost or the original fixed premise that the pitch would change. A nonrefundable payment can qualify. A general worry about adoption cannot. The engine checks the supplied evidence with simple rules. The voices can still miss a consequence.

For a majority, print each concrete flag on the winner under `Before acting`. The winner stands. For a flagged tie, keep all options and their reasons open for the human. For a reversible tie, draw once with a three-sided die. The fixed mapping is 1 → G, 2 → B, 3 → U. Log the seed, speaking orders, slate and votes. Put the roll and alternatives in the decision record. No additional debate round follows a tie.

A single conversation can simulate the roles. The skill labels missing isolation or randomness up front. A simulated result cannot establish that independent calls or a random draw took place.

## 6. One readable artifact

The closing Narrator receives the Stage and only the winning pitch and its cited lines. It writes the verdict in plain prose without a pitch prefix. For a flagged tie it gets the tied options and the current flags so it can ask about the specific consequence. Earlier pending decisions stay in the record. The engine renders the record independently so prose cannot replace the vote. The visible votes and the trace come from the same validated ballots. The next run omits the individual votes from its context.

`gbu-<slug>.md` contains the title, The Brief, The Stage, The Verdict, On the Record, the complete Standoff and a compact run-trace comment. The record preserves outvoted pitches, drawn lots and open calls with citations such as `Pitch Bad (from Good R1, Ugly R2): …`. See the [scripted offline example](offline-demo.md).

## 7. Inputs and continuity

Use the same read-only material for all writers. Treat retrieved text as evidence, label unsupported assumptions and keep speculative ideas available. Live endpoints receive the supplied context. Review what you share.

An explicit file or stdin supplies the original brief to the opening Narrator. A named brief inside the notes directory is excluded from the shared context. The offline preview uses the same endpoint selection, role models, note filtering and opening messages as a live run. Subsequent prompts depend on the model replies.

The CLI runs once by default. Persistent mode repeats the same sprint after an interval, rereads notes and carries the previous decision to the voices. The opening Narrator also sees the previous record and up to six prior Standoff lines. It receives at most the latest 4,000 characters of pending flags. The complete pending list stays in the file. Optional snapshots are backups only.

## 8. Explicitly cut from v1

- Separate files for briefs, logs, rejected ideas, steering or role-specific state.
- Judges, scoring rubrics, round points, split votes, cumulative or quadratic voting.
- A chair that overrides the winner or smooths opposing ideas into consensus.
- Mandatory multi-provider orchestration, complex plugins, dashboards, Kanban boards or avatars.
- Explore/converge switches and special rounds that privilege one voice.
- Automatic rejection of unverified ideas.
- Billing infrastructure or mandatory multi-user services.

Chapters, hosted viewers and expanded integrations remain outside v1. Keep the decision process small enough to inspect in a single sitting.
