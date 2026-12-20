"""Synchronous Windows file operations relative to pinned directory handles."""

import ctypes as c
import os
from contextlib import contextmanager
from ctypes import wintypes as w

_P, _U, _H = c.c_void_p, w.DWORD, w.HANDLE
_METADATA = 0x100080  # SYNCHRONIZE | FILE_READ_ATTRIBUTES
_DATA = 1  # FILE_LIST_DIRECTORY or FILE_READ_DATA
_WRITE_DATA, _DELETE = 2, 0x10000
_SHARE_READ, _SHARE_WRITE, _SHARE_DELETE = 1, 2, 4
_OPEN, _CREATE = 1, 2
_DIRECTORY, _NON_DIRECTORY = 1, 0x40
_NO_FOLLOW = 0x200000  # FILE_OPEN_REPARSE_POINT
_SYNCHRONOUS = 0x20  # FILE_SYNCHRONOUS_IO_NONALERT
_STANDARD, _DISPOSITION, _TAG, _ID = 1, 4, 9, 18
_DIR_NEXT, _DIR_FIRST = 10, 11  # FileIdBothDirectory[Restart]Info


class _Name(c.Structure):
    _fields_ = [("length", w.USHORT), ("capacity", w.USHORT), ("buffer", w.LPWSTR)]


class _Attributes(c.Structure):
    _fields_ = [("size", _U), ("parent", _H), ("name", c.POINTER(_Name)),
                ("flags", _U), ("security", _P), ("qos", _P)]


class _Standard(c.Structure):
    _fields_ = [("allocated", c.c_int64), ("size", c.c_int64), ("links", _U),
                ("pending", w.BOOLEAN), ("directory", w.BOOLEAN)]


class _FileId(c.Structure):
    _fields_ = [("volume", c.c_uint64), ("identifier", c.c_ubyte * 16)]


def _bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, args
    return fn


try:
    kernel = c.WinDLL("kernel32", use_last_error=True)
    nt = c.WinDLL("ntdll")
    _create = _bind(kernel, "CreateFileW", _H, w.LPCWSTR, _U, _U, _P, _U, _U, _H)
    _open_at = _bind(nt, "NtCreateFile", w.LONG, c.POINTER(_H), _U,
                     c.POINTER(_Attributes), _P, _P, _U, _U, _U, _U, _P, _U)
    _dos_error = _bind(nt, "RtlNtStatusToDosError", _U, w.LONG)
    _info = _bind(kernel, "GetFileInformationByHandleEx", w.BOOL, _H, _U, _P, _U)
    _set = _bind(kernel, "SetFileInformationByHandle", w.BOOL, _H, _U, _P, _U)
    _close = _bind(kernel, "CloseHandle", w.BOOL, _H)
    _seek = _bind(kernel, "SetFilePointerEx", w.BOOL, _H, c.c_int64, _P, _U)
    _read = _bind(kernel, "ReadFile", w.BOOL, _H, _P, _U, c.POINTER(_U), _P)
    _write = _bind(kernel, "WriteFile", w.BOOL, _H, _P, _U, c.POINTER(_U), _P)
    _truncate = _bind(kernel, "SetEndOfFile", w.BOOL, _H)
    _flush = _bind(kernel, "FlushFileBuffers", w.BOOL, _H)
except (AttributeError, OSError):
    _AVAILABLE = False
else:
    _AVAILABLE = os.name == "nt"


def self_check() -> bool:
    """Check API binding and ABI compatibility without opening any paths."""
    widths = tuple(map(c.sizeof, (_P, _Name, _Attributes)))
    return (_AVAILABLE and widths in ((4, 8, 24), (8, 16, 48))
            and c.sizeof(c.c_wchar) == 2 and c.sizeof(_U) == 4
            and c.sizeof(w.BOOLEAN) == 1 and c.sizeof(_FileId) == 24
            and c.sizeof(_Standard) == 24 and _Standard.links.offset == 16)


def _check(ok):
    if not ok:
        raise c.WinError(c.get_last_error())


def _query(raw, kind, result):
    _check(_info(raw, kind, c.byref(result), c.sizeof(result)))
    return result


def _identity(raw):
    info = _query(raw, _ID, _FileId())
    number = int.from_bytes(info.identifier, "little")
    if not number:
        raise c.WinError(13)  # ERROR_INVALID_DATA
    return info.volume, number


class Handle:
    """Borrowed handle. Keep the enclosing context open while using it."""

    def __init__(self, raw, directory, writable=False):
        self._raw = raw
        self._writable = writable
        self.identity = _identity(raw)
        attrs = _query(raw, _TAG, (_U * 2)())[0]
        self.is_dir = bool(attrs & 0x10)
        self.reparse = bool(attrs & 0x400)
        if directory is not None and (self.reparse or self.is_dir != directory):
            raise c.WinError(5)  # ERROR_ACCESS_DENIED

    @property
    def links(self):
        return _query(self._raw, _STANDARD, _Standard()).links

    @property
    def size(self):
        return _query(self._raw, _STANDARD, _Standard()).size

    def _directory(self):
        if not self.is_dir or self.reparse:
            raise c.WinError(267)  # ERROR_DIRECTORY
        return self._raw

    def names(self, limit=None) -> list[str]:
        """Restart enumeration and consume every FILE_ID_BOTH_DIR_INFO page."""
        raw = self._directory()
        page = (c.c_uint64 * 8192)()
        kind = _DIR_FIRST
        names = []
        while True:
            if not _info(raw, kind, page, c.sizeof(page)):
                error = c.get_last_error()
                if error == 18:  # ERROR_NO_MORE_FILES
                    return names
                raise c.WinError(error)
            kind = _DIR_NEXT
            data = bytes(page)
            pos = 0
            while True:
                # NextEntryOffset, FileNameLength and FileName are at 0, 60 and 104.
                step = int.from_bytes(data[pos:pos + 4], "little")
                length = int.from_bytes(data[pos + 60:pos + 64], "little")
                start = pos + 104
                record_end = pos + step if step else len(data)
                if (not length or length % 2 or step % 8 or
                        start + length > record_end or record_end > len(data)):
                    raise c.WinError(13)
                name = data[start:start + length].decode("utf-16-le", "surrogatepass")
                if name not in (".", ".."):
                    names.append(name)
                    if limit is not None and len(names) >= limit:
                        return names
                if not step:
                    break
                pos += step

    def _rewind(self):
        if self.is_dir or self.reparse:
            raise c.WinError(5)
        _check(_seek(self._raw, 0, None, 0))  # FILE_BEGIN

    def read(self) -> bytes:
        """Each read starts at offset zero, including after a write."""
        self._rewind()
        buf = c.create_string_buffer(4097)
        count = _U()
        _check(_read(self._raw, buf, len(buf), c.byref(count), None))
        return buf.raw[:count.value]

    def write(self, data: bytes) -> None:
        """Overwrite the caller-verified file through this same handle."""
        if not self._writable or self.links != 1 or len(data) > 0xffffffff:
            raise c.WinError(5)
        self._rewind()
        count = _U()
        _check(_write(self._raw, data, len(data), c.byref(count), None))
        if count.value != len(data):
            raise c.WinError(29)  # ERROR_WRITE_FAULT
        _check(_truncate(self._raw))
        _check(_flush(self._raw))

    def delete(self) -> None:
        flag = w.BOOLEAN(1)
        _check(_set(self._raw, _DISPOSITION, c.byref(flag), c.sizeof(flag)))


@contextmanager
def root_handle(path):
    """Open the caller's already resolved repository directory."""
    if not self_check():
        raise OSError("Windows handle operations unavailable")
    raw = _create(os.fspath(path), _METADATA | _DATA, _SHARE_READ | _SHARE_WRITE,
                  None, 3, 0x02000000 | _NO_FOLLOW, None)  # OPEN_EXISTING, BACKUP_SEMANTICS
    _check(raw != _H(-1).value)
    try:
        yield Handle(raw, True)
    finally:
        _check(_close(raw))


@contextmanager
def _relative(parent, name, access, share, disposition, kind):
    if (not isinstance(name, str) or name in ("", ".", "..")
            or any(ch in name for ch in "\\/:\0")):
        raise c.WinError(123)  # ERROR_INVALID_NAME
    length = len(name.encode("utf-16-le", "surrogatepass"))
    if length > 65532:
        raise c.WinError(206)
    string = _Name(length, length + 2, name)
    attrs = _Attributes(c.sizeof(_Attributes), parent._directory(), c.pointer(string),
                        0, None, None)  # No OBJ_CASE_INSENSITIVE
    raw = _H()
    io = (_P * 2)()  # IO_STATUS_BLOCK
    status = _open_at(c.byref(raw), access, c.byref(attrs), io, None, 0,
                      share, disposition, _NO_FOLLOW | _SYNCHRONOUS | kind, None, 0)
    if status:
        raise c.WinError(_dos_error(status))
    try:
        yield raw
    finally:
        _check(_close(raw))


@contextmanager
def child(parent, name, *, directory=None, create=False, delete=False, owner=False, write=False):
    """Pin a child. Only an untyped open may return a reparse point."""
    access = _METADATA | _DATA
    if delete:
        access |= _DELETE
    if write:
        if directory is True:
            raise c.WinError(87)  # ERROR_INVALID_PARAMETER
        access |= _WRITE_DATA
    # A delete-sharing reader could keep the entry pending after we close.
    # Exclude concurrent data access for the lifetime of a destructive handle.
    share = 0 if delete else (_SHARE_READ if owner else _SHARE_READ | _SHARE_WRITE)
    kind = 0
    if create:
        kind = _DIRECTORY if directory else _NON_DIRECTORY
    with _relative(parent, name, access, share, _CREATE if create else _OPEN, kind) as raw:
        # Validate application-supplied names. Recursive deletion already uses
        # the exact entries from names(), and identity_at compares file IDs.
        if directory is not None and name not in parent.names():
            raise c.WinError(123)
        yield Handle(raw, directory, write)


def identity_at(parent, name) -> tuple[int, int]:
    """Recheck a name while its original handle may hold DELETE and write access."""
    share = _SHARE_READ | _SHARE_WRITE | _SHARE_DELETE
    with _relative(parent, name, _METADATA, share, _OPEN, 0) as raw:
        return _identity(raw)
