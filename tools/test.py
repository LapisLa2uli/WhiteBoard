"""Run regressions without reading or changing the user's WhiteBoard profile."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='whiteboard-tests-') as directory:
    environment = dict(os.environ, WHITEBOARD_DATA_DIR=directory)
    environment["PYTHONPATH"] = os.pathsep.join(filter(None, (str(ROOT / "src"), environment.get("PYTHONPATH"))))
    for command in (
        [sys.executable, 'tools/update_directory_docs.py', '--check'],
        [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
        ['node', '--check', 'static/app.js'],
        ['node', '--check', 'static/tabs.js'],
        ['node', 'tests/ui_state.cjs'],
        ['node', 'tests/grades_sort.cjs'],
        ['node', 'tests/calendar_views.cjs'],
        ['node', 'tests/session_lifecycle.cjs'],
        ['node', 'tests/startup_routing.cjs'],
        ['node', 'tests/login_progress.cjs'],
        ['node', 'tests/loading_navigation.cjs'],
        ['node', 'tests/browser_open.cjs'],
        ['node', 'tests/contents_search.cjs'],
        ['node', 'tests/contents_navigation.cjs'],
        ['node', 'tests/contents_selection.cjs'],
        ['node', 'tests/color_picker.cjs'],
        ['node', 'tests/metadata_requests.cjs'],
        ['node', 'tests/request_concurrency.cjs'],
        ['node', 'tests/response_budget.cjs'],
        ['node', 'tests/html_downloads.cjs'],
        ['node', 'tests/extension_runtime.cjs'],
    ):
        subprocess.run(command, cwd=ROOT, env=environment, check=True)
