import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from download_safety import mark_download


class DownloadProvenance(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'win32', 'Windows ADS')
    def test_mark_survives_rename_without_sensitive_url(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'file.part'
            source.write_bytes(b'harmless')
            mark_download(source, 'https://school.example/file?token=private#secret')
            target = source.with_suffix('.html')
            source.rename(target)
            metadata = Path(str(target) + ':Zone.Identifier').read_text()
            self.assertIn('ZoneId=3', metadata)
            self.assertIn('https://school.example/', metadata)
            self.assertNotIn('private', metadata)
            self.assertNotIn('secret', metadata)

    def test_macos_quarantine(self):
        with patch('download_safety.sys.platform', 'darwin'), patch('download_safety.os.setxattr', create=True) as setxattr:
            mark_download(Path('example.zip'))
            self.assertEqual(setxattr.call_args.args[1], 'com.apple.quarantine')
            self.assertTrue(setxattr.call_args.args[2].startswith(b'0081;'))
