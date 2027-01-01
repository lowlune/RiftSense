# LeagueHelper Architectural Decisions

Last reviewed: 2026-12-31

This document records permanent product and architectural decisions.

Decisions remain active unless explicitly superseded by a new decision.

An AI agent must not reverse these decisions casually.

## ADR-001: Coaching Product First

Status: Accepted

Decision:

LeagueHelper is an intelligent League of Legends coaching product first.

It is not primarily:
- An overlay customization application.
- A dashboard design project.
- A generic game information display.
- A collection of notifications.

The primary differentiator is the quality of its decisions.

The application should identify meaningful opportunities and help the player make better decisions.

Examples:
- Recognizing when an invade is genuinely valuable.
- Finding a game-changing counter-gank.
- Identifying objective conversion opportunities.
- Recognizing when to punish an enemy mistake.
- Improving jungle tracking and predictions.
- Identifying meaningful matchup-specific item adjustments.
- Knowing when NOT to recommend a play.

A recommendation should be useful enough to justify the player's attention.

The goal is not to maximize the number of alerts.

## ADR-002: Desktop Infrastructure Is Implemented; Runtime Verification Is Tracked Separately

Status: Accepted

Implementation milestones merged:
- PR #5: Unified Windows desktop supervisor, process lifecycle, overlay foundation and installer packaging.
- PR #6: Installed-app tray updater with release lookup, SHA-256 verification, installer handoff and relaunch.
- PR #7: LeagueHelper branding and the first persistent overlay editor.
- PR #11: Overlay recovery/usability corrections, tray-thread handling, recovery hotkeys, visible drag handle, card scaling and editor preferences.
- PR #12: Published v1.0.3 containing PR #10 and PR #11.

The implementation and automated test coverage are real, but a merged PR, passing CI or a published installer does not prove that native Windows behavior works correctly on a player's machine.

Current verification boundary:
- Automated tests and Windows packaging/smoke checks cover selected code paths.
- Physical Windows/WebView2 verification remains required for tray visibility, global hotkeys, taskbar behavior, native dragging/resizing, card movement/scaling, click-through over League, preference persistence, hide-when-idle behavior and installer upgrade/data preservation.
- Do not label these native behaviors fully verified until the manual checklist in docs/NOTES_TEMPLATE.md has recorded the result and environment.
- The v1.0.3 release is published; publication is not proof that the user's installation or in-game behavior has been verified.

Updater scope:
- Installed desktop builds use the system-tray **Check for Updates** action.
- This is a manual check. Automatic startup/idle update checks are not implemented.
- Portable/source builds use the Dashboard → Setup updater.
- See PR #10 and README.md for the supported paths.

Decision:
Do not spend substantial development time expanding the desktop shell without evidence of a defect or meaningful user benefit. Preserve the existing implementation, but keep unverified Windows behaviors visible as outstanding verification work rather than silently treating them as complete.

## ADR-003: Preserve Standalone Operation

Status: Accepted

The desktop supervisor is optional.

These entry points must continue working independently of the desktop wrapper:

- Start-Ui.cmd
- Start-AutoCoach.cmd

The Python server and PowerShell coaching loop must not become dependent on the native desktop wrapper.

Desktop-specific dependencies must remain isolated.

Do not introduce an architecture where launching the dashboard requires WebView2 or a native GUI package.

The existing browser dashboard stays.

A full native dashboard rewrite is explicitly out of scope unless there is a separate, justified decision.

## ADR-004: Python Backend and UI Remain Lightweight

Status: Accepted

The Python server and dashboard use Python standard-library components.

Requirements:

- Python 3.10+.
- Standard-library server and backend.
- No npm.
- No React.
- No frontend build pipeline.
- No unnecessary third-party backend frameworks.

Windows desktop-only dependencies may remain isolated in the desktop packaging environment.

Do not introduce a new JavaScript framework merely for convenience.

Any proposal to change this architecture requires a clear technical reason and a comparison against maintaining the existing implementation.

## ADR-005: PowerShell Compatibility

Status: Accepted

The game collection and AutoCoach scripts target Windows PowerShell 5.1+.

Do not introduce syntax or APIs that require PowerShell 7 without an explicit compatibility decision.

Scripts must continue to parse under Windows PowerShell 5.1.

CI parses scripts with PowerShell 7 (pwsh) only, so check 5.1 compatibility locally.

Use the repository's existing conventions and shared helpers.

## ADR-006: Riot Data and Read-Only Operation

Status: Accepted

LeagueHelper uses official local Riot interfaces.

Permitted data sources:

- Riot Live Client Data API.
- League Client local API.

Data collection is read-only.

The application must not:
- Read game process memory.
- Modify game files.
- Inject code into the game.
- Perform gameplay actions.
- Control the player's champion.
- Automate gameplay.

The product must remain a coaching and information application.

This decision records the product's intended technical boundary. Current Riot third-party application policies must still be reviewed before wider distribution.

## ADR-007: Explicit Feature Exclusions

Status: Accepted

The following features are explicitly excluded.

### No enemy cooldown tracking

Do not attempt to provide enemy ability cooldown information.

Do not infer hidden cooldowns from unavailable state.

### No screen or pixel detection

Do not introduce:
- Screen scraping.
- Pixel recognition.
- Computer vision of the minimap.
- Screen-based ward detection.
- Pixel-based champion position detection.

### No minimap or ward detection

Do not attempt to reconstruct unseen information using pixels or image processing.

Do not claim that a location is unwarded without verified evidence.

### No ability-chatter feature

Do not add a continuous ability event-chatter system.

The product should communicate meaningful strategic recommendations rather than narrate every ability or game event.

### No gameplay automation

All game interaction remains read-only.

### Mandatory abstention

When required information is unavailable, the coach must say:

```text
ABSTAIN: <missing field>
```

This applies particularly to:
- Wave-state claims when the required wave data is unavailable.
- Ward coverage claims when ward data is unavailable.
- Hidden enemy position claims.
- Any tactical conclusion requiring unavailable information.

Unknown is a valid result.

The AI must never fill missing game information with invented certainty.

## ADR-008: Evidence-Based Coaching

Status: Accepted

Separate the following categories:

1. Observed facts.
2. Deterministic calculations.
3. Predictions.
4. Strategic heuristics.
5. Statistical information.
6. Unknown information.

A prediction is not an observed fact.

A heuristic is not a verified mechanic.

A derived number is not automatically a patch-verified number.

Champion pack verification rules must remain enforced.

The AI may reason from observed information, but it must distinguish evidence from inference.

## ADR-009: Gemini Primary, OpenCode Fallback

Status: Accepted

The current provider arrangement is:

- Primary: Gemini Interactions API.
- Fallback: OpenCode CLI.

Fallback means OpenCode is used when no Gemini key is saved. There is currently no automatic switch after a failed Gemini request.

Gemini API keys are protected locally using Windows DPAPI.

The OpenCode model is controlled by coach_model.txt or the LEAGUEHELPER_MODEL environment variable. The Gemini model is fixed in ui/gemini.py.

The coaching engine must not become tightly coupled to one inference provider.

Provider changes must preserve:
- Prompt context.
- Output contracts.
- Game-session correlation.
- Failure handling.
- Runtime envelope compatibility.

Changes to the provider architecture require testing of both configured and fallback paths.

## ADR-010: Knowledge Is Structured and Patch-Aware

Status: Accepted

Champion knowledge must be organized into reusable structures.

Use:
- Champion-role packs.
- Patch information.
- Retrieval dates.
- Research source attribution.
- Explicit verification.
- Decision rules.
- Preconditions.
- Derived calculations.
- Heuristics.
- Statistics.
- Abstention conditions.

Neeko jungle is the initial specialization.

It is not a permanent limitation on champion or role coverage.

Future expansion should use the existing knowledge and pack architecture.

Do not fill packs with generic AI-generated claims.

Research must precede authoritative knowledge updates.

## ADR-011: The Unified Action Interface

Status: Accepted

GET /api/action is the common action-selection interface.

It must preserve:
- Current priority hierarchy.
- TTL behavior.
- Session filtering.
- Stale-action expiration.
- Candidate ordering.
- Existing response format.

Do not make the dashboard and overlay independently decide which recommendation wins.

The common server-side selection contract remains the source of truth.

The dashboard and overlay currently keep limited fallback logic for when no server action is available (see docs/ARCHITECTURE.md). It must not be expanded into a competing selector.

## ADR-012: Browser Dashboard Remains

Status: Accepted

The browser dashboard remains the primary full application interface.

The Windows desktop wrapper provides:
- Launching.
- Process supervision.
- Tray functionality.
- Overlay management.
- Updating.

Do not replace the browser dashboard with a completely new native application as an incidental feature.

## ADR-013: HEAVY TASK Protocol

Status: Accepted

Some engineering tasks are unusually fragile and complex.

The following are explicitly HEAVY TASKS:

- Tuning detector thresholds using actual games.
- Improving situational alert selection.
- Reducing false positives and low-value recommendations.
- Validating recommendation timing and delivery.

Other tasks may be reclassified as HEAVY when implementation complexity warrants it.

This includes:
- Complex champion-specific logic.
- Complex matchup reasoning.
- New prediction systems.
- Changes to core inference orchestration.
- Provider architecture changes.
- Major changes to session or action arbitration.

A HEAVY TASK must never go directly from an idea to rushed implementation.

Research, prerequisites, design and validation come first.

See the complete protocol in root AGENTS.md.

## ADR-014: Priority 2 Is Not an Implementation Shortcut

Status: Accepted

The four coaching-quality refinement tasks are Priority 2, not Priority 1.

They remain strategically important.

However, their research and validation requirements mean they should not be rushed into the main intelligence pipeline.

Priority classification does not reduce their engineering complexity.

## ADR-015: Optional Features Stay Optional

Status: Accepted

The following are supporting or optional:

- Baron/objective replica enhancements.
- Additional overlay appearance controls.
- Opacity controls.
- Layout presets.
- Dashboard customization.
- Cosmetic changes.
- Additional diagnostics.

They must not distract from the main coaching product.

The objective replica is optional and can be disabled or ignored without affecting the core product.

(No component named "replica" exists in the repository as of v1.0.2.)

It must never become an architectural dependency.

## ADR-016: GitHub Is the Source of Truth

Status: Accepted

Repository:

https://github.com/leaguebuilderguy/LeagueHelper (the "upstream" remote, lowlune/RiftSense, is not this project's source of truth)

Main is the stable integration branch.

Development should follow:

1. Define the feature and its purpose.
2. Inspect the current codebase.
3. Establish prerequisites.
4. Create a dedicated branch.
5. Implement in focused changes.
6. Run appropriate tests.
7. Open a pull request.
8. Review changes and CI.
9. Merge after validation.
10. Publish a release only when justified.

GitHub Desktop is the user's primary local Git interface.

OpenCode Desktop is the local development and implementation environment.

Claude can contribute design reviews, independent research and second opinions.

ChatGPT is used for engineering direction, architecture, product reasoning and validation planning.

The user retains final product and scope decisions.

Never make unrequested broad changes.

## ADR-017: Preserve User Data During Updates

Status: Accepted

The installed application and user-data directory are separate.

Updates must preserve:
- Gemini configuration.
- Build intent.
- Coaching preferences.
- Local history.
- Overlay positions.
- User-specific settings.

Never solve an installer or upgrade problem by deleting user configuration.

## ADR-018: Documentation Is Part of the Architecture

Status: Accepted

The following documents are permanent engineering references:

- docs/ARCHITECTURE.md
- docs/CONTRACTS.md
- docs/DECISIONS.md
- docs/NOTES_TEMPLATE.md
- AGENTS.md
- CLAUDE.md

Whenever a deliberate architectural change affects these documents, update the relevant documentation in the same PR.

AI agents must read the architecture, contracts and decisions before modifying code.

## ADR-019: Overlay Editing Must Have an Escape Hatch

Status: Accepted

Decision:

A transparent click-through overlay must never trap the player behind an immovable window.

The Windows desktop app provides redundant access to overlay visibility and edit mode:
- System tray menu.
- Ctrl+Shift+F10 to show/hide.
- Ctrl+Shift+F11 to enter/exit edit mode.

The edit UI exposes direct movement and eight-handle resizing of every card on a full-display transparent window (see ADR-025), and a visible Done action that restores click-through. The overlay is a tool window, not a taskbar application window.

Overlay appearance controls remain supporting features. A broader visual redesign is a separate design-review task and must not be mixed into functional recovery work.



## ADR-020: Installed Desktop Updates Are Scheduled but User-Approved

Status: Accepted

Decision:

Installed Windows desktop builds perform a quiet update check 60 seconds after startup and then approximately every six hours. If the League of Legends game process is running, or Windows cannot confirm that it is closed, the check is deferred and retried after 15 minutes.

When a newer stable release is available:
- Notify the user.
- Require explicit approval before downloading/installing.
- Verify the installer using the published SHA-256 digest.
- Recheck that the game is closed before update handoff.
- Preserve the existing per-user data directory.
- Retain the manual tray-menu update action.

The application must never silently install an update. Portable/source updater behavior remains separate.

## ADR-021: Physical Windows Acceptance Uses an Opt-In Diagnostic Run

Status: Accepted

Decision:

The installed desktop app provides an explicit debugging run for the outstanding Windows/WebView2 acceptance checklist.

The run records selected lifecycle, overlay, hotkey, updater and user-entered Pass/Fail/Blocked events. It persists across app restarts and can export a ZIP containing the run event log plus desktop.log and update.log rotations.

The bundle excludes API keys, configuration files, SQLite timeline/history, runtime game snapshots and screenshots. Desktop logs may contain child-process output and game-context details, so the app must warn the user to inspect the bundle before sharing it.

Diagnostic capture is opt-in when debug mode is off; while debug mode is on it starts automatically (ADR-025). It is never uploaded. It must not become an always-on telemetry service or collect screen contents, game memory or unrelated personal data.

A log event proves that code executed, not that a visual behavior worked. User-recorded results and actual Windows testing remain the acceptance evidence.

## ADR-022: Tray Requests Must Respect WebView2 UI Thread Ownership

Status: Accepted

Decision:

The Windows system tray and global hotkey loop may run outside the pywebview GUI thread, but they must not directly manipulate the native WebView2/WinForms window.

- Route show, hide, move, resize and destroy operations through the owning WinForms UI thread using its thread-safe dispatcher.
- Queue requests that arrive before the native window is initialized.
- Respect pywebview FormClosing semantics: a handler that returns False cancels the close. Return False only after hiding on a user-initiated close; explicit Quit returns True. (Corrected 2027-01-01: this rule was documented and implemented the wrong way round, so Quit never ended the process.)
- Keep tray callbacks within pystray's supported callback signature.
- On shutdown, stop background services and dispatch native window destruction to the GUI thread so the main WebView2 loop can exit cleanly.
- For downloaded onedir builds, remove Mark-of-the-Web only from the app's bundled Python.Runtime.dll and pywebview interop DLLs before loading the backend. Do not remove download marks from arbitrary files.

This preserves the existing browser dashboard, local server, user-data layout and runtime contracts.

## ADR-023: Historical Coaching Explanations Are Evidence-Bound

Status: Accepted

Decision:

Each successful coach recommendation may retain a compact, privacy-minimized snapshot of the game state available when the recommendation was generated, together with a concise decision summary (selected action, alternatives, evidence, risks, unknowns and confidence).

- Do not persist the full prompt, API key, summoner identity, or private chain-of-thought.
- Historical explanations are user-initiated only; do not make an automatic Gemini call for every recommendation.
- Explanations must use the original decision-time record, never current game state or hindsight.
- If an alternative was not captured in the original decision summary, label any comparison as retrospective rather than claiming it was the model's original rejection reason.
- If a legacy advice row has no decision snapshot, say that its original reasoning cannot be reliably reconstructed. Do not invent a justification.
- Persist successful explanations separately from the advice row so multiple explanations do not overwrite original decision evidence.
- Timeline schema version 3 adds the advice_explanations table additively; migrations must preserve every existing record.

## ADR-024: Invade and Ability Recommendations Must Respect Observable State

Status: Accepted

Decision:

The coaching model may use only facts exposed by permitted read-only game-data sources. It must distinguish observed state from inference and unknowns.

- The current Live Client feed exposes player alive/dead state and respawn timers, but not live champion coordinates, lane priority, jungle-camp clear events or camp availability. A jungler death can establish a temporary numbers window, not prove that a named camp is up or that the player can safely reach it.
- Invade recommendations must account for observed death timers and team numbers, but must remain conditional when location, camp state, vision or escape route are unknown. Never present an inferred camp state as observed fact.
- The current collector exposes learned ability metadata but not the player's cooldown remaining or cast events. Never recommend an immediate ultimate cast when readiness is unknown.
- Enemy cooldown tracking remains excluded. Do not add minimap pixel detection, screen capture, game-memory reading, or gameplay automation to solve these gaps.

A future source integration that can provide additional live state requires a separate architecture and policy review before implementation.

## ADR-025: Test Builds Are Debuggable, Single-Instance and Full-Display

Status: Accepted (requested by the user, 2027-01-01)

Decision:

- Debug mode is on by default during the test phase and has one switch (ui/debugmode.py, LEAGUEHELPER_DEBUG or debug.json). Turn the default off before a public release. Debug output stays local and must not contain keys, tokens or full prompts.
- Only one desktop instance may run. The owner must acknowledge a second launch; a hung owner is reported and is closed only with the user's consent. Never end a process whose executable name does not match.
- Outside an active match the overlay is hidden unless Edit Mode is on, and returns in the next match if the user had turned it on. Quit ends the whole process tree.
- The tray icon and its static menu appear before any server, network or WebView2 work.
- The overlay window covers a whole display. Cards are placed and sized individually by direct manipulation; there is no shared card container and there are no size sliders. Font size remains a separate setting.
- Game state, coach availability and advice freshness are three separate facts. No interface may derive "not in a game" from a silent coach or old advice.
