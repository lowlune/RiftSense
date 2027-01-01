# LeagueHelper Architecture

- Last reviewed: 2026-12-31
- Reviewed against: main at 9fa2d66 (v1.0.3)
- Native Windows verification: tracked separately in docs/NOTES_TEMPLATE.md; physical overlay validation remains required.
- Repository: leaguebuilderguy/LeagueHelper
- Default branch: main

## 1. Product Overview

LeagueHelper is a local League of Legends coaching application.

It combines:
- Read-only Riot game-state collection.
- PowerShell-based live game monitoring.
- Local deterministic tactical detectors.
- Champion, role and matchup knowledge.
- Gemini-based AI coaching.
- Optional OpenCode inference fallback.
- A local Python dashboard and tactical interface.
- A transparent, click-through Windows overlay.
- Persistent coaching history and action delivery.

The product is a coaching engine first.

The desktop application, dashboard and overlay are interfaces supporting that engine. They are not the primary product differentiator.

## 2. System Map

The main runtime flow is:

```text
League of Legends
    |
    v
Riot Live Client Data API
https://127.0.0.1:2999
    |
    v
AutoCoach.ps1
    |
    +--> Live game snapshots and event collection
    |
    +--> Local Beacon-style detectors
    |       |
    |       v
    |   alert_latest.json
    |
    +--> Get-LiveGame.ps1
    |       |
    |       v
    |   Formatted game-state snapshot
    |
    +--> Champion and role knowledge
    |       |
    |       +--> ui/packs.py
    |       |       |
    |       |       v
    |       |   Champion pack prompt (1800 chars default)
    |       |
    |       +--> knowledge/
    |
    +--> Build coaching prompt
    |       |
    |       +--> Decision engine
    |       +--> Tactical playbook
    |       +--> Coach modes
    |       +--> Shared game sense
    |       +--> Champion pack
    |       +--> Jungle or mid knowledge
    |       +--> Observed enemy jungle tracking
    |       +--> Current game state
    |       +--> Build intent
    |       +--> Previous coaching readout
    |       |
    |       v
    |   Inference provider (one is chosen per request)
    |       |
    |       +--> Gemini Interactions API (when a Gemini key file exists)
    |       |       tools/gemini_worker.py
    |       |       ui/gemini.py
    |       |
    |       +--> OpenCode CLI (when no Gemini key file exists)
    |               agent/lol-coach.md (OpenCode agent instructions)
    |
    +--> coach_latest.json / death_latest.json / alert_latest.json
    |       |
    |       v
    |   read by ui/server.py
    |
    +--> HTTP POST /api/events
            |
            v
       ui/server.py
            |
            +--> ui/timeline.py --> SQLite timeline.db
            |
            +--> GET /api/action
            |       |
            |       v
            |   Unified action selection
            |
            +--> GET /api/game
            +--> GET /api/coach
            +--> GET /api/death
            +--> Other dashboard APIs
            |
            v
       User interfaces
            |
            +--> ui/index.html
            +--> ui/tactics.html
            +--> ui/overlay.html
```

## 3. Entry Points

### Start-LeagueHelper.cmd

Main Windows desktop launcher.

Behavior:
- Starts LeagueHelper.exe when the packaged executable exists.
- Otherwise launches tools/desktop_app.py using Python.
- Supports a console development mode.

### tools/desktop_app.py

Unified Windows desktop supervisor.

Responsibilities:
- Start and supervise the Python server.
- Start and supervise AutoCoach.ps1.
- Manage the system tray icon on its own Windows message-loop thread.
- Register global overlay recovery shortcuts.
- Manage the overlay window and keep it out of the Windows taskbar.
- Open the dashboard.
- Restart AutoCoach.
- Manage process shutdown.
- Manage overlay click-through and edit mode.
- Preserve user configuration.
- Handle desktop updater actions, including scheduled stable-release checks and safe deferral while the League game process is active.
- Allow one instance per Windows session (tools/single_instance.py): a second launch brings the dashboard forward and exits; an unresponsive instance is closed only after the user agrees.
- Write child-process output directly to logs/server.log and logs/autocoach.log. Children must never write into a pipe read by the desktop process: a hung reader froze AutoCoach.
- Write thread stacks to logs/hang.log if Python stops responding, and end the process if Quit takes longer than 45 seconds.
- Offer a debugging run (started automatically in debug mode) that records desktop lifecycle, overlay and updater events and exports a privacy-scoped diagnostic ZIP.

It does not automatically restart a child process that exits. AutoCoach can be restarted from the tray menu.

The desktop supervisor is optional.

It must never become a hard dependency for the standalone dashboard or coaching scripts.

### tools/desktop_diagnostics.py

Installed-app verification capture, started automatically in debug mode and otherwise opt-in. It persists a test session across app restarts, records selected desktop events and Pass/Fail/Blocked acceptance results, and exports a ZIP containing the run event log plus desktop.log and update.log rotations. It excludes credentials, user configuration, SQLite history, runtime game snapshots and screenshots. The user explicitly confirms before starting and exporting; desktop logs should be reviewed before sharing because child-process output may contain game-context details.

### Start-Ui.cmd

Standalone dashboard launcher.

Responsibilities:
- Start ui/server.py.
- Wait for GET /api/health.
- Open the local dashboard in the browser.

Default address:

```text
http://127.0.0.1:7777
```

The port can be overridden using LEAGUEHELPER_PORT.

### ui/server.py

Local HTTP server implemented with Python standard-library components.

Uses ThreadingHTTPServer.

Responsibilities:
- Serve the dashboard.
- Serve the tactics interface.
- Serve the overlay page.
- Expose local JSON APIs.
- Read runtime coaching files.
- Maintain local write-token protection.
- Coordinate timeline storage.
- Expose the unified /api/action interface.

No npm, React or frontend build system is required.

### Start-AutoCoach.cmd

Standalone coaching launcher.

Starts AutoCoach.ps1 with the local timeline endpoint:

```text
http://127.0.0.1:7777/api/events
```

The port follows LEAGUEHELPER_PORT (default 7777).

### AutoCoach.ps1

Main coaching and game-monitoring engine.

Responsibilities:
- Poll the Riot Live Client Data API.
- Detect game starts, endings and reconnections.
- Maintain game sessions.
- Collect game snapshots.
- Track observed enemy jungle information.
- Detect deaths.
- Generate coaching requests.
- Run local tactical detectors.
- Manage inference workers.
- Publish runtime JSON envelopes.
- Send events to the local timeline server.

PowerShell 5.1+ compatibility is required.

### Get-LiveGame.ps1

Game-state formatting utility.

AutoCoach passes the current Live Client snapshot to this script.

It produces compact coaching-ready game information, including:
- Game clock and mode.
- Players and their teams.
- Champions and positions.
- Levels and K/D/A.
- CS, the player's current gold, and item gold values for every player and team.
- Items.
- Ability ranks, keystone and combat stats for the player.
- Dragon/Elder and Baron timers.
- Recent game events.
- Observed player alive/dead state and respawn timer when the Live Client snapshot provides them.

This formatted information is included in coaching prompts. The death state is a global numbers signal only; it does not reveal live champion coordinates, lane priority, vision or jungle-camp availability.

### Get-DraftData.ps1

Champ-select data utility.

Uses common.ps1 and the League Client local API to collect:
- Current draft phase.
- Team champions.
- Enemy champions.
- Assigned positions.
- Bans.
- Pending draft actions.

### Get-MyProfile.ps1

Player profile and champion-pool utility.

Uses the League Client local API to collect:
- Summoner identity.
- Ranked information.
- Champion mastery.
- Recent match history.
- Recent champion performance.

These utilities are separate from the primary live coaching loop.

## 4. Live Coaching and Intelligence

### 4.1 Game-state collection

AutoCoach.ps1 directly polls:

```text
https://127.0.0.1:2999/liveclientdata/allgamedata
```

This is the local Riot Live Client Data API.

ui/server.py also polls this endpoint to build dashboard game state.

The application uses observed game information only.

It does not read game process memory.

### 4.2 Local tactical detection

Local Beacon-style detectors run inside AutoCoach.ps1.

They evaluate observed game information and produce candidates for immediate tactical alerts.

Examples include:
- Dragon/Elder and Baron spawn windows.
- Level spikes.
- Unspent gold opportunities.
- Teamfight kill bursts.
- Enemy item completions.
- Direct opponent deaths.
- Observable CS differences.

The detector pipeline includes:
- Base priority.
- Game-phase weighting.
- Priority score.
- Anti-repetition history.
- Cooldowns.
- Situational candidate selection.

The winning local alert is written to:

```text
alert_latest.json
```

These detectors are separate from the AI inference worker and never consume an inference slot. They run inside AutoCoach.ps1, however, which exits at startup when no inference provider (Gemini key or OpenCode CLI) is available.

They must remain lightweight and must not unnecessarily consume AI inference capacity.

### 4.3 Champion knowledge

Runtime champion packs live in:

```text
knowledge/packs/
```

The pack selection and rendering engine is:

```text
ui/packs.py
```

The offline compiler is:

```text
tools/build_matchup_packs.py
```

The compiler uses:

```text
knowledge/matchups/curated_role_exploits.json
```

New role-specific matchup packs use:
- schema: leaguehelper.pack.v2
- authoringSchema: leaguehelper.champion-role.v1

The default live prompt budget is 1800 characters.

The renderer produces a content manifest describing what information actually reached the model. AutoCoach currently uses only the rendered text; it does not save the manifest.

### 4.4 Knowledge documents

The following knowledge documents contribute to live coaching:

```text
knowledge/decision/DECISION_ENGINE.md
knowledge/tactical/TACTICAL_PLAYBOOK.md
knowledge/macro/SHARED_GAME_SENSE.md
knowledge/jungle/ADVANCED_JUNGLE.md
knowledge/mid/ADVANCED_MID_LANE.md
```

Usage:

- DECISION_ENGINE.md: shared coaching decision policy.
- TACTICAL_PLAYBOOK.md: tactical and matchup playbook.
- SHARED_GAME_SENSE.md: midgame and late-game macro.
- ADVANCED_JUNGLE.md: additional jungle intelligence.
- ADVANCED_MID_LANE.md: additional mid-lane intelligence.

The jungle and mid-lane documents are included when the player's corresponding role is detected.

Do not assume every Markdown document under knowledge/ is automatically loaded.

Verify whether the live code actually reads it.

### 4.5 Coaching prompt construction

AutoCoach assembles the coaching prompt from the following, in this order:

- A short request instruction (live tick or death report; death reports include the pre-death window).
- Decision engine.
- Tactical playbook.
- Optional coaching modes (and any user-supplied scout notes).
- Shared macro knowledge.
- Champion pack.
- Role-specific knowledge.
- Observed jungle tracking.
- Evidence-bounded enemy-jungle invade rules (including confirmed death windows, with camp state and live positions explicitly unknown).
- Player-ultimate readiness guardrail: learned ability rank is not cooldown readiness; the current collector supplies no cooldown/cast state.
- Current game snapshot.
- Privacy-minimized decision-time snapshot and compact decision summary stored with each successful coach advice record.
- Current build intent (the matching PLAN line plus the non-PLAN notes).
- Previous coaching readout.

agent/lol-coach.md is not part of this prompt. OpenCode applies it as agent instructions, so the Gemini path does not receive it.

The champion pack is requested by champion and role. When the role is unknown, a pack for any role of that champion may be selected.

Missing information must remain explicitly unknown.

Never invent hidden information to complete a recommendation.

### 4.6 Inference providers

Primary provider:

Gemini Interactions API.

Implementation:
- tools/gemini_worker.py
- ui/gemini.py

API endpoint:

```text
https://generativelanguage.googleapis.com/v1beta/interactions
```

The model is fixed in code: gemini-3.8-flash (ui/gemini.py).

The API key is stored locally, protected with Windows DPAPI, in:

```text
gemini_api_key.dpapi
```

The direct Gemini worker is used when that key file exists.

Fallback:

OpenCode CLI.

The fallback is chosen by configuration, not by failure. OpenCode is used only when no Gemini key file exists. A failed Gemini request, or a saved key with no usable Gemini worker, is not retried through OpenCode.

On the OpenCode path, AutoCoach uses the model from LEAGUEHELPER_MODEL, then coach_model.txt, then a built-in default, and runs the lol-coach agent. The agent file must be available to OpenCode (install.ps1 asks the user to copy it into the OpenCode agent folder).

Known limitation (from reading the code and measuring the files, not from a live run): the OpenCode path passes the whole prompt on the command line, capped at 28,000 characters (MaxCommandLineChars). The always-included and role knowledge files alone are about 27,600 characters for jungle and 30,400 for mid, before live game data. With the current documents, OpenCode requests for those roles are expected to fail with "prompt too large", and other roles are likely to as well. The Gemini path uses a prompt file and is not affected.

The provider boundary must remain independent of the coaching decision and output contracts.

## 5. Runtime Outputs

The main runtime files are:

```text
coach_latest.json
death_latest.json
alert_latest.json
```

These files contain structured runtime envelopes.

The text-compatible coaching and death outputs are also maintained:

```text
coach_latest.txt
death_latest.txt
```

The files are written to the writable user-data directory, not the installation directory.

The local HTTP server reads these outputs and prepares dashboard and overlay data.

## 6. Unified Action Delivery

The main action-selection endpoint is:

```text
GET /api/action
```

Implemented in ui/server.py.

It considers four sources:

- Death reports.
- Local tactical alerts.
- Coaching recommendations.
- Objective events.

It selects the highest-priority eligible action while considering:
- Priority.
- Age.
- Expiration.
- Session identity.
- Optional client-supplied dismissal filters (`exclude` action IDs and `afterMs` timestamp).

The response contains the selected action, its stable session-scoped identity, status, current timestamp, TTL configuration and priority configuration. The dashboard's Dismiss and Next controls send filters to this shared selector; they do not create an independent frontend arbitration system.

The action interface is the shared delivery boundary for the dashboard and overlay.

Avoid implementing independent alert-selection behavior inside each frontend.

Existing exception: ui/index.html and ui/overlay.html contain fallback logic that builds actions from /api/coach and /api/death. The dashboard uses it whenever it has no live server action; the overlay uses it when it has no successful /api/action response (before the first one, or after a failed request). Their display time limits differ from the server TTLs, and the dashboard has no separate alert label.

## 7. Persistent Timeline

Implementation:

```text
ui/timeline.py
```

Database:

```text
timeline.db
```

The database uses SQLite schema version 3.

It stores:
- Games.
- Events.
- Advice, including optional decisionContext and compact decision summary metadata.
- User-requested historical advice explanations.
- Inference records.
- Coverage intervals.
- Quarantined records.

A successful coach readout stores a compact decision-time snapshot (champions, roles, levels, K/D/A, CS, items, player life state, recent objective/kill events, player resources and known objective state). It excludes summoner identities, full prompts and unrelated personal data. A concise model-authored decision summary records the selected action, alternatives, evidence, risks, unknowns and confidence; it is not private chain-of-thought.

Dashboard → Coaching History lists advice across games using compact metadata from timeline polling; the full decision record is loaded on demand through GET /api/advice/detail. The user can then ask a question about one saved recommendation, explicitly invoking Gemini using only that advice row's historical decision record. Explanations are stored in the advice_explanations table. Legacy advice without a decision snapshot is shown as not reliably explainable; no retrospective reason is fabricated.

AutoCoach does not open the database. It sends records to POST /api/events, so history is only recorded while the server is running.

The timeline supports game review, historical analysis and future coaching-quality evaluation.

Do not treat runtime JSON files as a replacement for the historical database.

## 8. User Interfaces

### Dashboard

```text
ui/index.html
```

Primary dashboard for:
- Application status.
- Game information.
- Coaching.
- Death analysis.
- Setup and provider configuration.
- Build intent.
- Historical information.

### Tactical interface

```text
ui/tactics.html
```

Provides the tactical and strategy-oriented interface.

### Overlay

```text
ui/overlay.html
```

Provides the transparent, always-on-top coaching display.

Normal game mode is click-through.

Edit mode temporarily enables interaction.

The desktop supervisor manages:
- Covering one display in physical pixels, whatever its resolution or DPI scale, and remembering which display (overlay_layout.json).
- True transparency: the form background and the Windows 11 Mica backdrop are removed (make_surface_transparent).
- Tray and keyboard access to show/hide and enter/exit edit mode.
- Removal of the taskbar-app extended style so the overlay remains a tray utility.
- Restoration of click-through after editing.

Inside the page, #overlay-root fills the viewport. Eight elements (clock, status, dragon, baron, coaching, alternative, death report, troubleshooting) each have their own rectangle in CSS pixels, kept inside the viewport. Edit mode shows eight resize handles per element. Advice font size is a separate setting. Rectangles are stored in localStorage key leaguehelper.overlay.layout.v2; positions from the older cards.v1 key were offsets inside a small window and are not migrated.

Recovery shortcuts:
- Ctrl+Shift+F10: show/hide the overlay.
- Ctrl+Shift+F11: enter/exit overlay edit mode.

The overlay starts hidden and can be shown from the tray menu or the recovery shortcut. Outside an active match it is hidden unless Edit Mode is on; the supervisor polls /api/game every 3 seconds, remembers that the user wants it, and shows it again when a match is live. An unknown game state never hides it.

The overlay must not become the main focus of product development.

## 9. Desktop Process Lifecycle

The Windows supervisor manages the lifecycle of the desktop application.

Startup:
1. Resolve the application resource and writable user-data directories.
2. Claim the single-instance lock.
3. Show the tray icon with its complete static menu; register the hotkeys.
4. Seed missing user configuration; start or reuse the local server.
5. Check server health.
6. Start AutoCoach.
7. Open the dashboard (unless --no-browser is given).
8. Initialize the hidden overlay window.

Shutdown:
1. Stop the tray icon.
2. Save overlay geometry and close the overlay window.
3. Stop AutoCoach and its child processes.
4. Close associated Windows Job Objects.
5. Stop the server only when owned by the supervisor.
6. End leftover WebView2 and worker descendants of this process, then release the single-instance lock.

The supervisor must not break standalone operation.

Tray and WebView2 thread ownership:
- The Windows tray loop runs on its dedicated pystray thread.
- pywebview/WinForms owns the GUI thread and its message pump.
- Tray actions, global hotkeys and JavaScript bridge requests dispatch native window operations through the WinForms form's thread-safe `BeginInvoke`; background threads must not call `show`, `hide`, `move`, `resize` or `destroy` directly.
- Requests made before the native form exists are queued and drained when pywebview starts.
- pywebview cancels FormClosing when a `closing` handler returns `False`: an ordinary user close hides the overlay and returns `False`; Quit and Windows shutdown return `True`.
- The JavaScript bridge object must have no public attributes. pywebview scans them recursively, and a public application reference led it into the native window and froze the app.
- Tray menu actions that can wait (network, process control, Quit) run on background threads.
- pystray menu actions must accept no more than its documented `(icon, item)` arguments. Captured submenu state belongs in a closure, not extra default parameters.
- When a downloaded onedir archive carries Windows Mark-of-the-Web, .NET Framework may refuse the bundled `Python.Runtime.dll`. The frozen app removes Zone.Identifier only from its own Python.NET runtime DLL and pywebview interop DLLs before loading the GUI backend. It must not unblock arbitrary application files.

## 10. Storage Architecture

Two separate storage areas exist.

### Application resources

Packaged application:

```text
%LOCALAPPDATA%\Programs\LeagueHelper
```

Development environment:

Repository root.

Contains:
- Python source files.
- PowerShell scripts.
- Knowledge documents.
- UI files.
- Packaged workers.
- Application resources.
- Default configuration files.

Treat installed application resources as read-only.

Never write runtime state into the installed program directory.

### Writable user state

Default Windows location:

```text
%LOCALAPPDATA%\LeagueHelper
```

Override:

```text
LEAGUEHELPER_DATA_DIR
```

On other systems the Python code uses $XDG_DATA_HOME/leaguehelper or ~/.local/share/leaguehelper.

Contains user-specific configuration and runtime information, including:
- build_intent.txt
- coach_modes.json
- dashboard_token.txt
- gemini_api_key.dpapi
- coach_latest.json
- death_latest.json
- alert_latest.json
- coach_latest.txt
- death_latest.txt
- game_epoch.json
- timeline.db
- overlay_layout.json
- debug.json (optional debug-mode override)
- desktop_instance.json (PID of the running desktop instance)
- webview/ (WebView2 profile data)
- logs/
- champion.json and items.json (Data Dragon asset caches)
- update_state.json and .update/

The desktop supervisor passes LEAGUEHELPER_DATA_DIR to child processes.

Configuration defaults are seeded into user data without overwriting existing user configuration.

The application must preserve user data during upgrades.

coach_model.txt and coach_modes.txt are read from the application resources, not from user storage, so edits to an installed copy can be replaced by an update. coach_modes.json in user storage overrides coach_modes.txt. Temporary prompt and worker files are written to the system temp folder.

## 11. Core Architectural Rules

1. Coaching intelligence is the primary product.
2. The desktop supervisor remains optional.
3. Standalone Start-Ui.cmd and Start-AutoCoach.cmd must continue working.
4. Python server/UI remains standard-library based.
5. PowerShell collectors remain compatible with Windows PowerShell 5.1+.
6. Runtime data belongs in user storage.
7. AI inference must stay provider-independent. The dashboard works without a provider; AutoCoach currently requires one to start.
8. Local alerts must not consume AI inference.
9. Existing runtime contracts must remain backward compatible.
10. No hidden game information may be presented as observed fact.
11. No gameplay automation is permitted.
12. The unified /api/action interface remains the shared delivery boundary.

## 12. Sources of Truth

When investigating architecture, inspect these files first:

- AutoCoach.ps1
- ui/server.py
- ui/timeline.py
- ui/packs.py
- ui/gemini.py
- tools/desktop_app.py
- tools/build_matchup_packs.py
- Get-LiveGame.ps1
- agent/lol-coach.md
- .github/workflows/ci.yml

This document is an architectural guide, not permission to assume undocumented behavior.

When documentation and actual implementation disagree, inspect the implementation and tests. Correct the documentation or propose an intentional architectural change.