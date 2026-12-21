"""Gives a window its own taskbar button, with the app's icon.

Without this the taskbar shows Python's icon. The settings are made on the
window, as Python from the Microsoft Store ignores those made for the process.
"""
import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from . import ROOT

APP_ID = "SpeedwayProgramGenerator"  # Windows groups taskbar buttons by it
VT_LPWSTR = 31  # the PROPVARIANT type of a text


class GUID(ctypes.Structure):
    _fields_ = [("data", ctypes.c_byte * 16)]

    def __init__(self, text: str):
        super().__init__()
        ctypes.oledll.ole32.CLSIDFromString(text, ctypes.byref(self))


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", wintypes.USHORT), ("reserved", wintypes.USHORT * 3),
        ("text", ctypes.c_wchar_p), ("padding", ctypes.c_void_p),
    ]


def set_taskbar_identity(window: int, name: str, icon: Path) -> None:
    """`window` is a Windows handle. A pinned button uses the name and icon too."""
    python = Path(sys.executable).with_name("pythonw.exe")
    values = (  # property number -> text. The ID has to be set last.
        (2, f'"{python}" "{ROOT / "main.py"}"'),  # command of a pinned button
        (4, name),
        (3, f"{icon},0"),
        (5, APP_ID),
    )
    store = ctypes.c_void_p()
    ctypes.oledll.shell32.SHGetPropertyStoreForWindow(
        wintypes.HWND(window),
        ctypes.byref(GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")),  # IPropertyStore
        ctypes.byref(store),
    )
    # ctypes has no COM support, so methods are called by their place in the table.
    release = ctypes.WINFUNCTYPE(wintypes.ULONG)(2, "Release")
    set_value = ctypes.WINFUNCTYPE(
        ctypes.HRESULT, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT)
    )(6, "SetValue")
    app_model = GUID("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")
    try:
        for number, text in values:
            key = PROPERTYKEY(app_model, number)
            set_value(store, ctypes.byref(key), ctypes.byref(PROPVARIANT(VT_LPWSTR, text=text)))
    finally:
        release(store)
