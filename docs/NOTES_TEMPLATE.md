# LeagueHelper Development Notes

Last updated: 2026-12-31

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
Completed and validated functionality.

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

### [HEAVY TASK] 1. Tune detector thresholds using actual games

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

### Other Priority 2 tasks

[BACKLOG]
Expand champion and matchup knowledge.

Classification:
Normal initially; potentially HEAVY depending on complexity and research requirements.

[BACKLOG]
Improve Gemini/OpenCode provider reliability and selection.

Classification:
Normal initially; potentially HEAVY if core orchestration changes are required.

[BACKLOG]
Improve champion-specific tactical reasoning.

Classification:
Refinement of existing champion logic (new champion-specific reasoning remains Priority 1); HEAVY when it involves complex tactical algorithms or matchup reasoning.

[BACKLOG]
Improve knowledge freshness and patch maintenance.

---

## PRIORITY 3 - SUPPORTING AND OPTIONAL FEATURES

Objective:

Improve convenience without distracting from core coaching development.

[DONE]
Adjustable overlay opacity.

[DONE]
Optional overlay hiding when no game is running.

[DONE]
User-selectable overlay layout presets.

[DONE]
Independent resizing/scaling of clock, coaching and objective cards.

[BACKLOG]
Further card spacing and visual refinement (defer to dedicated design review).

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

---

# 3. Completed Development

## Desktop application

[DONE]
PR #5 - Unified Windows desktop application.

[DONE]
Process supervision and lifecycle management.

[DONE]
Automatic Python backend startup.

[DONE]
AutoCoach process management.

[DONE]
System tray integration.

## Updates

[DONE]
PR #6 - One-click in-app Windows updates.

[DONE]
GitHub stable-release checking.

[DONE]
Installer SHA-256 verification.

[DONE]
Silent upgrade and application restart.

[DONE]
Preservation of user configuration.

[DONE]
Automated Windows release workflow.

## Branding and overlay

[DONE]
PR #7 - Custom navy, gold and teal branding.

[DONE]
Application, installer, taskbar and tray icon.

[DONE]
Installer wizard artwork using the shared LeagueHelper emblem and navy/gold/teal identity.

[DONE]
Whole-overlay dragging.

[DONE]
Independent clock, coaching and objective card movement.

[DONE]
Overlay resizing.

[DONE]
Persistent positions and sizes.

[DONE]
Reset layout.

[DONE]
Temporary interactive editing mode.

[DONE]
Restoration of normal click-through behavior.

## Release

[DONE]
LeagueHelper v1.0.2 published.

[DONE]
Windows installer generated.

[DONE]
User-side installation and initial verification checklist completed.

Release:
https://github.com/leaguebuilderguy/LeagueHelper/releases/tag/v1.0.2

---

# 4. Current Development Focus

The next major development phase is coaching intelligence.

Do not reopen completed infrastructure without a demonstrated reason.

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