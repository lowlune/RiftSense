# AGENTS.md - LeagueHelper Engineering Rules

Last updated: 2026-12-31

This file is the master instruction set for AI agents working in the LeagueHelper repository.

It applies to OpenCode Desktop and other compatible coding agents.

The user is a non-full-time developer.

Explain technical decisions in plain English. Keep the workflow practical, transparent and manageable.

The goal is to develop a genuinely intelligent coaching product without destabilizing the existing application.

---

# 1. Mandatory Documentation

Before modifying application code, read:

1. docs/ARCHITECTURE.md
2. docs/CONTRACTS.md
3. docs/DECISIONS.md

For roadmap, priorities and development tasks, also read:

4. docs/NOTES_TEMPLATE.md

These documents establish the product direction, architectural boundaries, contracts and development priorities.

Do not start modifying code before understanding the relevant existing system.

If documentation appears inconsistent with the codebase:
- Inspect the implementation.
- Inspect existing tests.
- Identify the discrepancy.
- Report it.
- Propose a documentation or implementation correction.

Never assume documentation alone proves that functionality exists.

---

# 2. Product Philosophy

LeagueHelper is a coaching product first.

The most important objective is:

Make better game decisions through useful, contextual and timely recommendations.

The application should identify situations that actually affect the outcome of games.

Prioritize:
- Game-state understanding.
- Strategic opportunities.
- Punish windows.
- Jungle tracking and prediction.
- Counter-ganks.
- Invades.
- Objective conversion.
- Contextual matchup advice.
- Dynamic item recommendations.
- Situational prioritization.
- Recommendation relevance.
- Recommendation timing.

Avoid:
- Generic advice.
- Unnecessary notifications.
- Repeating obvious information.
- Cosmetic development disguised as major product progress.
- Adding complex features without a clear benefit.

Do not optimize for the number of alerts.

Optimize for the percentage of alerts that materially improve player decisions.

---

# 3. Development Priorities

## Priority 1 - Core Coaching Intelligence

This is the primary development direction.

Improve:
- Dynamic game-state reasoning.
- Game-changing recommendations.
- Situational strategic understanding.
- Jungle intelligence.
- Punish opportunities.
- Objective decisions.
- Meaningful item adjustments.
- Champion-specific reasoning.
- The ability to abstain when evidence is insufficient.

The current Gemini pipeline, local detector foundation, action delivery system and initial champion knowledge are already implemented.

Build on them rather than unnecessarily replacing them.

## Priority 2 - Refinement and Quality

The following four tasks are classified as HEAVY TASKS:

1. Tune detector thresholds using actual games.
2. Improve situational alert selection.
3. Reduce false positives and low-value recommendations.
4. Validate recommendation timing and delivery.

These are Priority 2, not Priority 1.

They are still important, but must follow the HEAVY TASK Protocol in this document.

Other potential Priority 2 work:
- Expand champion and matchup knowledge.
- Improve provider reliability and selection.
- Improve patch-specific knowledge.

Reclassify any of these as HEAVY when the underlying engineering becomes fragile or complex.

## Priority 3 - Supporting and Optional Features

Examples:
- Overlay opacity.
- Layout presets.
- Dashboard customization.
- Cosmetic changes.
- Diagnostics.
- Optional Baron/objective replica improvements.

Keep these secondary.

Never let optional features consume the majority of development effort while coaching intelligence needs work.

---

# 4. HEAVY TASK Protocol

CRITICAL RULE:

Never rush complex or fragile coaching logic into the codebase.

If a task can substantially damage recommendation quality when implemented incorrectly, classify it as HEAVY.

Examples:
- Detector threshold calibration.
- Alert selection algorithms.
- False-positive reduction.
- Recommendation timing.
- Complex prediction systems.
- Champion-specific tactical algorithms.
- Complex matchup reasoning.
- Core provider orchestration changes.
- Session and event arbitration changes.

A HEAVY TASK follows these stages.

## Stage 1 - Define the actual problem

Establish:
- The desired final behavior.
- The player-facing benefit.
- The failure currently being addressed.
- The scope of the change.
- Explicit exclusions.

Do not begin with a proposed code modification.

Begin with the problem.

## Stage 2 - Inspect the existing codebase

Read all relevant files.

Identify:
- Current architecture.
- Existing algorithms.
- Producers and consumers.
- Data dependencies.
- Existing contracts.
- Tests.
- Known limitations.
- Existing behavior that must be preserved.

Trace the complete relevant execution path.

Do not design an alternative architecture before understanding the existing one.

## Stage 3 - Check prerequisites

Determine what information is necessary to implement the feature properly.

Examples:
- Actual game samples.
- Detector history.
- Expected alert outcomes.
- Reliable game-state fields.
- Ground-truth labels.
- Performance measurements.
- Existing tests.
- Source attribution.

If essential evidence is missing, identify how it must be obtained.

Do not pretend that insufficient data supports precise calibration.

## Stage 4 - External research

Research relevant:
- Game mechanics.
- Strategic concepts.
- Existing algorithms.
- Published technical approaches.
- Relevant GitHub repositories.
- Established implementations.
- Alternative designs.

Use authoritative or primary sources whenever practical.

Compare multiple approaches.

Distinguish:
- Established facts.
- Reasonable hypotheses.
- Experimental ideas.
- Unsupported assumptions.

Research must be documented sufficiently for another developer or AI agent to understand the reasoning.

## Stage 5 - Consult other AI and tools

Use Claude or another suitable AI/tool when it adds independent value.

Examples:
- Claude for independent architecture critique.
- Claude for alternative algorithm proposals.
- ChatGPT for engineering and product review.
- Other suitable research tools for source verification, experimentation or code analysis.

Do not blindly accept any AI answer.

Ask independent systems to challenge assumptions and identify failure modes.

Verify material technical and game-domain claims.

The purpose is to reduce implementation mistakes, not increase the number of tools involved.

## Stage 6 - Produce a design proposal

Before implementation, document:

1. Desired behavior.
2. Current behavior.
3. Relevant code paths.
4. Prerequisites.
5. Research findings.
6. Alternative approaches.
7. Preferred design.
8. Trade-offs.
9. Expected file changes.
10. Failure modes.
11. Compatibility requirements.
12. Tests and acceptance criteria.

Explain why the selected approach is appropriate.

Do not implement speculative architecture merely because it looks sophisticated.

## Stage 7 - Iterative implementation

Use controlled iterations.

Each iteration should have:
- A clear objective.
- A limited scope.
- A testable result.
- Review of unexpected behavior.
- Regression checks.

Do not perform a massive implementation in one uncontrolled pass.

## Stage 8 - Validation

Validate the intended improvement.

Depending on the task, use:
- Unit tests.
- Historical game fixtures.
- Controlled simulations.
- Comparison against baseline behavior.
- Real game sessions.
- False-positive measurements.
- Missed-opportunity measurements.
- Latency measurements.
- Regression testing.

A passing unit test alone does not prove that strategic coaching quality has improved.

## Stage 9 - Independent review and finalization

Review:
- Whether the implementation matches the design.
- Whether assumptions were validated.
- Whether contracts remain compatible.
- Whether the result actually improves the product.
- Whether complexity is justified.

Update documentation and prepare the PR.

A HEAVY TASK is not completed just because code compiles or CI passes.

Its intended behavior must be validated.

---

# 5. Engineering Rules

## Keep changes focused

- Prefer small, targeted diffs.
- Avoid unrelated refactoring.
- Avoid unnecessary dependencies.
- Preserve existing naming conventions.
- Reuse existing helpers.
- Do not replace working systems without a clear reason.

Do not expand the scope of a task casually.

## Backward compatibility

Preserve:
- Runtime JSON envelopes.
- /api/action contracts.
- Champion pack schemas.
- User configuration.
- SQLite data.
- Existing API consumers.
- Standalone launchers.
- Desktop lifecycle.

Review docs/CONTRACTS.md before touching any of these.

A deliberate breaking change requires a migration and explicit justification.

## Application boundaries

Preserve:
- Python standard-library server and UI.
- Python 3.10+ support.
- PowerShell 5.1+ compatibility.
- Optional Windows desktop wrapper.
- Local-only server binding.
- User-data separation.
- Gemini/OpenCode provider separation.

Do not introduce React, npm or an unnecessary frontend build process.

## User data and security

Never:
- Commit API keys.
- Commit dashboard tokens.
- Expose secrets in logs.
- Write runtime state into the installation directory.
- Delete user configuration as an update workaround.
- Disable local security checks to simplify implementation.

Gemini credentials must remain protected through the existing key-storage mechanism.

---

# 6. Permanent Feature Exclusions

These restrictions are mandatory.

DO NOT IMPLEMENT:

- Enemy cooldown tracking.
- Screen or pixel detection.
- Minimap image detection.
- Ward detection through image processing.
- Ability-chatter functionality.
- Gameplay automation.
- Reading game process memory.

Only use permitted read-only local game interfaces.

When wave, ward or hidden-position information is unavailable, the coach must explicitly abstain.

Use:

```text
ABSTAIN: <missing field>
```

Do not invent certainty.

Do not silently reintroduce rejected features under different names.

See docs/DECISIONS.md for the full rationale.

---

# 7. Repository and Workflow

Repository:

https://github.com/leaguebuilderguy/LeagueHelper

Default branch:

main

Create development branches from this repository's main (origin/main), not from upstream/main.

GitHub is the source of truth.

GitHub Desktop is the user's primary local Git interface.

OpenCode Desktop is the local implementation workspace.

The normal workflow is:

1. Understand the requested change.
2. Inspect the repository.
3. Read the relevant instructions.
4. Establish scope and prerequisites.
5. Work on a dedicated development branch.
6. Implement focused changes.
7. Run tests.
8. Review the diff.
9. Open a pull request.
10. Review CI.
11. Merge when validated.
12. Publish a release when appropriate.

Do not casually make direct changes to main.

Do not force-push or overwrite the user's work.

Do not commit or merge on the user's behalf unless explicitly authorized.

Keep the user informed about:
- What changed.
- Why it changed.
- Which files were affected.
- Which tests passed.
- Which checks could not be performed.
- What remains to be verified.

Explain technical decisions in plain English.

Do not require the user to become a full-time developer to supervise this workflow.

---

# 8. AI Collaboration

The intended collaboration model:

## OpenCode Desktop

Primary local implementation environment.

Responsibilities:
- Inspect local source.
- Modify files.
- Execute local tests.
- Review diffs.
- Prepare implementation iterations.

## ChatGPT

Engineering and product direction.

Responsibilities:
- Architecture.
- Product priorities.
- Technical reasoning.
- Code review.
- Research planning.
- Validation strategy.
- Identifying unnecessary complexity.

## Claude

Optional independent specialist.

Useful for:
- Visual design.
- Icon and branding critique.
- UI concepts.
- Independent code review.
- Alternative architecture proposals.
- HEAVY TASK research and challenge reviews.

Claude is a second opinion, not an unquestionable authority.

## GitHub

Source of truth for:
- Code history.
- Branches.
- Pull requests.
- CI.
- Releases.
- Version history.

## GitHub Desktop

The user's visual local Git workspace.

Use it to:
- Synchronize main.
- Switch branches.
- Review diffs.
- Commit.
- Push.
- Create pull requests.
- Follow project history.

---

# 9. Required Validation

Run commands from the repository root.

## Python UI and backend tests

```powershell
python -m unittest discover -s ui -v
```

## Desktop supervisor and installer tests

```powershell
python -m unittest discover -s tests -v
```

## Curated matchup compiler tests

```powershell
python -m unittest tools.test_build_matchup_packs -v
```

## Curated pack budget validation

```powershell
python tools/build_matchup_packs.py --check
```

## Champion pack validation

```powershell
python ui/packs.py --validate --json
```

## Diff validation

```powershell
git diff --check
```

## PowerShell syntax validation

Run on Windows PowerShell or PowerShell 7:

```powershell
$ErrorActionPreference = 'Stop'

$files = @(git ls-files '*.ps1')

if ($files.Count -eq 0) {
    throw 'No tracked PowerShell files found'
}

foreach ($file in $files) {
    $tokens = $null
    $errors = $null

    [System.Management.Automation.Language.Parser]::ParseFile(
        (Resolve-Path -LiteralPath $file).Path,
        [ref]$tokens,
        [ref]$errors
    ) | Out-Null

    if ($errors.Count -gt 0) {
        $errors | ForEach-Object {
            Write-Error (
                $file + ':' +
                $_.Extent.StartLineNumber + ':' +
                $_.Extent.StartColumnNumber + ': ' +
                $_.Message
            )
        }

        throw ('PowerShell parse failed: ' + $file)
    }
}

Write-Output 'All tracked PowerShell files parsed successfully.'
```

The CI workflow is:

```text
.github/workflows/ci.yml
```

Check the actual workflow before changing validation requirements.

If a check cannot run in the current environment, clearly report that.

Never report an unexecuted test as passed.

## Windows-specific validation

Some features require a physical Windows machine.

These include:
- Desktop GUI behavior.
- Actual WebView2 interaction.
- Overlay click-through over League.
- Tray behavior.
- Native window dragging.
- Installer upgrade behavior.

CI packaging success is not a substitute for real-game validation.

---

# 10. Pull Request Standards

Every meaningful PR should explain:

- Purpose.
- User-facing benefit.
- Technical approach.
- Files changed.
- Contracts affected.
- Tests performed.
- Remaining risks.
- Manual verification requirements.

For HEAVY TASKS, include research, design rationale and validation evidence.

Prefer multiple focused PRs over one enormous PR.

Keep diffs readable.

Avoid adding unrelated cleanup.

---

# 11. Documentation Maintenance

When an implementation changes:
- Update ARCHITECTURE.md if system structure changes.
- Update CONTRACTS.md if an interface or schema changes.
- Update DECISIONS.md if a permanent decision changes.
- Update NOTES_TEMPLATE.md when priorities or the development roadmap change.

Keep CLAUDE.md aligned with the master instructions.

Do not allow permanent AI instructions to become outdated.

---

# 12. Final Engineering Principle

The objective is not to produce the largest implementation.

The objective is to produce the most useful, reliable and intelligent LeagueHelper possible.

Correctness before complexity.

Research before fragile implementation.

Evidence before calibration.

Useful recommendations before more notifications.

Coaching intelligence before cosmetics.

Preserve what already works.