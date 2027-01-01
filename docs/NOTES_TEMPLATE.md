# LeagueHelper Development Notes

Last updated: 2027-01-01

Purpose:
A permanent development notebook for product ideas, bugs, architecture decisions, research, tasks and completed work.

The main roadmap is maintained here.

The authoritative engineering rules are in AGENTS.md.

---

# 1. Note Tags

Use these tags to classify notes.

## Ideas and planning

[IDEA]
New concept, product opportunity or possible improvement.

[BACKLOG]
Accepted idea that is not currently scheduled.

## Architecture and implementation

[SPEC]
Detailed technical specification.

[FLOW]
Process, architecture, data flow or execution sequence.

## Problems and corrections

[BUG]
Identified defect or unexpected behavior.

[FIX]
Proposed or implemented correction.

## Permanent restrictions

[GUARDRAIL]
Important technical or product constraint.

[DONT]
Explicitly rejected approach or prohibited behavior.

## Completed work

[DONE]
Completed and validated functionality. Use this tag only after the acceptance criteria are validated. A merged PR, passing CI or published release alone is not sufficient when the feature requires manual Windows or real-game verification.

[CHANGELOG]
Historical record of an implementation or release.

## Complex engineering

[HEAVY TASK]
Research-intensive, fragile or architecturally complex work.

A HEAVY TASK requires prerequisites, research, a written design, independent review where useful, multiple implementation iterations and validation.

---

# 2. Priority System

Strategic priority and engineering complexity are separate classifications.

A task can be Priority 2 and HEAVY.

A completed task remains completed even if its strategic priority was high.

Implementation, automated validation, physical/manual validation and release publication are separate facts. Record each separately. Never infer one from another.

## PRIORITY 1 - CORE COACHING INTELLIGENCE

The primary product.

Objective:

Make LeagueHelper genuinely smarter at understanding the game and identifying opportunities that help the player win.

### Delivered foundation

[DONE]
Gemini-based coaching foundation.

[DONE]
Event-driven coaching pipeline.

[DONE]
Live game-state collection.

[DONE]
Beacon-inspired local detector foundation.

[DONE]
Priority scoring and game-phase weighting.

[DONE]
Alert history and anti-repetition foundation.

[DONE]
Unified /api/action delivery interface.

[DONE]
Riot Data Dragon champion and item foundation.

[DONE]
Initial Neeko jungle specialization.

[DONE]
Champion pack loading and prompt integration.

### Main development direction

[BACKLOG]
Improve game-state-aware recommendations.

[BACKLOG]
Identify more genuinely game-changing opportunities.

[BACKLOG]
Recognize punish windows and convert enemy mistakes into advantages.

[BACKLOG]
Improve jungle tracking and predictions using observed information.

[BACKLOG]
Improve decisions around invades, counter-ganks, objectives, rotations and farming.

[HEAVY TASK]
Build evidence-backed enemy-jungle invade opportunity intelligence.

Desired behavior:
Identify when stealing an enemy camp is a worthwhile option, weighing camp availability, enemy-jungler threat, nearby lane support, timing, escape route and opportunity cost. Recommend the invade only when the evidence supports it; otherwise abstain or present it as a conditional opportunity.

Current prerequisite gap (verified against the documented Live Client Data API on 2027-01-01): the player list exposes assigned role, alive/dead state, level, CS and items, but not live champion coordinates; the documented event sample includes champion/objective events but no jungle-camp-clear events. Enemy-jungler CS/level deltas do not identify which camp was cleared or whether a particular camp is available. Do not claim a camp is confirmed up or a jungler is on a particular side from these fields.

Research allowed data sources and feasible evidence models before claiming camp availability. Preserve ADR-006/007: read-only permitted interfaces only; no minimap pixels, memory, or gameplay automation. Any inferred camp state must be labelled as a prediction with confidence and must never be presented as observed fact.

Phase 1 implementation on the Round 2 branch exposes observed UP/DEAD and respawn timers in team rows and adds prompt rules for conditional invade windows. A PowerShell fixture test covers the life-state formatter. This is not full camp detection: camp availability and live positions remain unavailable in the current permitted feed; automated validation is pending.

References:
- https://support-developer.riotgames.com/hc/en-us/articles/22698698001939-League-of-Legends (Live Client Data API)
- https://static.developer.riotgames.com/docs/lol/liveclientdata_events.json (documented event sample)


[BACKLOG]
Improve dynamic item advice when enemy threats justify meaningful adjustments.

[BACKLOG]
Improve the ability to identify when NOT to act.

[BACKLOG]
Make recommendations more contextual and specific to the actual game situation.

Standard:

A recommendation should identify an opportunity, explain its value and help the player make a better decision.

Avoid generic advice and descriptions of situations that do not change the player's decision.

---

## PRIORITY 2 - REFINEMENT AND QUALITY

Objective:

Improve the reliability, accuracy, relevance and timing of the intelligence.

The following four tasks are all HEAVY TASKS.

### Evaluation foundation prerequisite

[BACKLOG]
Build a representative coaching evaluation set and scorecard before changing fragile detector or recommendation logic.

Status:
Not yet documented as complete. Use real game sessions, preserve the relevant timeline and runtime evidence, and label expected opportunities, missed opportunities, false positives, low-value advice and delivery timing. Define baseline metrics before tuning.

Why it matters:
The four HEAVY TASKS below cannot be responsibly calibrated from intuition or a handful of anecdotes. If the required game samples and labels are unavailable, collect them first rather than pretending the thresholds or selection policy are validated.

### [HEAVY TASK] 1. Tune detector thresholds using actual games

Status:
Not started as a validated improvement. No measured baseline and labeled evaluation set are recorded in this roadmap.

Do not randomly change detector numbers.

Prerequisites:
- Understand existing detector implementation.
- Collect representative game examples.
- Establish what should and should not have triggered.
- Identify false negatives and false positives.
- Define measurable acceptance criteria.

Work:
- Evaluate existing thresholds.
- Compare different situations.
- Adjust detector conditions and weights.
- Validate on historical examples and actual games.

### [HEAVY TASK] 2. Improve situational alert selection

Status:
Not started as a validated improvement. No measured baseline and labeled evaluation set are recorded in this roadmap.

Objective:

Select the most important available recommendation when several situations occur simultaneously.

Prerequisites:
- Understand current candidate generation.
- Map the existing priority and phase-weighting systems.
- Identify overlapping and conflicting recommendations.
- Define what makes one opportunity more important than another.

Work:
- Evaluate competing opportunities.
- Account for urgency, reward, risk and opportunity duration.
- Improve context-sensitive selection.
- Prevent low-impact alerts from displacing valuable plays.

### [HEAVY TASK] 3. Reduce false positives and low-value recommendations

Status:
Not started as a validated improvement. No measured baseline and labeled evaluation set are recorded in this roadmap.

Objective:

Increase the percentage of useful recommendations.

These are two different problems.

False positive:
The system believes an insufficiently supported situation exists.

Low-value recommendation:
The situation is real, but the advice does not meaningfully improve the player's decision.

Prerequisites:
- Categorize errors separately.
- Collect real examples.
- Understand the detector and inference failure modes.
- Define relevance and confidence criteria.

Work:
- Identify unsupported conclusions.
- Improve evidence requirements.
- Suppress irrelevant advice.
- Preserve useful strategic opportunities.
- Validate that quality improves without simply eliminating alerts.

### [HEAVY TASK] 4. Validate recommendation timing and delivery

Status:
Not started as a validated improvement. No measured baseline and labeled evaluation set are recorded in this roadmap.

Objective:

Ensure the best recommendation reaches the player while it is still useful.

Prerequisites:
- Map the entire detection-to-delivery pipeline.
- Understand observation timestamps.
- Understand inference and delivery latency.
- Identify expiration and stale-action behavior.

Work:
- Measure detection latency.
- Measure decision latency.
- Measure delivery latency.
- Improve expiration behavior.
- Validate urgent recommendations can replace outdated advice.

[HEAVY TASK]
Historical decision explainability for Dashboard → Coaching History.

Desired behavior:
Let the user open a historical recommendation, ask why it was chosen over an alternative, and receive an explanation grounded only in the evidence available when that recommendation was generated. Preserve a compact decision record (observed state, evidence/inference labels, candidate alternatives, confidence and unknowns) with the advice. Explanations must not use current game state or invent missing evidence. User-initiated Gemini requests only; persist successful explanations for revisit.

Prerequisites:
- Trace the full inference-to-timeline write path and existing SQLite schema.
- Define the minimum decision snapshot that is actually available at generation time.
- Design a backward-compatible migration and preserve all existing history.
- Test legacy advice records with missing decision evidence; the UI must say when the historical reason cannot be reconstructed.

Status: Round 2 implementation added: privacy-minimized decision-time snapshots, concise model-authored decision summaries, SQLite schema v3 explanation storage, cross-game Coaching History, on-demand advice detail loading and a user-initiated Gemini endpoint. Timeline migration, legacy abstention and API tests are included. All four CI jobs passed in final Round 2 run 53070414095, including Python tests, PowerShell parsing/fixture, Windows package smoke test and portable preview. Draft PR #16 remains unmerged; no existing history is intentionally rewritten.

### Other Priority 2 tasks

[BACKLOG]
Expand champion and matchup knowledge.

Classification:
Normal initially; potentially HEAVY depending on complexity and research requirements.

[BACKLOG]
Improve Gemini/OpenCode provider reliability and selection.

Classification:
Normal initially; classify as HEAVY if provider transport, fallback or core orchestration changes are required.

Known limitations to investigate:
- The architecture review records that the OpenCode path passes the prompt on the command line with a 28,000-character cap. Static knowledge files alone measure about 27,600 characters for jungle and 30,400 for mid before live game data, so these prompts are expected to exceed the limit. This is a code/size-based risk, not a claim that a live request has been reproduced.
- Provider selection is configuration-based: OpenCode is selected only when no Gemini key is saved. A failed Gemini request does not automatically fall back to OpenCode.
- Validate the current code path and actual CLI behavior before designing a fix. Preserve provider-independent prompt and output contracts.

[BACKLOG]
Improve champion-specific tactical reasoning.

Classification:
Refinement of existing champion logic (new champion-specific reasoning remains Priority 1); HEAVY when it involves complex tactical algorithms or matchup reasoning.

[BACKLOG]
Improve knowledge freshness and patch maintenance.

---

[BUG]
The live overlay's normal advice renderer imposed a 400-character hard cap, and the compact-strip preset hid overflow with an ellipsis. The default coaching text was 34px, making ordinary advice difficult to fit in the card.

[FIX]
Round 2 overlay readability correction: remove normal-mode hard truncation, retain strict-privacy name/tag scrubbing and its 120-character cap, add a persistent independent advice-font-size preference (14–30px, default 19px), allow long advice to scroll inside a bounded card, and visually separate objective timers from advice.

Status: overlay code and regression tests are on the Round 2 branch. All four CI jobs passed in final Round 2 run 53070414095. Real Windows/WebView2 and in-game layout verification still required.

[FIX]
Add explicit Dismiss and Next controls for the active dashboard advice. Dismiss suppresses the current and older advice until a newer recommendation arrives; Next skips only the selected item and requests the next eligible action. The shared /api/action selector remains authoritative; normal overlay click-through behavior is unchanged.

Status: implementation and regression tests are on the Round 2 branch; action-selection and UI tests passed in CI run 53070076683. Physical dashboard/overlay usability still requires user acceptance.

[BUG]
After the UI restyle was merged into Round 2 (`f15ea53`), a review found these defects:
- The overlay ALT line had no age, session, worker-status or death check, so old advice could look current.
- Long advice or a death report pushed the clock card off the top of the default 500x310 overlay.
- Objectives were merged into the clock card, although ARCHITECTURE.md documents three cards. In Round 2 the three cards also shared one storage key, so they were never really independent.
- Edit mode hid the coaching card outside a game, and its toolbar covered the lowest card.
- The Corner preset showed a 19px advice setting at 16.15px.
- The dashboard could show "Coach idle - not in a game" beside a live clock when the coach file still said OUT OF GAME. A pasted handoff called this a "02:48" regression; that origin is unverified, but the symptom was reproduced with mock data.
- Setup omitted the schema_error reason and described client_unreachable as "client reachable".

[FIX]
UI completion pass on the Round 2 branch:
- ALT and the local DO NOW fallback share one check: 90-second age, session, file status and worker status. ALT shows only with the coach action selected by /api/action, or through the existing fallback before a successful response. It is hidden during death reports.
- Clock, coaching and objective cards are separate and saved separately. Corner puts clock and objectives on one row; long text scrolls inside its own card.
- The advice-size slider is the real pixel size in every preset. Manual card scaling and an explicit URL scale still apply on top.
- Edit mode outside a game shows a labelled SAMPLE card. Hide-when-idle still applies when not editing.
- The dashboard says "Game is live, but the coach has not reported yet. Check AutoCoach." only for that contradiction, and includes any reported worker error.
- Pre-game Live is a compact status panel linking to Tactics and Build Plan. Setup shows the database reason, with local paths and key-like text removed.
- /tactics uses the dashboard palette; layout, IDs, API calls and the NOT PATCH VALIDATED label are unchanged.

Status: implemented locally and not committed. Local validation on 2027-01-01: 318 UI tests (6 skipped), 43 desktop tests and 3 matchup compiler tests passed; pack checks, overlay and index harnesses, PowerShell 5.1 parsing and git diff --check passed. Layouts were also rendered in headless Edge with mock data. CI has not run on these changes, and physical WebView2/in-game checks are pending.

Known limitation: the overlay is click-through during a game, so text that overflows a card cannot be scrolled there. Enlarge the overlay or reduce the advice size.

[BUG]
The user confirmed that Neeko's Pop Blossom (R) was used, but LeagueHelper still recommended casting it 10–15 seconds later. The documented Live Client Data API's active-player ability payload exposes ability rank/name/id, not cooldown remaining or a cast event. Do not infer R is ready or used from ability rank or CS/level. The coach must not issue an unconditional cast-now recommendation when readiness is unknown.

[FIX]
Add an explicit prompt guardrail: distinguish learned ability from cooldown readiness; only recommend an immediate cast when readiness is directly observed from an allowed source. Otherwise phrase the play conditionally or recommend a different action. Do not add an external ability-event feed or enemy cooldown tracking under the current architecture.

Status: prompt guardrail implemented on the Round 2 branch; it prevents unsupported immediate ultimate-cast instructions but does not track cooldowns. PowerShell parsing passed in CI run 53070414095; an in-game retest is still required.

## PRIORITY 3 - SUPPORTING AND OPTIONAL FEATURES

Objective:

Improve convenience without distracting from core coaching development.

[CHANGELOG]
PR #11 implemented adjustable overlay opacity, optional hide-when-idle, selectable layout presets and independent clock/coaching/objective card scaling. Unit and DOM-harness coverage was added; physical Windows/WebView2 verification remains pending.

[BACKLOG]
Further card spacing and visual refinement (defer to dedicated design review).

[CHANGELOG]
PR implementation for v1.0.4 adds a quiet startup update check (60 seconds after launch), six-hour periodic checks, 15-minute retries while League is running or game status is unknown, explicit approval before installation, and a final game-process check before handoff. The manual tray check remains available. Automated tests cover process detection and safe deferral; real installed-app update/relaunch/data-preservation testing remains pending.

[CHANGELOG]
An opt-in debugging run records selected desktop/overlay/updater events, lets the user mark acceptance checks Pass/Fail/Blocked, persists across app restarts, and exports a ZIP with desktop.log rotations. It excludes credentials, configuration, timeline DB, runtime snapshots and screenshots. The user must inspect the bundle before sharing because desktop.log includes child-process output.

[BUG]
v1.0.4 Windows desktop startup and native interaction failures were reproduced in the user's 2027-01-01 desktop.log:
- pystray rejected a verification submenu lambda with more than two positional arguments, aborting tray construction.
- The manually extracted onedir build could not load Python.Runtime.dll when Windows Mark-of-the-Web was present.
- Tray/hotkey/JavaScript bridge callbacks could call WinForms window methods from non-GUI threads, making overlay and Quit actions unreliable.
- The WinForms FormClosing handler inverted pywebview's cancellation result, vetoing explicit Quit and allowing a normal close to terminate the app.

[FIX]
Correct pystray callback arity, dispatch native WebView2 window operations to the owning WinForms UI thread, queue requests until the form is ready, correct FormClosing cancellation semantics, and clear Zone.Identifier only from the app's known bundled .NET runtime assemblies. Add Windows packaging coverage that simulates a marked DLL and forces Python.NET to load.

Status:
PR #15 merged as `be063980a44c3e0be65fadabf9558afb8d137879`; v1.0.5 published. Automated CI passed, including the Windows packaged WebView2 backend and simulated Mark-of-the-Web test. Physical tray, overlay, edit-mode and Quit behavior still require confirmation on a real Windows desktop before marking the fix [DONE].

[CHANGELOG]
PR #15 merged and v1.0.5 published on 2027-01-01. Main CI run 53058976152 and PR CI run 53058774287 passed; Windows release run 53058976127 published the installer and SHA256SUMS.txt. The Windows package test exercised the complete pystray menu, loaded the actual WebView2 backend, and simulated blocked runtime DLLs. Physical installed-app acceptance remains pending.

[BACKLOG]
Additional dashboard customization.

[BACKLOG]
Additional diagnostics and recovery controls.

[BACKLOG]
Optional Baron/objective replica improvements.

[BACKLOG]
Optional appearance and presentation improvements.

These features should not become dependencies of the coaching engine.

The optional objective replica can be disabled or ignored without affecting the core product.

## Release-readiness gates

[BACKLOG]
Review the current Riot third-party application policy and the licensing/provenance of any third-party champion-pack content before wider distribution. The README explicitly marks this review as pending; do not treat the current technical compliance design as a completed policy review.

---

# 3. Implementation and Verification Ledger

Use this table as the current status source. Update it whenever a PR changes one of these behaviors.

| Area | Implementation evidence | Automated evidence | Manual verification status |
|---|---|---|---|
| Desktop supervisor and child-process lifecycle | PR #5 | Windows packaging and frozen-server/AppData smoke coverage | Full installed lifecycle not recorded as verified |
| Tray icon and taskbar behavior | PR #5; tray thread and tool-window correction in PR #11 | Unit coverage for thread/style selection | Physical tray visibility and taskbar behavior pending |
| Overlay visibility and edit-mode recovery | PR #11 | Hotkey/state-transition tests | Actual Windows hotkey operation pending |
| Whole-window drag/resize and per-card move/scale | PR #7; usability recovery in PR #11 | Overlay unit/DOM harness tests | WebView2 drag/resize/card interaction and League click-through pending |
| Opacity, presets and hide-when-idle | PR #11 | Persisted-preference and idle-visibility DOM harness tests | Real WebView2 persistence and live-game/idle behavior pending |
| Installed-app updater | PR #6; automatic scheduling and game-safe deferral in this change | Version/checksum tests, process-detection tests and Windows packaging coverage | Real update notification, in-place handoff/relaunch and preservation of existing user data pending; debugging bundle can capture evidence |
| Opt-in Windows verification diagnostics | New desktop diagnostic run and tray result capture | ZIP privacy/exclusion, persistence and event-recording tests | Must be exercised on the installed Windows/WebView2 build; exported bundle and recorded results provide evidence |
| Tray callback validation and WebView2 UI-thread dispatch | PR #15 merged; v1.0.5 published | Callback-arity, UI-dispatch, FormClosing, hidden-window shutdown and simulated Mark-of-the-Web package tests passed in CI | Physical overlay show/hide, tray Quit and layout actions still require real Windows verification |
| Portable/source updater | Existing dashboard updater; clarified by PR #10 | Repository tests | Manual download/apply/rollback cycle not recorded as verified |
| Installer wizard branding | PR #9 | v1.0.3 Windows release build succeeded | Visual inspection of installed wizard not recorded here |
| v1.0.3 release | PR #12 | CI and Windows release workflow succeeded | User-side install/upgrade confirmation not recorded here |

## Advice missing in a live game (2027-01-01)

[BUG]
Evidence from the user's timeline.db, game_epoch.json and logs for the 08:50 game:
- The game clock stood at 0:00 for about 90 seconds. The server then created a second session ID for the same game, and both interfaces rejected five valid recommendations as belonging to another game.
- AutoCoach stopped reporting at game time 1:32 while the game ran to about 26:36. The desktop process had stopped logging 15 minutes earlier. Most likely explanation, not proven: AutoCoach blocked while writing to that hung process's output pipe.
- pywebview scanned the JavaScript bridge's public `application` attribute into the native window without end. In a live test a second launch waited 15.0 seconds for the app to respond; with the attribute private it took 0.3 seconds.
- Quit cancelled its own window close, leaving hidden LeagueHelper processes.

[FIX]
Session continuity rule, file-based child output, private bridge attributes, corrected close result, single-instance guard, tray-first startup, separate coach availability, full-display overlay with the grey window background removed. Verified by automated tests, real-browser pointer tests at 100% and 125% scale, and a live desktop run without League. Not yet verified over a real League game.

## Required Windows acceptance checklist

[BACKLOG]
Run and record one end-to-end verification on the installed v1.0.4 build. From the tray, choose Start Debugging Run, perform each check, record Pass/Fail/Blocked under Record Test Result, then choose Export Debug Bundle. Inspect the ZIP before sharing. The bundle records OS/app versions and event timestamps; do not mark a behavior complete from CI or event logs alone.

- Launch from Start Menu; confirm dashboard, backend and AutoCoach start as expected.
- Confirm tray icon appears (including Windows overflow) and tray actions work.
- Confirm the native overlay does not create an unwanted taskbar button.
- Use Ctrl+Shift+F10 to show/hide; use Ctrl+Shift+F11 to enter/exit edit mode.
- Move every card independently to all parts of the screen; resize with edges and corners; restart and confirm each keeps its position and size. Repeat at 125% or 150% Windows scaling and, if available, on a second display.
- Start LeagueHelper twice; confirm the second launch only brings the dashboard forward.
- Choose Quit; confirm in Task Manager that no LeagueHelper process remains.
- Start the app before the loading screen; confirm advice appears on the dashboard and overlay for the whole game.
- Outside a game, enter edit mode and confirm the SAMPLE advice card appears, then disappears after Done.
- In a live game, confirm long advice and a death report keep the clock visible, and that ALT disappears during the death report and when advice expires.
- Stop AutoCoach during a live game and confirm the dashboard reports that the coach has not reported.
- Select Done; confirm normal click-through over League and no input is intercepted.
- Change opacity and layout preset; restart and confirm preferences persist.
- Test hide-when-idle outside a game and visibility during a live game.
- Run the tray updater against a newer test/release build when available; confirm checksum validation, shutdown/relaunch and preservation of Gemini key, build intent, history and overlay preferences.
- Record pass/fail/blocked for every item and link the evidence.

## Historical PR and release ledger

[CHANGELOG]
PR #5 - Unified Windows desktop app; merged `a78a3aa`.

[CHANGELOG]
PR #6 - Installed desktop tray updater; merged `eb46840`.

[CHANGELOG]
PR #7 - Branding and initial persistent overlay editor; merged `6aeeda4`.

[CHANGELOG]
PR #8 - Permanent AI engineering rules and architecture/contract/decision/roadmap baselines; merged `b107d35`.

[CHANGELOG]
PR #9 - Branded Windows installer wizard; merged `08e3a39`.

[CHANGELOG]
PR #10 - Correct installed-vs-portable updater documentation and dashboard guidance; merged `06c64d6`.

[CHANGELOG]
PR #11 - Overlay recovery and editor usability corrections; merged `3402f91`.

[CHANGELOG]
PR #12 - v1.0.3 release version bump; merged `9fa2d66`.

---

# 4. Merged Implementation History

## Desktop application

[CHANGELOG]
PR #5 - Unified Windows desktop application, process supervision, automatic backend startup, AutoCoach lifecycle management, initial system tray and overlay foundation. Automated Windows packaging and frozen-server/AppData smoke coverage were added. Native tray and in-game overlay behavior were not established by CI.

[CHANGELOG]
PR #11 - Tray message-loop thread, taskbar tool-window styling, recovery shortcuts and overlay editing recovery. Automated tests cover selected state/style behavior; physical Windows verification remains pending.

## Updates

[CHANGELOG]
PR #6 - Implemented the installed-app tray updater: stable-release lookup, SHA-256 verification, installer handoff, silent upgrade and relaunch. Automated tests and packaging coverage exist; a real installed-app update with existing user data still requires manual verification.

[CHANGELOG]
PR #10 - Corrected README and dashboard guidance: installed desktop builds update through the tray; portable/source builds use Dashboard → Setup. Automatic startup/idle checks are not implemented.

[CHANGELOG]
The Windows release workflow publishes versioned installers and SHA256SUMS.txt.

## Branding and overlay

[CHANGELOG]
PR #7 - Custom navy, gold and teal application branding and the first persistent overlay editor. The PR's own validation note explicitly left actual League click-through and mouse interaction for a physical Windows game test; later user testing exposed usability gaps addressed by PR #11.

[CHANGELOG]
PR #9 - Branded Inno Setup wizard artwork generated during the Windows build.

[CHANGELOG]
PR #11 - Explicit MOVE OVERLAY drag region, whole-window resize, per-card movement/scaling, visible Done action, opacity, layout presets, hide-when-idle and recovery shortcuts. Physical Windows/WebView2 verification is still outstanding.

## Releases

[CHANGELOG]
LeagueHelper v1.0.2 published with PR #7. Historical release; it contained the first overlay editor, whose physical Windows behavior was not fully verified.

[CHANGELOG]
LeagueHelper v1.0.3 published with PR #10 updater guidance and PR #11 overlay recovery/usability work. Installer and SHA256SUMS.txt are available from:
https://github.com/leaguebuilderguy/LeagueHelper/releases/tag/v1.0.3

Release publication and successful packaging do not establish that the user's in-place upgrade or native overlay behavior has been manually verified.

---

# 4. Current Development Focus

The next major development phase is coaching intelligence.

Do not reopen implemented infrastructure without a demonstrated defect or meaningful benefit. Keep outstanding physical verification visible; do not confuse it with new feature development.

Recommended immediate direction:

1. Understand the current intelligence pipeline in depth.
2. Identify the highest-value improvements that do not require premature architectural changes.
3. Improve meaningful recommendations and game-winning decision quality.
4. Build a reliable evaluation foundation before modifying fragile detectors.
5. Schedule the four Priority 2 HEAVY TASKS through the formal research and validation process.

---

# 5. HEAVY TASK Tracking Template

Use this template for every HEAVY TASK.

## [HEAVY TASK] Task title

Priority:
Priority 1 / Priority 2 / Priority 3

Status:
Proposed / Research / Prerequisites / Design / Implementation / Validation / Completed

### A. Desired outcome

What should the final product actually do?

What user-facing problem are we solving?

### B. Current implementation

Relevant files:

Relevant functions:

Current behavior:

Existing dependencies:

Affected contracts:

### C. Prerequisites

What information, datasets, tests or tools are required before implementation?

What is currently missing?

### D. Research

Research the relevant technical and game-domain concepts.

Record:
- Official sources.
- Existing implementations.
- Relevant repositories.
- Alternative approaches.
- Potential failure modes.
- Evidence quality.

### E. Independent AI/tool review

Consult Claude or another suitable AI/tool when useful.

Ask for independent:
- Architecture critique.
- Alternative designs.
- Risk analysis.
- Edge cases.
- Implementation suggestions.

Do not blindly accept AI-generated research.

Verify material claims against actual evidence.

### F. Proposed design

Explain:
- Recommended approach.
- Alternatives considered.
- Why the preferred approach wins.
- Files that need modification.
- Expected dependencies.
- Risks.
- Backward compatibility.
- Failure handling.

### G. Acceptance criteria

Define how success will be measured.

Avoid vague criteria such as "better intelligence."

### H. Implementation iterations

Iteration 1:
Minimal implementation and initial tests.

Iteration 2:
Edge cases, corrections and regression tests.

Iteration 3:
Further refinement and independent review.

Additional iterations:
As required by the actual complexity.

### I. Validation

- Unit tests.
- Historical game examples.
- Controlled simulations where useful.
- Real-game validation.
- Performance and latency checks.
- Contract compatibility.
- Regression checks.

### J. Final result

What changed?

What was validated?

What remains uncertain?

Which PR contains the work?

What should happen next?

---

# 6. Permanent Guardrails

[GUARDRAIL]
Coaching quality outranks cosmetic features.

[GUARDRAIL]
Research before complex implementation.

[GUARDRAIL]
Preserve existing data and API contracts.

[GUARDRAIL]
Use observed game information only.

[GUARDRAIL]
Distinguish observations, calculations, predictions and unknown information.

[DONT]
Enemy cooldown tracking.

[DONT]
Screen, pixel, minimap or ward detection.

[DONT]
Ability-chatter feature.

[DONT]
Gameplay automation.

[DONT]
Unjustified architectural rewrites.

[DONT]
Blindly changing thresholds or priority values without evidence.

---

# 7. Development History

Use this section to record major milestones.

Format:

## YYYY-MM-DD - Milestone

[CHANGELOG]

Summary:

Implementation:

Tests:

PR:

Release:

Important decisions:

Follow-up:

---

# 8. New Note Template

## [TAG] Title

Date:

Priority:

Classification:

Status:

Description:

Why it matters:

Current behavior:

Proposed behavior:

Relevant files:

Dependencies:

Research:

Risks:

Acceptance criteria:

Next action:

Related PR:

Related decisions: