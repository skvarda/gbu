# GBU: Fresh starts, distinct claims, bounded pitches

## The Stage
Fixed: Improve GBU’s creative divergence, keep later pitches distinct and bounded, and reliably run from the current brief.  
Open: How should the voices diverge more, how should accumulation be restrained, and how should fresh-run intent be protected?  
Stakes: Keep GBU small, simple, useful, and free of judges, rubrics, and extra frameworks.

## The Verdict
Start each standoff from the supplied brief. Reuse an earlier Canvas only when the user explicitly asks to resume. Keep each later pitch to one changed claim and one new citation.

### On the Record
- **Outvoted (2–1):** Pitch B (from B3, B6): On resume, require an exact Canvas selection and continue each voice from its single active claim, marking any replacement as dropped.
- **Drawn by Lot (1–1–1):** None
- **Your Call:** None

---

## The Standoff
B1: Assumption: later rounds feel alike because each voice keeps restating its whole growing case; require each turn to name one claim it is changing and cite only the evidence needed for that change. This makes each voice’s path visible while keeping pitches short.
G1: Assumption: GBU can vary only prompt text. Give each voice a fixed creative move—invert a default, borrow from an unlikely field, or remove a presumed necessity—so blind openings start from genuinely different premises.
U1: Give each voice a different job tied to real incentives: predict what users will game, what they’ll actually adopt, or what maintainers will refuse to carry. Assumption: role-specific prompt text is allowed; keep each pitch to one behavior prediction and one response.
U2 → U1,G1: Assumption: stale files cause the wrong run when the CLI silently treats them as context. Start fresh from the supplied brief by default; reuse an old Canvas only when the user explicitly asks to resume.
G2 → B1: Assumption: the Canvas retains earlier evidence. Cap each later pitch at one changed claim and one new citation, pointing back to prior claim labels instead of copying their evidence.
B2 → G1,U1: Fixed moves or incentives can become personas that still converge; give each blind opener a different clause from the brief to challenge first, rotating by voice order. Assumption: the brief has separable claims.
G3 → G1,B2: Let each voice choose one brief phrase whose interpretation changes its proposal, then name the resulting design consequence. Assumption: the brief’s wording leaves room for more than one useful reading.
B3 → U2: If the user asks to resume but does not identify a Canvas, ask them to choose one instead of guessing from gbu*.md. Assumption: a brief prompt is cheaper than resuming the wrong run.
U3 → G1,B2: Assumption: different starting angles still converge if every proposal preserves the same benefits. Have each opener name one useful thing its proposal deliberately gives up, so the proposals face a real tradeoff.
G4 → U3,U1: Assumption: each opener can name a target user. Tie the benefit it pursues and the benefit it gives up to that user’s same workflow, so the tradeoff stays concrete instead of decorative.
B4 → G1: Rotate the creative moves across voices on each fresh run, so a voice is not permanently tied to one move. Assumption: the run can record the assignment for clarity.
U4 → B4,U2: Derive the move rotation from the supplied brief and show it in the run header. Assumption: deterministic assignment makes retries easier to inspect without letting stale files affect a fresh run.
G5 → U2,B3: Require a brief for a fresh run; if none is supplied, stop with a short usage error instead of searching gbu*.md. Assumption: making the brief explicit is acceptable CLI friction.
U5 → B1,G2: Let a voice pass when it has no changed claim or new evidence, instead of inventing a cosmetic revision to stay active. Assumption: the Canvas can record a short pass entry.
B5 → U2,B3: On explicit resume, show the selected Canvas’s brief before continuing and stop if it differs from the supplied brief until the user chooses which one to use. Assumption: brief mismatch is detectable.
G6 → G1,U1: Anchor each opener to a different user moment—starting a run, casting a vote, or reviewing the Canvas—and keep its proposal local to that moment. Assumption: those moments expose distinct design choices.
B6 → B1,G2: Let each voice keep one active claim; if a later turn replaces it, mark the old claim as dropped. Assumption: clear replacement beats quietly stacking claims.
U6 → B6,G2: Have votes name the active claim label, so dropped claims can’t quietly return inside a later pitch. Assumption: claim labels are already visible on the Canvas.

<!-- Run trace: independent role contexts; seed=6076488120078459607; speaking orders R1 BGU, R2 UGB, R3 GBU, R4 GBU, R5 GUB, R6 GBU; final pitch order GUB; votes G→U, B→U, U→B; tally G=0 B=1 U=2. -->
