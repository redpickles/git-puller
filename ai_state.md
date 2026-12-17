# AI Project State

## Project Overview
Git Puller: Windows desktop utility (Tkinter) that batch-runs `git pull` on user-selected project folders. Stdlib-only, no third-party deps.

## Stack & Architecture
- **Language/Framework:** Python 3 + tkinter (single file `gitpuller.py`)
- **Core Dependencies:** none (requirements.txt is comment-only on purpose)
- **Entrypoints:** `gitpuller.py` (app), `run.bat` (launcher: creates `.venv`, installs deps via requirements hash, runs app)
- **Data Flow:** folder list persisted in `gitpuller_config.json` next to script; pulls run in a worker thread, UI updates via `queue.Queue` drained by `root.after(50, ...)`.

## Status & Constraints
- **Current Status:** v0.1.0.6 complete; end-to-end pull integration-tested (temp git repo + non-repo folder), `.venv` created and deps verified.
- **Known Blockers / Constraints:** `.git` must be a directory (worktrees/submodules with a `.git` file count as "No git detected"). Git Pull button disabled while a pull batch is running.

## Decisions & Gotchas
- Tkinter not thread-safe: worker thread only puts tuples into `pull_queue`; never touches widgets.
- Header "All" checkbox is two-state (checked = all rows checked); this Tk build has no `indeterminate` option on checkbuttons.
- Mouse wheel: scrolls log when pointer is over the log frame, list otherwise (`bind_all` + `winfo_containing`).
- Version lives only in `APP_VERSION` in `gitpuller.py` (shown in window title).

## Latest Session Delta
- Built full app: `gitpuller.py`, `requirements.txt`, `run.bat`, README.
- v0.1.0.1: row actions are now icon buttons — 📂 opens folder in Explorer (`os.startfile`), 🗑 removes.
- v0.1.0.2: success status distinguishes "✓ Updated" vs "✓ Already up to date" (detected from git pull output).
- v0.1.0.3: clicking the folder path label toggles the row checkbox (`_toggle_row`, hand2 cursor).
- v0.1.0.4: 🗑 removal requires confirmation via `messagebox.askyesno` (list/config only; files untouched).
- v0.1.0.5: top search bar filters rows by substring of path (`_apply_filter`, case-insensitive); "No folders match" hint when empty.
- v0.1.0.6: search bar moved to the very top (own row above Add folder) with a "Search" placeholder (gray when empty/unfocused; cleared on focus).
- Added `icon.svg` design asset (blue rounded square, white "GIT" + downward chevron). Not wired into the app (Tkinter can't load SVG natively); no version bump.
- Added 10 icon variations `icon_01.svg`..`icon_10.svg` (palette/shape/style variants: dark, light, circle, gradient, outline, solid chevron, green, monospace, dark+yellow, transparent).

## Immediate Next Actions
1. None required; optional future: remove-confirmation, pull timeout, per-row git branch display.