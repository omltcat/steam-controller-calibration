"""Detect host software that competes with this tool for controller feature reports.

Steam talks to the controller through the same vendor HID collection. On Windows,
a feature-report exchange can then fail with DeviceIoControl error 0x1F. The tool
does not refuse to run; on Windows it only warns and tells the user what to try
when an exchange fails. The 0x1F error has only been observed on Windows so far,
so nothing is shown on Linux; #2 reports that Steam must be closed on SteamOS
too, with a different symptom (the controller is not found).
"""
import os
import subprocess
import sys

# Substrings of errors raised while exchanging feature reports with the controller.
TRANSFER_ERROR_MARKERS = ('DeviceIoControl', 'Feature Report', 'Reading response',
                          'Sending ', 'feature readback', 'another HID client',
                          'returned an invalid calibration record')


def steam_running():
    """Return True when a Steam client process runs (tasklist on Windows, /proc on Linux).

    Always False where neither is available, for example macOS.
    """
    try:
        if sys.platform == 'win32':
            result = subprocess.run(
                ['tasklist', '/FI', 'IMAGENAME eq steam.exe', '/FO', 'CSV', '/NH'],
                capture_output=True, text=True, timeout=5,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            return '"steam.exe"' in result.stdout.lower()
        for entry in os.listdir('/proc'):
            if not entry.isdigit():
                continue
            try:
                with open(f'/proc/{entry}/comm', encoding='utf-8') as stream:
                    if stream.read().strip() == 'steam':
                        return True
            except OSError:
                continue
        return False
    except (OSError, subprocess.SubprocessError):
        # Detection is advisory only; never turn it into a new failure.
        return False


def steam_conflict_likely():
    """Return True where a running Steam is known to break feature exchanges.

    Only observed on Windows so far. #2 reports Steam must be closed on SteamOS
    as well, but for a different symptom that this hint does not cover yet.
    """
    return sys.platform == 'win32' and steam_running()


def is_transfer_error(message):
    """Return True when an error message comes from a controller feature exchange."""
    return any(marker in message for marker in TRANSFER_ERROR_MARKERS)
