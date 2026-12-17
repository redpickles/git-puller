# Git Puller

A small Windows desktop utility that runs `git pull` on a selected set of
project folders in one click. Built with Python's built-in Tkinter — no
third-party dependencies.

## Features

- Search bar at the very top filters the list by path as you type
  (case-insensitive; shows a "Search" placeholder when empty).
- Scrollable list of project folders, each with a checkbox for selection.
  Clicking the folder path itself also toggles its checkbox.
- "All" toggle in the header to check/uncheck every folder at once.
- Fixed **Git Pull** button in the top-right corner (stays visible while scrolling).
- Per-project status: green checkmark on success — "✓ Updated" when new
  commits arrived, "✓ Already up to date" when there was nothing to pull;
  "No git detected" for folders without a `.git` directory; red error text
  on failed pulls.
- Embedded console log showing the output of each `git pull`.
- Folder list persists across restarts in `gitpuller_config.json`.

## Requirements

- Python 3 with tkinter (included in the standard Windows installer).
- `git` available on PATH.

## Run

Double-click `run.bat`. On first run it creates a `.venv` virtual environment
next to the script and installs dependencies from `requirements.txt`
(currently none — the app is stdlib-only). Subsequent runs start instantly.

## Usage

1. Click **Add folder** and pick a project folder in the dialog.
2. Check the folders you want to update (or toggle **All**).
3. Click **Git Pull**. Output streams into the log area below the list;
   results appear next to each folder row.
4. Row icons: 📂 opens the folder in Explorer, 🗑 removes it from the list
   (asks for confirmation first; the folder and its files are not deleted).

The config file lives next to `gitpuller.py` and can be edited directly:

```json
{
  "folders": ["C:\\Projects\\alpha", "D:\\Work\\beta"]
}
```