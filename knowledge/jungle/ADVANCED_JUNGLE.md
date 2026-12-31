# Advanced Jungle Intelligence (Summoner's Rift)

Role-wide coaching for every jungler, not a champion-specific pack.

## Objective preparation — T-75 seconds

Current standard Summoner's Rift schedule; revalidate after patch changes:
- Elemental Dragon: 5:00 first spawn; 5:00 after a kill until Dragon Soul.
- Void Grubs: 8:00, one encounter, pit closes at 14:45.
- Rift Herald: 15:00, one encounter, leaves at 19:45.
- Baron Nashor: 20:00 first spawn; 6:00 after a kill.
- Elder Dragon: 6:00 after Dragon Soul and 6:00 after each Elder kill.

At T-75, don't merely announce a timer. Decide whether to path toward setup, trade the opposite side, invade, cover a likely gank, or concede and cross-map. Check lane movement/priority, reset timing, Smite confidence, enemy-jungle evidence and objective value. The Live Client API does not expose wave state, wards or hidden positions; never claim priority or safe setup without evidence. If essential information is absent, name the check that is needed before committing.

## Matchup and clear archetypes

These are HIGH-ELO HEURISTICS, not fixed routes or confirmed behavior:
- Early gank / strong 1v1 examples: Lee Sin, Xin Zhao, Jarvan IV, Elise, Rek'Sai, Nidalee, Nunu. Respect early river contact; avoid blind 1v1s when level, health, matchup or lane movement is unfavorable. Treat 3-camp pressure as a prediction, not a fact.
- Scaling / farm-oriented examples: Karthus, Fiddlesticks, Shyvana, Master Yi, Lillia, Graves (context-dependent). Expect a higher incentive to sequence camps efficiently; punish only when location or camp absence is supported.
- Invade / skirmish-oriented examples: Kindred, Graves, Nidalee, Shaco, Bel'Veth (context-dependent). Protect vulnerable camps and avoid isolated contests when enemy lane support can arrive first.
- Flexible gank-and-farm examples: Viego, Nocturne, Vi, Wukong, Diana, Hecarim. Infer the next play from observed events and time windows, not champion name alone.

Never assign an exact clear duration or route from champion identity alone. Starting side, leash, camp order and path deviations are not exposed by the Live Client API. Lower confidence or abstain when unavailable.

## Tempo tracking

Use enemy jungler identity, level, CS and changes across observed snapshots. CS is not a camp counter: lane minions and jungle monsters may both contribute. A CS/level delta can support a broad farming/leveling prediction, but cannot prove which camps were cleared or which side they are on.

Evidence priority: explicit events/last-seen data; repeated timestamped CS/level/item deltas; champion clear archetype as a prior; lane movement only if supplied. Every hidden-route call must be PREDICTION with confidence and evidence. Never claim current hidden position, camp status, ward coverage or confirmed countergank window from CS alone.

## Event-driven coaching

Re-evaluate immediately after a champion kill, meaningful inventory change, or large observed spendable-gold increase. Convert the event into a concrete tempo decision: invade, objective, reset, cover a lane, cross-map trade or continue clearing.

The Riot Live Client Data API does not expose a reliable recall-start/recall-complete event. Do not pretend to detect recalls. Inventory changes can confirm a purchase after a recall, but cannot establish when or where the recall happened. Abstain if exact recall timing is essential.

## Output standard

Diamond+ concise: one decisive call, one reason, one immediate action. Distinguish VERIFIED MECHANIC, HIGH-ELO HEURISTIC, SITUATIONAL CALL and PREDICTION (confidence: low|medium|high; evidence: ...). No generic filler. Say which side, what window, what condition changes the call and the fallback. If required evidence is absent, ABSTAIN.
