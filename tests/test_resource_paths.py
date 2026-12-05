"""Resource lookup must work after moving runtime modules under src/."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import data
import shortcuts


class ResourcePathsTests(unittest.TestCase):
    def test_source_resources_and_launcher(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(data.resource_root(), root)
        self.assertTrue((data.resource_root() / 'static/index.html').is_file())
        self.assertTrue((data.resource_root() / 'assets/logo.ico').is_file())
        self.assertEqual(shortcuts.RUN, root / 'src/run.py')

    def test_bundled_resources(self):
        bundle = str(Path('bundle-resources').resolve())
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', bundle, create=True):
            self.assertEqual(data.resource_root(), Path(bundle))

    def test_frozen_fallback_resources(self):
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, '_MEIPASS', None, create=True):
            self.assertEqual(data.resource_root(), Path(sys.executable).resolve().parent)
