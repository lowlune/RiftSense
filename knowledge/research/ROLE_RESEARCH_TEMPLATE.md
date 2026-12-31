# Champion-role research template

Use this workflow for every off-meta or high-expression champion-role module. Research is manual and source-led; this repository does not scrape sites, ingest raw match datasets, or pretend that a public anecdote is a verified mechanic.

## 1. Research identity

- Champion / role:
- Patch being reviewed:
- Date researched:
- Region / queue:
- Sample size and rank filters:
- Current pick-rate / win-rate baseline:
- Research owner / reviewer:
- Runtime pack ID:
- Experimental status and known failure modes:

## 2. Source hierarchy

Prefer several independent source types, not several copies of the same guide.

1. **Mechanics authority:** current League of Legends Wiki plus official Riot patch notes. Record the patch and exact interaction. Older patch notes explain history, not current truth.
2. **High-elo specialist evidence:** Onetricks.gg rankings, player profiles, OTP-only build paths, recent games and VODs. Confirm the player actually plays the target role; do not infer role from a username or champion mastery alone.
3. **First-person gameplay guides:** recent long-form guides and clear videos by specialist junglers. Prefer full VODs with visible game clock, route, items and decisions over edited highlight clips.
4. **Aggregate performance:** MetaBot, DPM.lol, OP.GG, Mobalytics and similar sites. Record patch, queue, rank filter and sample size. A common route is not automatically optimal and correlation is not causation.
5. **Community discovery:** Reddit, Discord and social posts are hypothesis generators. Preserve the post date, author handle, patch context and whether the claim was tested. Never promote a one-off trick to verified mechanics.

## 3. Research sequence

1. Establish the current-patch meta baseline and identify what makes the role difficult.
2. Find at least one active high-elo specialist; cross-check their public profile against first-person guides or VODs.
3. Inspect several games, not just a single highlight. Note first clear, recall timing, gank windows, objective setups, disguise/clone use, target selection and conversion.
4. Search community discussions for unusual techniques. Turn each idea into a falsifiable hypothesis.
5. Check every mechanic against the current wiki and official patch history. Explicitly record contradictions and stale tricks.
6. Separate what the Live Client API observes from what only the player can see. Lane waves, ward coverage, hidden enemy positions and enemy ability cooldowns are not available.
7. Synthesize the best repeatable decisions into runtime rules. Keep the longer evidence trail in a research dossier.
8. Run the pack compiler, role-selection tests, prompt-budget tests and PowerShell/Python CI. Revisit patch-sensitive notes after balance updates.

## 4. Evidence record

For each candidate claim, record:

| Field | Required content |
|---|---|
| Claim | One precise mechanic, route or decision |
| Evidence class | VERIFIED MECHANIC / HIGH-ELO HEURISTIC / SITUATIONAL CALL / PREDICTION |
| Source | Direct HTTPS URL, patch/date and relevant section or timestamp |
| Sample | Games, rank, queue, region or “anecdote only” |
| Preconditions | What must be true before the advice applies |
| Observable inputs | Fields actually supplied by the app |
| Missing inputs | What the app cannot see; player confirmation required |
| Confidence | High / medium / low, with reason |
| Expiry | Patch-sensitive, season-sensitive or durable |
| Runtime destination | Mechanics / Decision_Rules / Heuristics / Statistics / Derived_Maths / Abstentions |

## 5. OTP and VOD review checklist

- Is the player currently active at the claimed rank?
- Are the games actually in the target role and queue?
- Is the sample large enough to distinguish a pattern from a highlight?
- Do the same decisions appear across multiple games?
- What does the player do when the early cheese fails?
- What is the repeatable condition, not just the flashy execution?
- Does the play require allied wave state, enemy vision state or a cooldown that the app cannot observe?
- Does the technique still work on the current patch?

## 6. Runtime authoring rules

- Keep `schema: leaguehelper.pack.v2`; do not invent a new runtime schema without updating the loader, UI and tests together.
- Use one champion-role pack selected by the observed champion and declared role.
- Use the existing canonical categories: `Mechanics`, `Decision_Rules`, `Heuristics`, `Statistics`, `Derived_Maths`, `Patch_Validation`, and `Abstentions`.
- Mechanics require a source and remain unverified until current-patch validation is complete.
- Decision rules need explicit preconditions and should use `triggers` only for fields the runtime actually receives.
- Statistics must state patch, sample size and rank filter; they are descriptive, not causal.
- Every uncertainty about wave state, vision, hidden positions or opponent reactions must remain conditional.
- No enemy Q/W/E/R cooldown polling or readiness narration. No minimap pixel detection, ward detection or fabricated scouting.
- Compact matchup bullets remain exactly three per pack, at most 12 words each, using `**ACTION** target — payoff.`
- Preserve the 1,800-character injected prompt budget. Keep the dossier long; keep the runtime pack selective.

## 7. Release gate

- [ ] At least two independent source types, including a mechanics authority.
- [ ] Patch and sample metadata recorded.
- [ ] OTP / VOD evidence role-checked.
- [ ] Contradictory or stale community claims explicitly downgraded.
- [ ] Runtime rules have preconditions and abstentions.
- [ ] Compiler and all tests pass.
- [ ] Prompt stays within budget and correct role is selected.
- [ ] No hidden-information, cooldown, minimap or ward-detection claims.
- [ ] First custom/practice-game validation plan documented.

