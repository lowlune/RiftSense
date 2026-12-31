# Universal Champion Pack Contract

## Runtime baseline

The current runtime contract is `leaguehelper.pack.v2`, implemented by `ui/packs.py`.
This document records the universal shape to preserve compatibility while LeagueHelper
Advanced expands champion coverage.

A pack is declarative JSON, never executable code. The loader selects by canonical
champion name and normalized role, validates provenance, and renders the existing
runtime sections. New profiles author the seven canonical categories below; the
loader adapts them to the legacy v2 renderer so existing packs remain compatible.

## Universal dimensions

- `champion`, `aliases`, and `roles`: champion identity and supported positions.
- `patch`, `retrieved`, `review`, and `sources`: provenance.
- `mechanics`: quoted facts only; `verified: true` requires a patch-scoped source.
- `derived`: arithmetic and estimates; never verified.
- `heuristics`: high-elo preferences and conditional play patterns; never verified.
- `statistics`: sampled data with a sample label; never verified.
- `itemNotes` and `counters`: source-backed notes with explicit verification.
- `decisionRules`: actionable rule, preconditions, optional observed-state triggers,
  source and verification flag.
- `abstentions`: explicit missing-input gates that force an ABSTAIN response.
- `extensions`: reserved metadata for future engine capabilities. The v2 runtime
  does not interpret extension payloads; do not place live-critical rules there.


## Mandatory canonical profile categories

New champion profiles set `authoringSchema: "leaguehelper.champion-profile.v1"` and
must contain these exact JSON keys:

- `Mechanics`: patch-scoped mechanics; entries require `name`, `value`, `source`.
  Only set `verified: true` after source and patch review.
- `Decision_Rules`: actionable rules with `rule`, `preconditions`, and `source`.
- `Heuristics`: high-elo strategic guidance; entries require `name`, `note`,
  `source`; always unverified.
- `Statistics`: sampled data with `name`, `note`, `source`, `sample`;
  never causal and never verified.
- `Derived_Maths`: derived calculations with `name`, `value`, `source`;
  never verified and must disclose assumptions.
- `Patch_Validation`: validation records with `status` and `scope`; explicitly
  identify unreviewed mechanics, stale tricks and the patch checked.
- `Abstentions`: missing-input gates with `when`, `missing`, and `reason`.

The loader maps these canonical keys to the legacy v2 runtime categories in memory.
Existing lowercase v1/v2 packs continue to load. New profiles may also carry
legacy `itemNotes` and `counters` arrays; these are optional extension sections.

## Four expertise layers

Every new profile should declare `expertiseLayers`:
1. `Layer_1_Laning_Clear_Sequencing`: matchup windows, conditional ability-commit windows,
   wave decisions and punish windows; Jungle packs use camp sequencing, gank
   volatility and invade windows.
2. `Layer_2_Champion_Specific_Mechanics`: champion execution and verified
   interaction rules.
3. `Layer_3_Jungle_Objective_Intelligence`: API-supported jungle deltas,
   event-derived last-seen timestamps, camp estimates and objective preparation.
4. `Layer_4_Concise_Tactical_Output`: one decisive call, concise context,
   brief reasoning and one immediate action.

## Future role-module shape

The intended universal v3 direction is one champion identity with independently
selectable role modules:

```json
{
  "schema": "leaguehelper.pack.v3",
  "champion": "Example",
  "aliases": [],
  "roles": ["jungle", "middle", "top"],
  "patch": "verified patch",
  "retrieved": "YYYY-MM-DD",
  "roleModules": {
    "jungle": {
      "decisionRules": [],
      "mechanics": [],
      "abstentions": [],
      "hooks": {}
    },
    "middle": {
      "decisionRules": [],
      "mechanics": [],
      "abstentions": [],
      "hooks": {}
    },
    "top": {
      "decisionRules": [],
      "mechanics": [],
      "abstentions": [],
      "hooks": {}
    }
  }
}
```

This v3 shape is a design contract only, not yet accepted by the current loader.
Do not label a v3 pack as runtime-compatible until `ui/packs.py`, its tests,
the UI pack endpoint and the prompt renderer all implement role-module selection.

Champion-specific hooks remain data contracts, not executable scripts. Examples:
Sylas enemy-ultimate grading, Kindred mark evidence, Ezreal jungle clear-health
and tempo notes, and Neeko disguise/clone and R/Flash decision gates.

## Evidence classes

1. **Verified Mechanics** - sourced, patch-scoped facts; never inferred from memory.
2. **High-ELO Heuristics** - conditional strategic preferences, explicitly unverified.
3. **Situational Calls** - recommendations requiring all listed preconditions.
4. **Predictions** - uncertain estimates with evidence and confidence. Fog-of-war
   predictions from CS/level/item deltas must never be presented as confirmed vision.

## Mandatory abstention policy

When a required input is unavailable, emit `ABSTAIN: <missing field>`. The
Live Client Data API does not provide lane wave state, ward coverage, hidden
positions, enemy cooldowns or whether an opponent was fooled by a disguise/clone.
Never fabricate these values.

## Current prototype

`neeko-mid.json` is intentionally a v2-compatible runtime pack. Its tactical
content is unverified until reviewed against the live patch; it makes no claim
that the draft has been patch-validated.
