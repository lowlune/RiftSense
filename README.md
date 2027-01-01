# LeagueHelper

A local League of Legends coaching dashboard. It reads Riot's official Live Client Data API on your own machine and renders a compact dashboard: coach readout, death reports, objective timers, gold, matchup bars and your build path. AutoCoach sends coaching prompts directly to Gemini when you connect a key in Dashboard → Setup. The dashboard and credential storage stay local; OpenCode remains an optional fallback provider.

## Download & install

- **Latest release:** <https://github.com/leaguebuilderguy/LeagueHelper/releases/latest>
- **Portable ZIP:** download `LeagueHelper-win-x64.zip`, extract it anywhere, then run `Start-Ui.cmd` (dashboard) and `Start-AutoCoach.cmd` (coaching loop). Nothing is installed system-wide.
- **One-liner (PowerShell 5.1+, no admin):**

  ```powershell
  irm https://github.com/leaguebuilderguy/LeagueHelper/releases/latest/download/install.ps1 | iex
  ```

  > **Security warning:** piping a remote script into `iex` executes whatever the server returns, so only do this if you trust the source. Prefer downloading [`install.ps1`](https://github.com/leaguebuilderguy/LeagueHelper/releases/latest/download/install.ps1), reading it, then running it. Releases also publish `SHA256SUMS.txt` and a build-provenance attestation you can check with `gh attestation verify LeagueHelper-win-x64.zip --repo leaguebuilderguy/LeagueHelper`. The installer itself only downloads the release ZIP, verifies its SHA-256 against GitHub's asset digest (or `SHA256SUMS.txt`), and extracts it to `%LOCALAPPDATA%\LeagueHelper` (override with `-InstallDir`). It preserves an existing `build_intent.txt`.
- **Scoop:**

  ```powershell
  scoop install https://raw.githubusercontent.com/leaguebuilderguy/LeagueHelper/main/packaging/scoop/leaguehelper.json
  ```

  Install by manifest URL for now; a dedicated `leaguebuilderguy/scoop-bucket` repository (so `scoop bucket add leaguebuilderguy ...`) is planned. The manifest auto-updates from GitHub releases.

## Desktop overlay controls

The Windows desktop app starts the transparent overlay hidden. Use the LeagueHelper tray icon or these recovery shortcuts:

- **Ctrl+Shift+F10:** show/hide the overlay.
- **Ctrl+Shift+F11:** enter/exit overlay edit mode.

The overlay covers one whole display (any resolution, including 2560x1440 and larger). In edit mode, drag any card to move it anywhere on the screen, and drag any of its edges or corners to resize it. Advice text has its own size control (14-30px). **Next display** moves the overlay to another monitor. The editor also exposes opacity, layout presets and optional hiding outside a live game. Select **Done** to restore normal click-through behavior.

## Debug mode

Test builds log verbosely and show troubleshooting details by default. Everything stays on this computer. To turn it off, create `%LOCALAPPDATA%\LeagueHelper\debug.json` containing `{"debug": false}` (or set `LEAGUEHELPER_DEBUG=0`) and restart LeagueHelper. For public builds, set `DEFAULT_DEBUG = False` in `ui/debugmode.py` and `$script:debugLog = $false` in `AutoCoach.ps1`.

Logs are in `%LOCALAPPDATA%\LeagueHelper\logs`: `desktop.log`, `server.log`, `autocoach.log` and `hang.log`.

## Updates

LeagueHelper has two update paths, depending on how it was installed:

- **Installed Windows desktop app (EXE/installer):** the app checks for updates shortly after startup and then periodically (about every six hours). It checks GitHub's latest stable Release, downloads the matching Inno Setup installer, verifies its GitHub SHA-256 digest, and asks before installing. It never installs silently. Checks and installation are deferred while `League of Legends.exe` is running; if Windows cannot confirm the game is closed, the app waits and retries. You can also use the tray menu → **Check for Updates**. A detached helper waits for LeagueHelper to exit, runs the installer silently, and relaunches the app. User settings and data in `%LOCALAPPDATA%\\LeagueHelper` are preserved.
- **Windows acceptance diagnostics:** use the tray menu → **Start Debugging Run**, exercise the checklist, record results under **Record Test Result**, then choose **Export Debug Bundle**. The ZIP is saved in `%LOCALAPPDATA%\\LeagueHelper\\logs`; inspect it before sharing. It includes the run event log and desktop/updater logs, which may contain game-context details.
- **Portable/source build:** use the updater controls in Dashboard → Setup. The dashboard checks GitHub Releases, downloads and verifies the ZIP, then applies it between matches with a helper that backs up replaced files and rolls back on failure. Updates are not downloaded or applied while a game is live.
- **Manual desktop recovery:** if the tray updater is unavailable, download and run the latest `LeagueHelper-Setup-x.y.z.exe` over the existing installation. Do not delete `%LOCALAPPDATA%\\LeagueHelper`.
- **Portable manual update:** re-run `install.ps1` (it preserves `build_intent.txt`) or download the latest ZIP over your existing folder. Runtime state (`build_intent.txt`, `ui/data/`, `coach_latest.*`, downloaded `champion.json`/`items.json`) is not part of the app payload and is not overwritten by updates.
- **Installed with Scoop?** Use the package manager instead: `scoop update leaguehelper`.

## What it does

- **Live coach readout every 60 seconds** - threat model, buy-now / buy-next / trap with reasons, objective plan with timers, what to avoid, where to ward, and a single `DO NOW` call.
- **Death reports** - detected by the polling loop (nominal ~5 s, longer when the client or provider is slow), shown as a pending card that fills in with WHY / NOW / NEXT / DO NOW.
- **Estimated provider cost meter** - best-effort estimate of what the coaching has cost in the current game. It is derived from opencode session records, not an exact bill, and can include unrelated sessions.
- **Matchup bars** - item-gold comparison against each direct lane opponent.
- **Build tracker** - per-champion plans rendered as item icons (owned / next / future), auto-detected from your live inventory.
- **Extras** - champ select helper (`Get-DraftData.ps1`) and profile/pool/match-history reader (`Get-MyProfile.ps1`).

## Architecture

- `AutoCoach.ps1` - PowerShell loop that polls the Live Client Data API, detects your deaths, and sends the game-state prompt directly to Gemini when a key is connected; OpenCode is the optional fallback.
- `agent/lol-coach.md` - the coach agent (system prompt, output format, patch-scoped timers/numbers).
- `Get-LiveGame.ps1` - compact game-state formatter (players, items, gold, timers, events).
- `ui/server.py` + `ui/index.html` - small stdlib-only Python server + dashboard (no build step, no npm).
- `build_intent.txt` - per-champion build plans (`PLAN[Warwick]: ...`). AutoCoach matches `PLAN[Champion]` and `PLAN[default]`; the UI parser also tolerates a legacy bare `PLAN: ...` default line, but the PowerShell path does not - keep using the bracketed form for parity.
- `knowledge/nunu-modern.md` - the Nunu reference dossier. **Reference only: nothing in the live path loads this file** (see Setup).

## What leaves your machine

LeagueHelper itself is local: the dashboard binds to `127.0.0.1`, there are no accounts, and **this repository adds no telemetry of its own**.

Coaching is optional and provider-based. When `AutoCoach.ps1` runs, it sends the following prompt content to the selected model provider (Gemini directly when connected, otherwise OpenCode). The provider handles it under its own hosting, retention, and billing terms, which this repository does not control. The Gemini API key is stored locally using Windows DPAPI and is never returned by the dashboard API:

- The live game state formatted by `Get-LiveGame.ps1`: game clock and mode; for you and every player - champion, team, position, level, K/D/A, CS, items and summed item gold (plus current gold, ability ranks and keystone for you); objective timers; and the last eight events with the player names involved.
- The pre-death history window attached to death reports: the last few observed snapshots (gold, level, K/D/A, CS and item deltas) and recent event lines for the player who died. This is recorded state, not hidden information, but it is sent to the provider.
- The build-intent block read from `build_intent.txt`.
- The champion-pack block when a reviewed pack exists for your champion and role: a section-budgeted subset of `knowledge/packs/*.json` (patch-scoped mechanics, decision rules, counters, item notes, derived math, heuristics, statistics and abstention conditions). The content manifest records the pack id/version and the bytes actually injected.
- The previous coach readout (`coach_latest.txt`), so the model can build on it.
- The coach agent instructions from `agent/lol-coach.md`.

Nothing else from this repository is sent. If you do not want provider-bound prompts, do not run `AutoCoach.ps1`; the dashboard and local data collection still work (the coach and death panels stay empty). This version has no deterministic local-model mode.

The provider cost meter is an **estimate**: it reads OpenCode session records only, can include unrelated sessions, and does not report direct Gemini API usage. It is not an exact bill.

## Data retention

Everything LeagueHelper stores is local and has no automatic expiry - delete the files to clear it:

- `ui/data/` - the timeline SQLite database (games, events, advice, inferences, plan history). Kept until you delete the file; back it up or remove it yourself.
- `build_intent.txt.bak` - the previous version of your plan, written before each editor save. Add `build_intent.txt` and its `.bak` to any private backup you keep.
- `coach_latest.txt` / `coach_latest.json`, `death_latest.txt` / `death_latest.json`, `game_epoch.json` - runtime files overwritten as the coach runs.
- Provider-side prompt retention is governed by the provider you configured, not by this repository.

`.gitignore` excludes all of the runtime files above, `ui/data/`, downloaded `champion.json`/`items.json`, the plan backup `build_intent.txt.bak`, and the local write token `dashboard_token.txt`, so they are not committed by accident.

## Requirements

- Windows, League of Legends (the game must be running for data)
- A Gemini API key entered in Dashboard → Setup (recommended), or [OpenCode](https://opencode.ai) configured as a fallback provider
- Python 3.10+ (standard library only)
- PowerShell 5.1+ (uses `curl.exe`, present on Windows 10+)

### Compatibility matrix

Actual execution on Windows, with the currently installed opencode, and in each browser is **unverified in this repository** - this table records the declared intent, not tested support. Run the preflight (dashboard, `/api/health`, and one coach tick) on your machine before relying on a row.

| Component | Intended target | Status |
|---|---|---|
| OS | Windows 10/11 | Declared; Linux/macOS unsupported (PowerShell collectors use `curl.exe`, `taskkill.exe`, `$env:TEMP`) |
| PowerShell | 5.1+ | Declared; 7.x untested |
| Gemini API | `gemini-3.8-flash` through the Interactions API | Implemented; live account access is verified when you save/test your own key |
| opencode | optional fallback CLI with `run --agent --variant` and a configured provider | External assumption; CLI flags/model availability can change - unverified |
| Python | 3.10+ (stdlib only) | Declared |
| Browsers (dashboard) | Chromium-family and Firefox current versions | Unverified rendering/behavior |
| OBS browser source (overlay) | OBS current version, 1280x720+ | Unverified rendering/sizing |
| Ports | `LEAGUEHELPER_PORT` affects Python; launcher/AutoCoach default to 7777 | Declared; setting a different port requires the launcher and `AutoCoach.ps1` to be edited together |

## Setup

1. Run `Start-Ui.cmd` to open the local dashboard at http://127.0.0.1:7777.
2. Open the **Setup** tab, paste your Gemini API key from Google AI Studio, and click **Save key & test**. LeagueHelper sends a real test request before saving; the dashboard reports success only after Gemini responds.
3. On Windows, the key is encrypted for your Windows user with DPAPI and stored under `%LOCALAPPDATA%\LeagueHelper`. It is never displayed again or committed to the repository.
4. Run `Start-AutoCoach.cmd`. AutoCoach uses Gemini directly when the key is present; OpenCode is an optional fallback when no Gemini key is configured.
5. Optional: edit `build_intent.txt` to set per-champion plans. Use `PLAN[Champion]: Item -> Item ...` at the start of the line. AutoCoach matches `PLAN[Champion]` and falls back to `PLAN[default]`.

Champion and item data are downloaded automatically from Data Dragon on first run. You do not need to copy the coach agent into an OpenCode config when using Gemini directly.

### Using the Nunu dossier

`knowledge/nunu-modern.md` is a reference document, not a runtime dependency. The live path (AutoCoach -> opencode -> agent) never reads it, so editing the dossier alone does not change coaching. To make its content affect live advice, copy the relevant lines where the model will actually see them:

1. Paste the facts you care about into the `## Numbers` and rules sections of `agent/lol-coach.md` (or add a short "Nunu dossier excerpt" section to that file).
2. Re-copy the updated agent into your opencode config (`~/.config/opencode/agent/lol-coach.md`).

The numbers in both files are patch-scoped (currently patch 26.19, retrieved 2026-09-23). Nothing re-validates them at runtime; re-check them after every Riot patch before relying on them.

### Using champion packs

`knowledge/packs/*.json` are the curated, patch-scoped subsets that the live path actually injects into the inference prompt as a `=== CHAMPION PACK (versioned) ===` block (`AutoCoach.ps1` -> `ui/packs.py`, capped at 1800 characters). Packs use schema `leaguehelper.pack.v2` and separate **quoted mechanics**, **derived math**, **heuristics**, **statistics**, and **decision rules** so that derived/preference/statistical claims cannot be marked verified. The renderer budgets each section and truncates inside a section rather than dropping whole categories; callers can read the content manifest (pack id/patch, per-section bytes, truncation flags) to see exactly what reached the model. The dashboard shows the active pack name and patch in the build strip, and the server exposes `GET /api/packs` and `GET /api/pack?champ=&role=`. The long dossier above remains the reference source; promote lines into a pack when they are verified for the current patch. See `knowledge/packs/README.md` for the schema, the CLI/JSON contract, and the contribution rules.

Packs can also declare `abstentions` - the missing-field conditions under which the agent must output `ABSTAIN: <missing field>` instead of guessing. Those lines form the start of the abstention ledger; the UI is expected to collect `ABSTAIN:` lines from coach and death output after the game rather than presenting them as another live warning.

### Coach envelope and pack provenance (UI contract)

AutoCoach publishes each result as a `coach_latest.json` / `death_latest.json` envelope (`Publish-Envelope` in `AutoCoach.ps1`) with these fields:

| Field | Meaning |
|---|---|
| `schema` | `leaguehelper.v1` |
| `kind` | `coach` or `death` |
| `session` | session id the result belongs to |
| `seq` | monotonic sequence within the session |
| `observedGameTime` | game clock of the snapshot the result was based on |
| `completedAt` | UTC completion timestamp |
| `status` | `ok` / `failed` / (worker states as added) |
| `error` | failure reason when `status` is not `ok` |
| `text` | the `===COACH===` / `===DEATH===` body, including any `ABSTAIN:` lines |

The UI is expected to consume `status`, `error`, `observedGameTime`, `completedAt`, `session` and `seq` instead of equating a readable text file with a healthy, fresh result, and to display the pack id/patch/hash from the content manifest next to the advice. Until that wiring lands, `/api/coach` still serves the text and its file age only.

## Compliance

LeagueHelper uses only Riot's official local interfaces: the Live Client Data API (`127.0.0.1:2999`) and the League client's local API. No game process memory is read and no gameplay is automated. Personal fan project - not endorsed by Riot Games. See Riot's Third-Party Applications policy.

**A current Riot policy review is required before wider distribution.** The feature-policy matrix below records the intended boundaries; each row still has to be checked against the current published policy:

| Feature category | Intended boundary - pending verification |
|---|---|
| Directly observed, player-visible state | Intended: observed state only; keep provenance and snapshot age. |
| Deterministic derived summaries (timers, item-gold sums, plan progress) | Intended: labeled as derived; never presented as observed facts. |
| Unobserved positions, vision, enemy cooldowns | Intended: never inferred or exposed as facts; user-confirmed only, otherwise "unknown" (packs declare these as abstention conditions). |
| Post-game education | Intended: prioritized over live prescriptive calls where possible. |
| Automated gameplay actions | Intended: not part of the product; all collectors are read-only. |
| Community strategy/statistics | Intended: requires provenance, licensing, patch metadata, and moderation; statistics are always unverified. |
| Champion packs and third-party content | Intended: only licensed/sourced content, with category separation and attribution; licensing review pending. |

## License

MIT - see `LICENSE`.
