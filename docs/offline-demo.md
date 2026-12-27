> **Scripted offline demo** · `gbu --dry-run` uses scripted replies and seed 6. No model was called.
> Python rejects Good’s self-vote, counts the corrected ballots and rolls the die.
>
> **Live local example** · See [the live example](live-example.md) for the model, settings and full output.

# GBU: How do we fund a popular open-source CLI without ruining it?

## The Brief

```
How do we fund a popular open-source CLI without ruining it?
```

## The Stage
Fixed: Thousands of teams use our open-source CLI. Every command stays free.\
Open: What would teams pay for?\
Stakes: Both maintainers work weekends. One is ready to quit.

## The Verdict
Keep every command free. Sell a green build. Pilot it with one team. For a flat fee, upgrade one repo and deliver a pull request that passes their CI.

### On the Record
- **Votes:** Good backed Bad · Bad backed Ugly · Ugly backed Good
- **Outvoted (2–1):** None
- **Drawn by Lot (1–1–1):** seed=6, d3=3 (1=G, 2=B, 3=U).
  - Won: Pitch Ugly (from Ugly R1, Ugly R2, Bad R2): Pilot a fixed-price upgrade PR for one repo. Give the team a green build so they can stop pinning the old version.
  - Overruled: Pitch Good (from Good R1, Good R2): Sell nightly checks across all 500 repos. Catch breakage before release without selling another weekend.
  - Overruled: Pitch Bad (from Bad R1, Bad R2): Offer a one-hour upgrade clinic for a flat fee. One maintainer and one repo are enough to start.
- **Your Call:** None

---

## The Standoff

### Round 1 (blind)

**Bad**: Scrap the Pro tier. Sell an hour with a maintainer.

**Good**: Show a team which of its 500 repos will break before we ship a release.

**Ugly**: If an upgrade breaks my build, I pin the old version and go to lunch.

### Round 2

**Good** *(on Bad R1)*: Selling hours costs us more weekends. Sell nightly upgrade checks.

**Ugly** *(on Good R1, Ugly R1)*: A red check gives me homework. Send me a PR that turns it green.

**Bad** *(on Good R1)*: Five hundred repos? Start with one team, one repo, one flat fee.

<!-- Run trace
Seed: 6
Rounds: BGU, GUB, BUG
Final pitches: UBG
Votes: G→B, B→U, U→G | G=1 B=1 U=1
Winner: U (d3=3, 1=G, 2=B, 3=U)
-->
