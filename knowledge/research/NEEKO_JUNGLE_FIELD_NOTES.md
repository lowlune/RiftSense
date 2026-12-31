# Neeko jungle — research dossier

**Reviewed:** 2026-12-31  
**Runtime pack:** `knowledge/packs/neeko_jungle.json`  
**Status:** Experimental off-meta; researched, not patch-certified.  
**Purpose:** Turn Neeko's disguise and clone into conditional jungle tempo and objective mindgames without claiming the app can see enemy vision or lane waves.

## Executive read

Neeko jungle is not a generic AP jungler with a novelty passive. Her best edge is information asymmetry: she can present a different unit silhouette, copy an allied champion, and send a controllable clone along a second route. That creates unusual gank entries, false reinforcement signals and objective-choke distractions. The payoff depends on the enemy seeing only part of the approach and on Neeko's team being able to follow up.

Current aggregate data does not support describing her as a top-tier jungle pick, but it does show a real, measurable player base. MetaBot's Patch 26.24 page reports 2,073 ranked Neeko jungle games. Its typical full clear is 3:01; its Master+ subset reports 2:50 from 187 games and an early fight before 4:00 in 68% of games. These are descriptive samples, not proof that a particular route or early fight causes wins.

## Specialist trail

### Marcy / “jungle girl”

This is the most useful current specialist lead found in this research pass.

- Onetricks.gg lists `jungle girl #marcy` at Master, with 532 Neeko games, 55% win rate, 6.9 CS/min and 3.69 KDA in the displayed S2026 profile. The profile page does not isolate those 532 games by role, so do **not** quote the 55% as a jungle-only win rate.
- A public April 10, 2026 Season 16 guide post by Marcy discusses Neeko jungle, a high-damage AP approach, and the Rocketbelt-versus-Stormsurge choice. Its item order is patch-sensitive and is not copied into the runtime pack as a current build recommendation.
- A Dec 15, 2026 r/neekomains clear discussion describes a melee-minion disguise route attributed to watching a Masters Neeko player named Marcy. The poster's route is an experimental three-camp clear: Q Raptors, Q-pull Red, switch into melee-minion form, Q-pull Krugs while finishing Red, then use the timing to meet the third wave. This is community-reported tech, not a verified optimal clear.
- The specialist's public stream handle is `marcypig`; review recent VODs for the actual sequence before turning it into a default recommendation.

### Other useful video / guide leads

- Sawyer Jungle, “HOW to NEEKO jungle in SEASON 16!!!” (2026-02-07): recent in-depth jungle guide; use for clear and role-level decision review.
- ivee, “2026 neeko jungle clear guide” (2026-02-04, Patch 26.3): dedicated clear demonstration; compare its route against the current Patch 26.24 aggregate path.
- ProGuides, “The Ultimate Guide to Master Neeko like a 1-Trick”: useful passive and minion-wave gank explanations, but older.
- styllEE's Challenger Neeko Jungle guide is archived and from Season 8; historical inspiration only, never current build or path authority.

## Current-patch jungle baseline

MetaBot's Patch 26.24 route sample (last updated 2026-12-30):

- Most common route: Blue Buff → Gromp → Wolves → Raptors → Red Buff → Krugs.
- Typical full clear: 3:01; fastest 10%: 2:45.
- Master+ typical clear: 2:50, from 187 games.
- Master+ first fight before 4:00: 68%.
- Blue start is the most common opening on both sides, around 42% of games.

Use this as a reference distribution, not a script. If the game presents a high-quality lane setup, Neeko's disguise can justify a deviation; if the setup is absent, do not force a low-value gank just because a three-camp route exists.

## Mechanics: what is safe to say

### Inherent Glamour / Sho'Ma

The current League of Legends Wiki documents disguises from allied champions and targetable non-epic monsters, minions, traps, wards, pets and jungle plants. Neeko can select stored forms from her disguise UI. The disguise fakes superficial presentation and minimap identity; it does not grant the copied champion's abilities.

### Ward disguise is not stealth

A ward-form Neeko is still visible and targetable. It does not create real vision, become an actual ward, or make Neeko invisible. A Control Ward can disable the ward disguise according to the current wiki. The wiki also documents that ward/trap forms may avoid turret targeting until Neeko damages a champion; treat that as a patch-sensitive dive interaction and test it before using it. Do not describe this as “walking through wards unseen”; the strategic value is a brief silhouette / minimap misread or baited check, not stealth.

### Plant disguise is not a functional plant

The wiki documents plant-like visual behavior and notes that the disguise creates plant roots at Neeko's location. Do not claim she can launch herself with a fake Blast Cone, heal from a fake Honeyfruit, or create a usable plant interaction. Treat plant-form baits as visual misdirection only unless tested in a current-patch custom game.

### Shapesplitter

Riot's Patch 13.9 notes added clone redirection and clone animations/sounds for recall and emotes; the current wiki documents a brief invisibility window for Neeko and the clone. The clone can scout its short path and reveal a brush, so use it as expendable, temporary vision as well as a decoy. It is not persistent ward coverage or a second champion. Patch 26.5 moved the cooldown start to clone expiration and removed a clone-only joke command, increasing the tempo cost of repeated scouting. Spell interactions vary; never claim it blocks every projectile or consumes every targeted ability.

### Minion-form attack speed: unresolved / likely stale

Older and newer community posts describe minion disguises as giving faster attacks. Riot's Patch 13.9 notes explicitly removed Neeko inheriting higher base attack speed or movement speed from a disguise. Current official/wikilore evidence therefore does not justify a guaranteed minion-form attack-speed bonus. The 2026 community clear technique may be exploiting another interaction or may be misattributing the speed; test it before promoting it.

### Ward-form turret interaction (test before ranked use)

The current wiki records that Neeko disguised as a unit not targetable by turrets (including wards/traps) may not be targeted by turrets until she damages a champion. This is potentially a major dive/exit tool, but it is patch-sensitive and can be confused with ordinary champion targeting. Validate it in a custom game on the live patch before the coach recommends any turret dive. It does not make Neeko invisible or safe from enemy champions.

## High-value play patterns

### 1. Objective “false arrival” setup

**Timing:** start planning at the normal objective-prep alert (about T-75); execute the deception around T-45 to T-20.

1. Before leaving fog, store an allied champion, ward or plant disguise that fits the approach. An allied champion form is best when the goal is to suggest a teammate is arriving; ward/plant form is only a silhouette trick.
2. Enter from a flank the player has personally confirmed is not warded. The Live Client API cannot confirm that.
3. Send W clone down the obvious river/pit entrance. If using an allied champion disguise, the clone can reinforce the false impression of an additional arrival.
4. Hold the real Neeko on the alternate angle. When enemies turn toward the clone or group in the choke, use E through the front line and R when the cluster makes the ultimate valuable.
5. If the enemy does not react, do not camp the disguise indefinitely. Convert to normal flank, objective control or a cross-map trade.

**Why it works:** opponents may allocate attention and spells toward the visible decoy while the real Neeko enters from a second angle. This is a situational call, not a guaranteed fool.

### 2. Bait the jungler who is already on dragon / Baron

This requires the player to actually see the enemy jungler committing to the objective; the coach must not infer it from a timer.

- Use a ward/plant disguise briefly near the pit lip or approach to invite a check. It is not stealth and can be attacked.
- Send W clone across the expected exit or main entrance to create a second threat.
- Move the real Neeko around the opposite side. If the jungler turns to inspect the disguise/clone and your team can follow, E/R from the flank.
- If the enemy does not turn, or the route is not safe, stop the bluff and choose a real contest or cross-map trade.

The intended trick is to create a decision delay or split attention while the objective is being taken—not to pretend the API knows the enemy's exact location or vision.

### 3. First-melee-minion wave gank

- Only use this when the player can visually confirm the incoming wave's composition and Neeko can enter before the first melee minion is counted.
- Match the first melee minion's place in the wave; do not enter as a mismatched unit or after the wave is already visible.
- Approach from the lane edge, let the disguise carry the approach, then E through the wave and let the laner follow.
- Ping the intended play to the ally first. The Live Client API does not expose minion-wave state, so the coach must phrase this conditionally.

### 4. Two-lane / fake-teammate pressure

Take an allied champion disguise when that teammate is actually elsewhere. Send W clone down the obvious entrance while Neeko uses the alternate route. This can suggest a second body or split the enemy's attention, especially around a narrow objective choke. It is not reliable against opponents who have full vision or recognize the clone.

### 5. Small-monster disguise and camp-to-lane transition

Raptor / small-monster disguises can make an unusual approach visually plausible around jungle corridors. Use them only when the player knows the route and nearby camp context. Do not claim invisibility, safe face-checking or a guaranteed minimap misread.

## Runtime rules and hard limits

- No enemy ability cooldown tracking, Q/W/E/R readiness narration or cooldown polling.
- No minimap pixel detection, ward detection, screen capture or hidden-position claims.
- The coach cannot see lane minion waves, enemy vision, whether an opponent was fooled, or an unreported enemy objective attempt.
- Any enemy-jungler-on-objective play must be conditional on the player observing it.
- Ward/plant disguise is not stealth; plant form is not an interactive plant.
- The three compact matchup bullets are only the short runtime summary. This dossier is the research trail, not an instruction to inject every paragraph into the 1,800-character prompt.

## Custom-game validation checklist

Before marking any interaction patch-verified, test in a custom/practice game with a second observer or bot where possible:

- [ ] Ward disguise visibility, minimap icon, targetability and Control Ward interaction.
- [ ] Plant disguise: confirm whether roots are visual-only and whether any fake plant interaction exists.
- [ ] Ally champion disguise + W clone: check appearance, minimap icon, animation, movement and whether the clone is distinguishable.
- [ ] Clone redirection, recall/emote animation and representative projectile interactions (test each spell separately).
- [ ] Compare attack speed and movement speed in Neeko form versus minion/monster disguises; do not rely on old community claims.
- [ ] Time the standard six-camp route and the Marcy-inspired three-camp route on the current patch, recording health, smite, level and lane-wave arrival.
- [ ] Test the objective bait only in a controlled custom game; do not use a practice-bot result as evidence that ranked opponents will be fooled.

## Sources

- Current mechanics: https://wiki.leagueoflegends.com/en-us/Neeko
- Riot historical mechanics patch: https://www.leagueoflegends.com/en-gb/news/game-updates/patch-13-9-notes/
- Patch 26.5 clone-utility adjustment: https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-5-notes/
- Current clear data (Patch 26.24): https://metabot.gg/en/league/champion/Neeko/jungle-path?role=JUNGLE
- Marcy OTP profile: https://www.onetricks.gg/players/Pzo3ju85lIElL2wd_t5Hx7ucnKltc36zmwO7J7gS2oENUNAGObemKEMAo98haC61OhwJygCFkUerRw
- Marcy Season 16 guide post: https://teapawt.org/marcypig/highlights
- Marcy-inspired 3-camp clear discussion: https://www.reddit.com/r/neekomains/comments/1ylmydl/new_blue_side_neeko_jungle_clear/
- Neeko clone / disguise community discussion: https://www.reddit.com/r/neekomains/comments/1qr7iwf/any_tips_tricks_or_troll_suggestions/
- Ward-form visibility / clone interaction discussion: https://www.reddit.com/r/neekomains/comments/1qxbs89/
- Recent jungle guide: https://www.youtube.com/watch?v=hXvqa08UbbQ
- Current-season clear guide: https://www.youtube.com/watch?v=Xqzv7Z_WLR0
- ProGuides Neeko one-trick guide: https://www.proguides.com/guides/league-of-legends/the-ultimate-guide-to-master-neeko-like-a-1-trick/
