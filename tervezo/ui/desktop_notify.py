"""Rendszer-értesítés (KDE/freedesktop) – a program kilépése után is megmarad.

A QSystemTrayIcon.showMessage() a tálcaikon eltűntetésekor/kilépéskor elvész, ezért
a `notify-send` (libnotify-bin) parancson át az org.freedesktop.Notifications
szolgáltatást használjuk (KDE-n ez a Plasma értesítési rendszere). Ha a parancs nincs
telepítve vagy hibázik, csendben nem történik semmi.
"""

from __future__ import annotations

import logging
import shutil
import subprocess

_log = logging.getLogger(__name__)

APP_NAME = "Szoftver-Tervező"


def notify(
    title: str,
    body: str = "",
    *,
    replace_id: int = 0,
    icon: str = "emblem-synchronizing",
    timeout_ms: int = 5000,
) -> int:
    """Értesítést küld; visszaadja az azonosítóját (replace_id-vel felülírható), 0 hiba esetén."""
    exe = shutil.which("notify-send")
    if exe is None:
        _log.info("notify-send nincs telepítve, rendszer-értesítés kihagyva")
        return 0
    cmd = [exe, "-a", APP_NAME, "-i", icon, "-t", str(int(timeout_ms)), "-p"]
    if replace_id:
        cmd += ["-r", str(int(replace_id))]
    cmd += [title, body]
    try:
        out = subprocess.run(  # noqa: S603 – fix parancs, nincs shell
            cmd, capture_output=True, text=True, timeout=3, check=True
        ).stdout.strip()
        return int(out) if out.isdigit() else 0
    except (OSError, subprocess.SubprocessError):
        _log.exception("Rendszer-értesítés nem küldhető")
        return 0
