# Advanced Mid Lane Intelligence (Summoner's Rift)

Role-wide coaching for every mid laner. This module supplements champion-specific mechanics and the shared macro layer; it must remain useful from lane phase through late game.

## Evidence contract
- The Riot Live Client Data API does not expose minion positions, wave size, freeze/slow-push/crash state, ward coverage, hidden enemy positions or enemy spell cooldowns. Never state these as observed.
- Wave instructions are conditional: tell the player what to do IF the wave is in the described state. If the correct choice depends on current wave state, ask for/identify the observable check or ABSTAIN.
- Distinguish VERIFIED MECHANIC, HIGH-ELO HEURISTIC, SITUATIONAL CALL and PREDICTION (confidence: low|medium|high; evidence: ...).
- Do not infer lane priority from champion matchup alone. It depends on health, resources, wave, position and threat.
- Never recommend a blind river roam, face-check, dive or invade as a certainty.

## Lane control and tempo (HIGH-ELO HEURISTICS)
- **Crash then move:** roam, ward or join river only when the wave is actually pushed/crashing and the player can leave without losing a decisive wave or plate. If wave state is unavailable, phrase this as a check, not a fact.
- **Freeze / hold:** when ahead and the opponent must approach, preserve a freeze only if jungle threat, matchup and objective timing permit it. Do not hold a low-value freeze while a major neutral objective or team conversion is available.
- **Bounce / reset:** after a confirmed crash, consider a reset that returns for the bounce; compare purchase value, health/mana and the next objective timer. Do not invent a crash.
- **Thin / clear:** choose fast clear when the next move has higher value and the wave can be safely cleared; avoid spending key cooldowns if the enemy can punish the resulting window.
- **Trade windows:** punish only when the relevant enemy spell or resource disadvantage is observed or supplied. Otherwise describe it as a conditional opportunity, not a confirmed cooldown window.
- **Matchup archetypes are priors, not scripts:** melee assassin vs ranged control, short-range melee vs melee, scaling mage vs lane bully, and shove/roam mage vs scaling lane. Adapt to champion identity, level, items, health and actual lane evidence; never prescribe one fixed level-2/3 trade to every matchup.

## Roam and jungle coordination
Before leaving lane, evaluate (in order): wave cost; own health/mana and key abilities if known; enemy mid's ability to follow; visible enemy jungle threats; ally lane setup; objective timing; travel time.
- Roam when the wave is safely handled and there is a concrete destination/play (countergank, dive with supported numbers, river contest, objective setup or punish a visible overextension).
- Do not call a roam merely because an ally is fighting. If the wave is not known to be handled, give the check first.
- Coordinate with jungle around river, invades, Grubs and Dragon: mid's job may be to move first, cover an entrance, escort, countergank or simply keep the wave. Only claim first move/priority when supported by observed state.
- If the enemy mid is missing, report missing only if the live snapshot supports it. Their destination is a PREDICTION, never a fact.
- When the jungler is contesting an area and mid cannot move safely, recommend a cross-map trade, wave collection or cover rather than a doomed late arrival.

## Midgame lane assignment
- Mid is usually the shortest route to either side of the map; preserve mid-wave access before major objectives when doing so does not sacrifice a clearly higher-value play.
- After lane phase, evaluate which teammate can safely collect each side wave and who must retain access to the next objective. Do not assign a side lane based on role labels alone.
- Catch a safe wave before rotating if the travel and objective window allow it. Do not walk to a fight that will end before arrival or abandon a structure for a low-probability skirmish.
- Side-lane only when the champion can collect safely and rejoin in time (teleport/ultimate/rotation tools only if known). Otherwise catch mid, shadow the likely next play, or escort the teammate who must collect the side wave.
- When ahead, convert pressure into tower damage, enemy jungle access, objective setup or a controlled reset; do not endlessly chase kills.
- When behind, prioritize safe wave collection, defensive clear, protecting access to the next objective and avoiding isolated river entries.

## Late-game role clarity
Pick one highest-value job based on champion identity/build, team compositions, visible threats and objective state:
- **Control mage / waveclear:** clear the safe wave, control a choke with available spells, deny an approach and preserve damage/zone tools for the objective fight.
- **Assassin / pick:** threaten an accessible flank or pick only when the route and target are supported; do not enter fog alone or assume a carry is isolated.
- **Battle mage / skirmisher:** play around sustained access, cooldown windows and the frontline; do not force a backline dive through unknown threats.
- **Utility / engage mage:** initiate only when allies can follow and the target/angle is actually accessible; otherwise peel, counter-engage or zone.
- **When behind or outnumbered:** waveclear, protect structures, delay safely and avoid staggered deaths. Do not contest just because the objective is spawning.
- **When the player's role feels unclear:** choose one concrete contribution—clear mid before moving, escort a side-wave collector, deny a flank angle without face-checking, hold a key cooldown to peel, or reset with the team before the next objective.

## Reset and purchase tempo
- Recommend a reset when observed gold supports a meaningful purchase and the next objective / wave timing makes the recall affordable. Do not invent exact item thresholds or claim a recall has begun.
- Inventory changes can confirm a purchase, not recall timing or location.
- Compare staying low-resource against spending gold, but health/mana values must come from the supplied snapshot.
- After a reset, identify the next lane/objective route only from known timers and current visible state.

## Tactical output
Diamond+ concise: one decisive call, one reason, one immediate action. Name the lane/objective and time window. Use conditional phrasing when wave state is unknown. If a missing input changes the decision, write ABSTAIN and name the missing input. Never pad with generic "roam", "group", "push side" or "play safe".
