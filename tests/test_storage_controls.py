import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import data
import storage_controls as storage


class StorageControls(unittest.TestCase):
    def test_inventory_and_scoped_clear_keep_secrets_and_other_accounts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            a = root / 'accounts' / ('a'*64); b = root / 'accounts' / ('b'*64)
            a.mkdir(parents=True); b.mkdir()
            for path in [a/'snapshot.json', a/'snapshot.json.bak', a/'google_calendar.json', a/'settings.json', b/'snapshot.json']:
                path.write_text('private')
            with patch.object(data, 'APP_DIR', root), patch.object(data, 'DATA_DIR', b):
                report = storage.storage_summary()
                self.assertNotIn('private', str(report))
                self.assertEqual(report['profiles'][0]['categories'][0]['bytes'],14)
                storage.clear_course_data('a'*64)
                self.assertFalse((a/'snapshot.json.bak').exists())
                for path in [a/'settings.json', a/'google_calendar.json', b/'snapshot.json']:
                    self.assertTrue(path.exists())
                with self.assertRaises(ValueError): storage.clear_course_data('../other')
