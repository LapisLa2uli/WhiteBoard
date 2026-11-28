"""Small synchronous DevTools client, confined to a spawned browser's loopback socket."""
import base64
import hashlib
import json
import os
import socket
import struct
import time
from urllib.parse import urlsplit


class DevToolsError(RuntimeError):
    pass


class Connection:
    def __init__(self, url):
        address = urlsplit(url)
        if (address.scheme != 'ws' or address.hostname != '127.0.0.1'
                or not address.port or address.username or address.password
                or not address.path.startswith('/devtools/')):
            raise DevToolsError('Invalid local browser connection.')
        self.socket = socket.create_connection(('127.0.0.1', address.port), timeout=5)
        self.sequence = 0
        try:
            key = base64.b64encode(os.urandom(16)).decode()
            self.socket.sendall((f'GET {address.path} HTTP/1.1\r\n'
                f'Host: 127.0.0.1:{address.port}\r\nUpgrade: websocket\r\n'
                f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n'
                'Sec-WebSocket-Version: 13\r\n\r\n').encode('ascii'))
            headers = bytearray()
            while not headers.endswith(b'\r\n\r\n'):
                headers.extend(self._read(1))
                if len(headers) > 16384:
                    raise DevToolsError('Invalid browser handshake.')
            lines = headers.decode('ascii').split('\r\n')
            values = dict(line.lower().split(':', 1) for line in lines[1:] if ':' in line)
            expected = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
            # Header names are case insensitive; the accept value is not.
            accept = next((line.split(':', 1)[1].strip() for line in lines if line.lower().startswith('sec-websocket-accept:')), '')
            if (lines[0].split()[1] != '101' or accept != expected
                    or values.get('upgrade', '').strip() != 'websocket'):
                raise DevToolsError('Browser connection refused.')
        except Exception:
            self.close()
            raise

    def _read(self, count):
        result = bytearray()
        while len(result) < count:
            chunk = self.socket.recv(count - len(result))
            if not chunk:
                raise DevToolsError('Browser connection closed.')
            result.extend(chunk)
        return bytes(result)

    def _send(self, payload, opcode=1):
        mask = os.urandom(4)
        size = len(payload)
        header = bytes([0x80 | opcode])
        if size < 126:
            header += bytes([0x80 | size])
        elif size < 65536:
            header += bytes([0x80 | 126]) + struct.pack('!H', size)
        else:
            header += bytes([0x80 | 127]) + struct.pack('!Q', size)
        self.socket.sendall(header + mask + bytes(value ^ mask[i % 4] for i, value in enumerate(payload)))

    def _receive(self, deadline):
        message = bytearray()
        while True:
            self.socket.settimeout(max(.01, min(5, deadline - time.monotonic())))
            if time.monotonic() >= deadline:
                raise DevToolsError('Browser did not respond in time.')
            first, second = self._read(2)
            opcode, size = first & 15, second & 127
            if first & 0x70 or second & 0x80:
                raise DevToolsError('Invalid browser frame.')
            if size == 126:
                size = struct.unpack('!H', self._read(2))[0]
            elif size == 127:
                size = struct.unpack('!Q', self._read(8))[0]
            if size + len(message) > 16 * 1024 * 1024:
                raise DevToolsError('Browser response is too large.')
            payload = self._read(size)
            if opcode == 8:
                raise DevToolsError('Browser connection closed.')
            if opcode == 9:
                self._send(payload, 10)
                continue
            if opcode == 10:
                continue
            if opcode not in (0, 1):
                raise DevToolsError('Invalid browser response.')
            message.extend(payload)
            if first & 0x80:
                return json.loads(message)

    def call(self, method, params=None, session=None):
        self.sequence += 1
        request = {'id': self.sequence, 'method': method, 'params': params or {}}
        if session:
            request['sessionId'] = session
        self._send(json.dumps(request).encode())
        deadline = time.monotonic() + 5
        while True:
            result = self._receive(deadline)
            if result.get('id') != self.sequence:
                continue
            if 'error' in result:
                # Do not include protocol payloads: evaluations may contain credentials.
                raise DevToolsError('The browser could not complete this action.')
            return result.get('result', {})

    def close(self):
        self.socket.close()
