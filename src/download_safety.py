"""Preserve operating-system warnings for downloaded files and archives."""
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit


def mark_download(path: Path, source: str = '') -> None:
    """Fail closed when the platform cannot record provenance before publication.

    Store only the HTTPS origin, never a resource query, credentials, or fragment.
    The metadata follows the temporary file through its final rename.
    """
    parsed = urlsplit(source)
    origin = ''
    if parsed.scheme == 'https' and parsed.hostname and not parsed.username:
        origin = 'https://' + parsed.hostname
        if parsed.port and parsed.port != 443:
            origin += ':' + str(parsed.port)
    if sys.platform == 'win32':
        metadata = '[ZoneTransfer]\r\nZoneId=3\r\n'
        if origin:
            metadata += 'HostUrl=' + origin + '/\r\n'
        with open(str(path) + ':Zone.Identifier', 'w', encoding='utf-8', newline='') as stream:
            stream.write(metadata)
    elif sys.platform == 'darwin':
        os.setxattr(path, 'com.apple.quarantine', f'0081;{int(time.time()):x};WhiteBoard;'.encode('ascii'))
