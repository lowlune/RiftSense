# RiftSense Advanced - 10-minute preview

This preview keeps the existing RiftSense launcher and overlay. The Neeko Mid pack is
automatically selected when AutoCoach sees Neeko and the Live Client reports MIDDLE.

## Get it running

1. Download the branch ZIP:
   https://github.com/leaguebuilderguy/LeagueHelper/archive/refs/heads/riftsense-advanced/milestone-1-neeko-pack.zip
2. Extract it to a normal folder, for example `C:\RiftSense-Advanced`.
3. Ensure Python 3 and opencode are installed and on PATH. The default agent model is
   `opencode-go/deepseek-v4.1-flash`; configure your opencode provider/key once if
   it is not already configured.
4. Start the dashboard by double-clicking `Start-Ui.cmd`.
5. Start coaching by double-clicking `Start-AutoCoach.cmd`.
6. Enter a live Summoner's Rift game as Neeko Mid. The existing pack loader selects
   `knowledge/packs/neeko-mid.json` automatically.

Wardian remains a separate optional companion. RiftSense does not capture the screen,
read game memory, inspect the minimap or automate gameplay.

## What is included

- Existing RiftSense dashboard, local Live Client API reader and AutoCoach loop.
- Neeko Mid knowledge pack injected through the existing `knowledge/packs/` pipeline.
- Concise Diamond+ tactical output and evidence labels.
- Explicit abstentions for hidden positions, lane wave state, wards and unobserved cooldowns.
- Prompt ordering with static instructions and champion pack before changing live state.

## Preview limitations

- The Neeko pack is an initial strategic prototype, not a patch-certified mechanics database.
- The current Live Client API does not expose lane minion wave state, ward coverage or
  hidden enemy positions. The coach must abstain or label predictions.
- Provider switching, the expanded 75-second objective-prep triggers and a new signed
  Windows release are not included in this preview.
- This is a source ZIP, not a compiled/signed installer. No claim is made that it has
  passed Windows runtime testing yet.
