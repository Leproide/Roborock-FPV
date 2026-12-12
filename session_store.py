"""Per-user Windows DPAPI storage for Roborock session data (no account OTP/password; optionally camera PIN)."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sys
import tempfile


class Blob(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]


def _dpapi(data: bytes, decrypt: bool = False) -> bytes:
    if sys.platform != 'win32':
        raise OSError('Session storage requires Windows DPAPI')
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    pointer = ctypes.POINTER(Blob)
    # The second argument is a description input for encryption, optional
    # description output for decryption. We request no description output.
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [pointer, ctypes.c_void_p, pointer, ctypes.c_void_p,
                   ctypes.c_void_p, wintypes.DWORD, pointer]
    fn.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    src = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    dst = Blob()
    # CRYPTPROTECT_UI_FORBIDDEN; no LOCAL_MACHINE flag (current user only).
    try:
        if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):
            raise ctypes.WinError(ctypes.get_last_error())
        return ctypes.string_at(dst.pbData, dst.cbData)
    finally:
        if dst.pbData:
            kernel.LocalFree(ctypes.cast(dst.pbData, ctypes.c_void_p))
        ctypes.memset(buf, 0, len(data))


def session_path():
    return Path(os.environ['LOCALAPPDATA']) / 'RoborockFPV' / 'session.dpapi'


def load_session():
    path = session_path()
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    session = json.loads(_dpapi(raw, decrypt=True).decode('utf-8'))
    if not isinstance(session, dict) or session.get('version') != 1:
        raise ValueError('Invalid session format')
    if not isinstance(session.get('username'), str) or not isinstance(session.get('user_data'), dict):
        raise ValueError('Invalid session data')
    return session


def save_session(session):
    path = session_path()
    # Encrypt before touching disk; replace atomically to retain the old session on failure.
    encrypted = _dpapi(json.dumps(session, ensure_ascii=False).encode('utf-8'))
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='session-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(encrypted)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def clear_session():
    session_path().unlink(missing_ok=True)
