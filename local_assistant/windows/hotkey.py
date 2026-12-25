"""Read the foreground executable on an explicitly registered user hotkey."""

import ctypes
import os
from ctypes import wintypes
from typing import Callable

from PyQt6.QtCore import QAbstractNativeEventFilter, QTimer

from local_assistant.core.settings import Settings
from local_assistant.core.support import event

HOTKEY_ID = 0x4C41
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFIERS = {"Ctrl+Alt": 0x0003, "Ctrl+Shift": 0x0006, "Alt+Shift": 0x0005}


def foreground_executable() -> str | None:
    if os.name != "nt":
        return None
    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId.restype = wintypes.DWORD
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
    ]
    kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    hwnd = user.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value or pid.value == os.getpid():
        return None
    handle = kernel.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return None
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return buffer.value
        return None
    finally:
        kernel.CloseHandle(handle)


class Hotkey(QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[str | None], None]):
        super().__init__()
        self.callback = callback
        self.registered = False
        self.user = None

    def configure(self, settings: Settings) -> str:
        self.unregister()
        if not settings.hotkey_enabled:
            return "Global hotkey disabled"
        if os.name != "nt":
            return "Global hotkey unavailable on this platform"
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.RegisterHotKey.argtypes = [
            wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT
        ]
        self.user.RegisterHotKey.restype = wintypes.BOOL
        self.user.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user.UnregisterHotKey.restype = wintypes.BOOL
        modifiers = MODIFIERS[settings.hotkey_modifier] | MOD_NOREPEAT
        self.registered = bool(self.user.RegisterHotKey(
            None, HOTKEY_ID, modifiers, ord(settings.hotkey_key)
        ))
        if not self.registered:
            event("HOTKEY_REGISTRATION_FAILED")
            return "Global hotkey unavailable; choose another combination in Settings"
        return f"Global hotkey: {settings.hotkey_modifier}+{settings.hotkey_key}"

    def unregister(self) -> None:
        if self.registered and self.user is not None:
            self.user.UnregisterHotKey(None, HOTKEY_ID)
        self.registered = False

    def nativeEventFilter(self, event_type, message):
        if self.registered and bytes(event_type) in (
            b"windows_generic_MSG", b"windows_dispatcher_MSG"
        ):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                try:
                    path = foreground_executable()
                except OSError as exc:
                    event("FOREGROUND_LOOKUP_FAILED", exc)
                    path = None
                QTimer.singleShot(0, lambda: self.callback(path))
                return True, 0
        return False, 0
