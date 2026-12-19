"""Give the native Lofyn window and its shortcuts a common Windows identity."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import sys
import uuid

APP_ID = "AyushButala.Lofyn.Desktop"

HRESULT = ctypes.c_int32
DWORD = ctypes.c_uint32


class GUID(ctypes.Structure):
    _fields_ = [
        ("data1", DWORD), ("data2", ctypes.c_uint16),
        ("data3", ctypes.c_uint16), ("data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def parse(cls, value):
        return cls.from_buffer_copy(uuid.UUID(value).bytes_le)


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", DWORD)]


class CountedPointer(ctypes.Structure):
    _fields_ = [("count", DWORD), ("pointer", ctypes.c_void_p)]


class VariantValue(ctypes.Union):
    # The counted-array member gives the PROPVARIANT union its native full size.
    _fields_ = [("pwsz", ctypes.c_wchar_p), ("counted", CountedPointer)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", ctypes.c_uint16), ("reserved1", ctypes.c_uint16),
        ("reserved2", ctypes.c_uint16), ("reserved3", ctypes.c_uint16),
        ("value", VariantValue),
    ]


def checked(hr, label):
    if ctypes.c_int32(hr).value < 0:
        raise OSError(f"{label} failed: HRESULT 0x{hr & 0xffffffff:08X}")


def set_process_identity():
    """Call before pywebview creates the first native window."""
    if os.name != "nt":
        return
    fn = ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID
    fn.argtypes = [ctypes.c_wchar_p]
    fn.restype = HRESULT
    checked(fn(APP_ID), "Set Lofyn application identity")


def apply_window_icon(window, icon_path):
    """Set the actual WinForms icon, not just the launcher executable icon."""
    if os.name != "nt":
        return
    from System.Drawing import Icon
    native = window.native
    native.Icon = Icon(str(icon_path))
    native.ShowIcon = True


def _method(ptr, index, restype, *args):
    table = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *args)
    return prototype(table[index])


def _release(ptr):
    if ptr.value:
        _method(ptr, 2, ctypes.c_uint32)(ptr)


def shortcut_identity(path):
    """Set and read back PKEY_AppUserModel_ID using Windows Shell Link COM."""
    if os.name != "nt":
        raise RuntimeError("Windows shortcut branding requires Windows.")
    path = Path(path).resolve()
    if path.name.casefold() != "lofyn.lnk" or not path.is_file():
        raise ValueError(f"Expected an existing Lofyn.lnk shortcut: {path}")

    ole = ctypes.WinDLL("ole32")
    ole.CoInitializeEx.argtypes = [ctypes.c_void_p, DWORD]
    ole.CoInitializeEx.restype = HRESULT
    ole.CoUninitialize.argtypes = []
    ole.CoUninitialize.restype = None
    ole.CoCreateInstance.argtypes = [
        ctypes.POINTER(GUID), ctypes.c_void_p, DWORD,
        ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p),
    ]
    ole.CoCreateInstance.restype = HRESULT
    ole.PropVariantClear.argtypes = [ctypes.POINTER(PROPVARIANT)]
    ole.PropVariantClear.restype = HRESULT

    clsid_link = GUID.parse("00021401-0000-0000-C000-000000000046")
    iid_persist = GUID.parse("0000010B-0000-0000-C000-000000000046")
    iid_store = GUID.parse("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
    key = PROPERTYKEY(GUID.parse("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), 5)
    persist = ctypes.c_void_p()
    store = ctypes.c_void_p()

    checked(ole.CoInitializeEx(None, 2), "COM initialization")
    try:
        checked(ole.CoCreateInstance(
            ctypes.byref(clsid_link), None, 1, ctypes.byref(iid_persist),
            ctypes.byref(persist),
        ), "Create Shell Link")
        load = _method(persist, 5, HRESULT, ctypes.c_wchar_p, DWORD)
        checked(load(persist, str(path), 2), "Load shortcut")
        query = _method(persist, 0, HRESULT, ctypes.POINTER(GUID),
                        ctypes.POINTER(ctypes.c_void_p))
        checked(query(persist, ctypes.byref(iid_store), ctypes.byref(store)),
                "Get shortcut property store")

        value = PROPVARIANT()
        value.vt = 31  # VT_LPWSTR; Python owns the temporary input string.
        buffer = ctypes.create_unicode_buffer(APP_ID)
        value.value.pwsz = ctypes.cast(buffer, ctypes.c_wchar_p)
        set_value = _method(store, 6, HRESULT, ctypes.POINTER(PROPERTYKEY),
                            ctypes.POINTER(PROPVARIANT))
        checked(set_value(store, ctypes.byref(key), ctypes.byref(value)), "Set shortcut AppUserModelID")
        checked(_method(store, 7, HRESULT)(store), "Commit shortcut properties")
        save = _method(persist, 6, HRESULT, ctypes.c_wchar_p, ctypes.c_int32)
        checked(save(persist, str(path), 1), "Save branded shortcut")
        # Re-load the saved .lnk and verify that the identity really persisted.
        _release(store)
        store = ctypes.c_void_p()
        checked(load(persist, str(path), 0), "Reload branded shortcut")
        checked(query(persist, ctypes.byref(iid_store), ctypes.byref(store)),
                "Reopen shortcut property store")
        actual = PROPVARIANT()
        get_value = _method(store, 5, HRESULT, ctypes.POINTER(PROPERTYKEY),
                            ctypes.POINTER(PROPVARIANT))
        try:
            checked(get_value(store, ctypes.byref(key), ctypes.byref(actual)), "Read shortcut AppUserModelID")
            if actual.vt != 31 or actual.value.pwsz != APP_ID:
                raise RuntimeError("Saved shortcut application identity was not verified.")
        finally:
            ole.PropVariantClear(ctypes.byref(actual))
    finally:
        _release(store)
        _release(persist)
        ole.CoUninitialize()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: windows_branding.py path-to-Lofyn.lnk")
    try:
        shortcut_identity(sys.argv[1])
    except Exception as exc:
        raise SystemExit(f"Shortcut branding failed: {exc}")
    print(f"PASS: Lofyn shortcut application ID: {APP_ID}")
