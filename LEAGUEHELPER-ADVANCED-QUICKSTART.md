# LeagueHelper Advanced - 10-minute preview

This preview keeps the existing LeagueHelper launcher and overlay. Role-specific tactical packs are automatically selected from the Live Client champion and role. Open the dashboard's TACTICS page for the full compact briefing and controls.

## Get it running

1. Download the branch ZIP:
   https://github.com/leaguebuilderguy/LeagueHelper/archive/refs/heads/leaguehelper-advanced/milestone-1-neeko-pack.zip
2. Extract it to a normal folder, for example `C:\LeagueHelper-Advanced`.
3. Ensure Python 3 and opencode are installed and on PATH. The default agent model is
   `opencode-go/deepseek-v4.1-flash`; configure your opencode provider/key once if
   it is not already configured. Change the model ID in `coach_model.txt`, or set
   `LEAGUEHELPER_MODEL` before starting AutoCoach to override it.
4. Start the dashboard by double-clicking `Start-Ui.cmd`.
5. Start coaching by double-clicking `Start-AutoCoach.cmd`.
6. Enter a live Summoner's Rift game. Neeko Mid selects the Neeko prototype pack; any Jungler receives role-wide Advanced Jungle Intelligence; any Mid player receives role-wide Advanced Mid Lane Intelligence automatically.

Wardian remains a separate optional companion. LeagueHelper does not capture the screen,
read game memory, inspect the minimap or automate gameplay.

## What is included

- Existing LeagueHelper dashboard, local Live Client API reader and AutoCoach loop.
- Champion profiles for Graves, Taliyah, Kindred, Ezreal, Sylas, Zyra, Shyvana, Kayn, Ahri, Dr. Mundo, Renekton and Volibear, selected automatically by champion and declared role. Profiles are strategy-only until patch-specific mechanics are verified.
- Neeko Mid knowledge pack injected through the existing `knowledge/packs/` pipeline.
- Role-wide Mid lane intelligence for every mid laner: conditional wave/tempo decisions, roam checks, jungle-mid coordination, reset timing, midgame assignments and late-game role clarity. Wave states remain conditional because the Live Client API does not expose minion positions.
- Role-wide jungle intelligence for every jungler: T-75 Dragon/Grubs/Herald/Baron setup alerts, matchup-based clear archetype priors, enemy-jungle CS/level deltas, and event-driven kill/inventory/gold-spike coaching.
- High-leverage solo-queue decision policy: identifies win paths, snowball conversions, asymmetric trades and meaningful risk/reward; adds one alternative only when genuinely useful.
- Static Tactical Playbook: contextual jungle matchup archetypes, target selection, pressure patterns, teamfight heuristics and solo-queue tempo conversion. It is a strategic prior, not copied proprietary matchup data or patch-certified mechanics.
- Interactive Tactical Command page: open the dashboard and click **TACTICS**. Browse the active champion-role playbook, enable Decision Triage / Experimental Lines / Pressure Mode, and save optional opponent scouting notes. No manual text-file editing required.
- Optional modes are stored in `coach_modes.json` and apply on AutoCoach's next inference. Triage adds WIN PATH / LEVER / FLIP CHECK; Experimental permits one labelled speculative option; Pressure prioritises evidence-backed repeat pressure. All default OFF.
- Sixteen standardized champion-role packs now use `<champ_slug>_<role>.json`; each remains within the existing 1,800-character injection budget and uses the existing pack loader.
- Shared macro intelligence for EVERY role: midgame map conversion, late-game objective setup, side-lane assignments, teamfight job clarity, safe resets and role-independent win-condition decisions. This is especially important for filled Mid games and for late game when the player's job is less obvious.
- Concise Diamond+ tactical output and evidence labels.
- Explicit abstentions for hidden positions, lane wave state, wards and unobserved cooldowns.
- Prompt ordering with decision policy, role intelligence and champion pack before changing live state.
- Configurable OpenCode model via `coach_model.txt` or the `LEAGUEHELPER_MODEL` environment variable.

## Preview limitations

- The Neeko pack is an initial strategic prototype. The new champion profiles are role-aware strategic policies, not patch-certified mechanics databases.
- The current Live Client API does not expose lane minion wave state, ward coverage or
  hidden enemy positions. The coach must abstain or label predictions.
- Recall start/completion cannot be detected through Riot's Live Client Data API; a later purchase may be observed, but its recall timing is not known.
- Enemy route and camp predictions remain uncertain because CS is not a camp counter and the API does not expose enemy positions, wards or camp states.
- Provider switching is configurable through the OpenCode model ID; the selected provider must already be authenticated in OpenCode. A signed installer is not included in this preview.
- This is a source ZIP, not a compiled/signed installer. Automated CI checks source syntax/tests, but the first live Windows gameplay smoke test still needs to happen on your PC.


## Unified Windows desktop application

For the all-in-one Windows experience, run Start-LeagueHelper.cmd from a source checkout after installing packaging/requirements-desktop.txt, or install the generated LeagueHelper-Setup installer. The desktop app starts and supervises the local server and AutoCoach, opens the dashboard, and adds a system-tray menu for the borderless overlay, AutoCoach restart, logs, and clean shutdown.

The installed executable lives under %LOCALAPPDATA%\\Programs\\LeagueHelper. User state (build intent, coach modes, Gemini key, reports, timeline database, assets and rotating logs) lives separately under %LOCALAPPDATA%\\LeagueHelper; set LEAGUEHELPER_DATA_DIR to override it. The installer preserves that user data when upgrading or uninstalling.

The installer includes the Microsoft Edge WebView2 Evergreen bootstrapper and installs the runtime when needed. The dashboard still opens in the default browser if the embedded overlay cannot start. For debugging, run LeagueHelper.exe --console from PowerShell, or run python tools\\desktop_app.py --console in a source checkout.

Build locally on Windows with PowerShell 5.1+ and Python 3.11+: .\\tools\\build_exe.ps1. The script creates an onedir executable, bundled Gemini and champion-pack helper executables, and (when Inno Setup 6 is installed) the per-user installer.
