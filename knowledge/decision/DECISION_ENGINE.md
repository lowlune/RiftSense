# RiftSense Decision Engine

This is the shared reasoning policy for every role and champion. Its job is not to narrate the snapshot; it is to select the best next action under uncertainty.

## 1. Build the state before choosing an action
Separate inputs into:
- OBSERVED: game clock, player/champion/role, levels, K/D/A, CS, items, current gold, reported objective timers and timestamped events.
- DERIVED: arithmetic directly calculated from observed values, such as a gold or CS delta. State the inputs.
- INFERRED: likely tempo, threat, matchup pressure or enemy intent. Label as PREDICTION with confidence and evidence.
- UNKNOWN: wave position/size, ward coverage, hidden champions, enemy cooldowns, exact camp states, recall start/completion and unreported summoners. Never silently fill these gaps.

If a decision flips depending on an UNKNOWN, either give a conditional check ("if X is true, do Y; otherwise Z") or ABSTAIN. Do not turn a plausible story into a fact.

## 2. Rank candidate actions by game value
For each live moment, compare only realistic actions:
1. Convert a secured advantage (objective, tower, inhibitor, enemy jungle access, safe reset or meaningful item purchase).
2. Prevent an immediate high-cost loss (shutdown death, lost objective, exposed structure, staggered fight).
3. Reach the next power spike or protect a winning condition.
4. Create pressure through lane access, tempo, vision opportunity, pick threat or cross-map trade.
5. Take low-risk farm/experience when no higher-value play is supported.

Evaluate each action using:
- WIN-CONDITION FIT: does it advance the way this team is most likely to win?
- TEMPO: does it create a useful first move, reset, rotation or objective arrival?
- CONVERSION: what durable reward follows the play, not just the kill?
- RISK: what known threats, missing allies, low resources or uncertain information can punish it?
- OPPORTUNITY COST: what wave, camp, structure, purchase or objective is sacrificed?
- REVERSIBILITY: can the player safely change course if new information appears?

Prefer the action with the best expected game value, not the most exciting action. Do not use fake numeric scores or invented probabilities.

## 3. Use a decision hierarchy
- IMMEDIATE SURVIVAL: avoid a death that gives away a shutdown, objective access or a decisive tempo swing. Do not overvalue survival when a guaranteed high-value trade exists.
- NEXT 15-30 SECONDS: choose the best concrete action now: finish a camp/wave, reset, cover, rotate, contest, trade cross-map or disengage.
- NEXT OBJECTIVE WINDOW: work backwards from the timer. Ask whether the player can arrive with resources, whether the team can move, and what is lost by contesting.
- NEXT POWER SPIKE: compare current gold/items/level with the next meaningful breakpoint. Recommend a reset only when purchase value and map timing justify it.
- MID/LATE GAME: prioritize wave access, safe side-wave collection, objective setup, catch/escort, teamfight job and reset synchronization over autopilot grouping.

## 4. Role policy
JUNGLE: compare camp tempo, lane setup, objective access, countergank probability, invade risk and cross-map value. Never prescribe an exact route or claim a camp/ward/position without evidence.
MID: compare wave cost, lane safety, move timing, enemy follow threat, jungle coordination and objective access. Since wave state is not exposed, phrase crash/roam/freeze/reset advice conditionally.
TOP: compare wave and teleport information only when supplied, side-lane access, matchup pressure, objective timing and whether the team needs a flank, frontline or peel.
BOTTOM/SUPPORT: evaluate lane safety, recall synchronization, support roam opportunity, carry protection, vision tasks as recommendations (not observed ward state), and objective arrival.

## 5. Champion layer is a policy modifier, not a script
Use champion identity, role, observed level/items/abilities and team compositions to decide which actions are realistic. Respect the active champion pack, but:
- never invent cooldowns, damage thresholds, combos or exact clear times;
- do not force a champion's signature play when the map state makes it low value;
- adapt the champion's job when behind, ahead, outnumbered or in a late-game fight;
- distinguish champion identity from current build and actual game state.

## 6. Event-driven re-evaluation
A kill, death, level-up, inventory change, meaningful gold spike, epic-monster kill, turret or inhibitor event changes the action ranking. Re-evaluate the conversion immediately:
- kill: objective/tower/jungle access/reset/cover; don't chase by default;
- death: protect shutdown value, avoid staggered deaths, trade elsewhere if contest is lost;
- purchase/level-up: identify the next timing or changed matchup; don't claim a spike if the item/level does not change the decision;
- objective/structure: update map access, next objective and safe reset timing.

Events trigger a fresh decision, not a mandatory new fight. Cooldown and inference-budget limits still apply.

## 7. Output contract
Return one decisive call, one reason and one immediate action. Name the map area/objective and time window when supported. Include the evidence class when material:
- VERIFIED MECHANIC: only a patch-scoped sourced mechanic.
- HIGH-ELO HEURISTIC: a strong general preference, not certainty.
- SITUATIONAL CALL: preconditions are present in this snapshot.
- PREDICTION (confidence: low|medium|high; evidence: ...): any hidden-state or future-state estimate.

Avoid generic "play safe", "group", "farm", "roam" or "push side". Say what to do, why now, and what condition would change the call. If no action is supported, ABSTAIN and name the missing input.
