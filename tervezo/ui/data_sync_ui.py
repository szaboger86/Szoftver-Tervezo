"""Az adatszinkron felülete: háttérszál, állapotjelző az állapotsor bal oldalán, részletek ablak.

    Állapotsor (bal):  ● Online   |  ● Online · 2 nincs fent  |  ⟳ Szinkronizálás…
                       ○ Offline  |  ⚠ Szinkron-hiba          |  ○ Adatszinkron nincs beállítva
    Kattintásra: Adatszinkron ablak – állapot, cím, utolsó szinkron, fel nem töltött
    változások, események / hibák (az utolsó 30, újraindítás után is), Automatikus szinkron
    kapcsoló, Szinkronizálás most, Cím módosítása.

Automatikus szinkron (alapból be): induláskor a háttérben teljes szinkron (le + fel),
kilépéskor gyors feltöltés (tervezo/core/data_sync.upload_only). A hálózati műveletek
háttérszálon futnak, a program közben használható marad. Ütközésnél ugyanaz a kérdés jön,
mint kézi szinkronnál (az itteni / a másik gépé / később).
"""

from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from config import BASE_DIR, BUILD_CHANNEL
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from settings.settings import load_settings, save_settings
from settings.translations import tr

from ..core import data_sync

AUTO_KEY = "data_sync_auto"
LOG_KEY = "data_sync_log"
LAST_KEY = "data_sync_last_ok"
URL_KEY = "data_sync_url"
LOG_LIMIT = 30
CHECK_INTERVAL_MS = 5 * 60 * 1000  # automatikus szinkronnál 5 percenként teljes szinkron (letöltés is)
LOCAL_POLL_MS = 5 * 1000  # a jelző (· n nincs fent) és a változásfigyelés ilyen gyakran néz rá
IDLE_KEY = "data_sync_idle_s"  # Beállítások → Szinkronizálás: feltöltés ennyi nyugalom után
IDLE_CHOICES = (5, 10, 15, 30, 60)
DEFAULT_IDLE_S = 15


def idle_seconds() -> int:
    """Ennyi ideig változatlan, fel nem töltött módosítás után tölt fel magától."""
    value = load_settings().get(IDLE_KEY)
    return value if value in IDLE_CHOICES else DEFAULT_IDLE_S

COLORS = {"online": "#27AE60", "offline": "#7F8C8D", "error": "#DA4453", "busy": "#2980B9", "unset": "#7F8C8D"}


def auto_enabled() -> bool:
    value = load_settings().get(AUTO_KEY)
    return value if isinstance(value, bool) else True


def _set_setting(key: str, value) -> None:
    data = load_settings()
    data[key] = value
    save_settings(data)


class _Runner(QObject):
    """Egy függvény futtatása háttérszálon; finished(eredmény) a fő szálon érkezik."""

    finished = Signal(object)

    def start(self, fn, *args, **kwargs) -> None:
        def work():
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 – a felület ne omoljon össze
                result = data_sync.SyncResult(False, str(exc))
            self.finished.emit(result)

        threading.Thread(target=work, daemon=True).start()


class DataSyncController(QObject):
    """A főablak adatszinkronja. A főablak adja: ws.root, reload_cards, show_toast,
    _sidebar_confirm_discard, _reset_sidebar_placeholder."""

    state_changed = Signal()

    def __init__(self, window) -> None:
        super().__init__(window)
        self.window = window
        self.repo: Path = window.ws.root
        # A dev csatorna külön ágra dolgozik, hogy ne keveredjen a telepítettel
        self.branch = "dev" if BUILD_CHANNEL == "dev" else "main"
        self.state = "unset"
        self.message = ""
        self._runner: _Runner | None = None
        self._quit_done = False
        settings = load_settings()
        self.events: list[list[str]] = [e for e in settings.get(LOG_KEY, []) if isinstance(e, list)]
        self.last_ok: str = settings.get(LAST_KEY, "") or ""

        self.indicator = QToolButton()
        self.indicator.setAutoRaise(True)
        self.indicator.setCursor(Qt.CursorShape.PointingHandCursor)
        self.indicator.clicked.connect(self.show_details)

        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_INTERVAL_MS)
        self._timer.timeout.connect(self._periodic)
        # A helyi változások figyelése: a jelző frissítése és a „nyugalmi” feltöltés
        self._local_timer = QTimer(self)
        self._local_timer.setInterval(LOCAL_POLL_MS)
        self._local_timer.timeout.connect(self._poll_local)
        self._sig: str | None = None
        self._sig_since = 0.0

        self.state = "online" if self.configured() else "unset"
        self._refresh_indicator()
        if self.configured():
            self._timer.start()
            self._local_timer.start()
            if auto_enabled():
                QTimer.singleShot(1500, lambda: self.start_sync(manual=False))
            else:
                QTimer.singleShot(1500, self.check_online)

    # ------------------------------------------------------------ állapot

    code_dir = BASE_DIR  # a program saját (kód)tárolója – oda adat nem mehet

    def auto_enabled(self) -> bool:
        return auto_enabled()

    def set_auto(self, on: bool) -> None:
        _set_setting(AUTO_KEY, on)

    idle_choices = IDLE_CHOICES

    def idle_seconds(self) -> int:
        return idle_seconds()

    def set_idle_seconds(self, seconds: int) -> None:
        if seconds in IDLE_CHOICES:
            _set_setting(IDLE_KEY, seconds)

    def current_url(self) -> str:
        url = data_sync.remote_url(self.repo)
        return "" if url and data_sync.is_code_repo(url, BASE_DIR) else url

    def suggested_url(self) -> str:
        """Javasolt cím: a korábban használt, vagy a GitHub-felhasználónévből kitalált."""
        saved = load_settings().get(URL_KEY, "")
        if saved and not data_sync.is_code_repo(saved, BASE_DIR):
            return saved
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return data_sync.default_url(BASE_DIR)
        finally:
            QApplication.restoreOverrideCursor()

    def apply_url(self, url: str) -> tuple[bool, str]:
        """A Beállítások Szinkronizálás lapjáról: bekötés / cím átállítása. Sikernél
        rögtön szinkronizál (a háttérben)."""
        result = data_sync.setup(self.repo, url, self.branch, BASE_DIR)
        if not result.ok:
            self._log("error", result.message)
            return False, tr("main.sync.failed", error=result.message)
        _set_setting(URL_KEY, url)
        self._log("info", tr("sync.log.url", url=url))
        self._timer.start()
        self._local_timer.start()
        self._set_state("online")
        QTimer.singleShot(0, lambda: self.start_sync(manual=False))
        return True, ""

    def configured(self) -> bool:
        return data_sync.is_initialized(self.repo) and bool(data_sync.remote_url(self.repo))

    @property
    def busy(self) -> bool:
        return self._runner is not None

    def _log(self, kind: str, text: str) -> None:
        """kind: ok / info / error – az ablak eseménylistájába (és a beállításokba)."""
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.events.insert(0, [stamp, kind, text])
        del self.events[LOG_LIMIT:]
        _set_setting(LOG_KEY, self.events)

    def _set_state(self, state: str, message: str = "") -> None:
        self.state, self.message = state, message
        self._refresh_indicator()
        self.state_changed.emit()

    def _refresh_indicator(self) -> None:
        # Szinkron közben nem kérdezünk le (a háttérszál épp a git-tel dolgozik)
        dirty, ahead = (data_sync.local_status(self.repo, self.branch)
                        if self.configured() and not self.busy else (0, 0))
        pending = dirty + ahead
        texts = {
            "online": tr("sync.state.online") + (f" · {tr('sync.state.pending', n=str(pending))}" if pending else ""),
            "offline": tr("sync.state.offline"),
            "error": tr("sync.state.error"),
            "busy": tr("sync.state.busy"),
            "unset": tr("sync.state.unset"),
        }
        dot = {"online": "●", "offline": "○", "error": "⚠", "busy": "⟳", "unset": "○"}[self.state]
        self.indicator.setText(f"{dot} {texts[self.state]}")
        self.indicator.setStyleSheet(f"color: {COLORS[self.state]}; padding: 0 6px;")
        tip = [tr("sync.tip.click")]
        if self.last_ok:
            tip.insert(0, tr("sync.tip.last", time=self.last_ok))
        if self.message and self.state in ("error", "offline"):
            tip.insert(0, self.message.splitlines()[0])
        self.indicator.setToolTip("\n".join(tip))

    # ------------------------------------------------------------ műveletek

    def _run(self, fn, done, *args) -> bool:
        if self._runner is not None:
            return False
        self._runner = _Runner()  # szülő nélkül: a szál akkor is biztonságosan jelezhet
        self._runner.finished.connect(lambda result: self._finished(done, result))
        self._set_state("busy")
        self._runner.start(fn, *args)
        return True

    def _finished(self, done, result) -> None:
        self._runner = None
        done(result)

    def _periodic(self) -> None:
        """5 percenként: automatikus szinkronnál teljes szinkron (a másik gép változásai is
        lejönnek), különben csak az elérhetőség ellenőrzése."""
        if auto_enabled():
            self.start_sync(manual=False)
        else:
            self.check_online()

    def _poll_local(self) -> None:
        """15 mp-enként: a jelző frissítése; automatikus szinkronnál, ha a fel nem töltött
        módosítás IDLE_UPLOAD_S óta nem változott (befejezted a szerkesztést), feltöltés."""
        if not self.configured() or self.busy:
            return
        self._refresh_indicator()
        if not auto_enabled() or self.state == "error":
            return
        dirty, ahead = data_sync.local_status(self.repo, self.branch)
        if not dirty and not ahead:
            self._sig = None
            return
        sig = f"{data_sync.local_signature(self.repo)}|{ahead}"
        now = time.monotonic()
        if sig != self._sig:
            self._sig, self._sig_since = sig, now
            return
        if now - self._sig_since >= idle_seconds():
            self._sig = None
            self.start_sync(manual=False)

    def check_online(self) -> None:
        if not self.configured() or self.busy:
            return

        was = self.state

        def done(result):
            if result.ok:
                if was == "offline":
                    self._log("info", tr("sync.log.back_online"))
                self._set_state("online")
            elif data_sync.is_network_error(result.message):
                if was != "offline":
                    self._log("error", result.message)
                self._set_state("offline", result.message)
            else:
                self._set_state("error", result.message)
                self._log("error", result.message)

        self._run(data_sync.check_online, done, self.repo)

    def start_sync(self, manual: bool) -> None:
        """Teljes szinkron a háttérben. Kézi indításnál előbb beköt (cím), és a jobb oldali
        nyitott projekt mentetlen módosításairól kérdez."""
        if self.busy:
            return
        if not self.configured():
            # Még nincs beállítva: a Beállítások Szinkronizálás lapja (onnan indul el)
            if manual:
                self.window.open_settings(page="sync")
            return
        if manual and not self.window._sidebar_confirm_discard():
            return
        if not manual and self.window._sidebar_has_unsaved():
            return  # háttérben: mentetlen szerkesztés alatt nem töltünk le – később újra
        self._run(data_sync.sync, lambda r: self._sync_done(r, manual), self.repo, self.branch)

    def _sync_done(self, result, manual: bool) -> None:
        if result.conflicts:
            self._set_state("error", tr("sync.conflict_pending"))
            choice = self._ask_conflict(result.conflicts)
            if choice is None:
                data_sync.abort(self.repo)
                self._log("info", tr("main.sync.postponed"))
                self._set_state("online")
                return
            self._log("info", tr("sync.log.resolved", side=tr("main.sync.keep_local") if choice
                                 else tr("main.sync.keep_remote")))
            self._run(data_sync.resolve, lambda r: self._sync_done(r, manual), self.repo, self.branch, choice)
            return
        if result.downloaded:
            # A másik gépről jött adatok: kártyák és a nyitott (mentett) projekt újratöltése
            self.window.reload_cards()
            self.window._refresh_sidebar_after_sync()
        if not result.ok:
            offline = data_sync.is_network_error(result.message)
            self._set_state("offline" if offline else "error", result.message)
            self._log("error", result.message)
            if manual:
                QMessageBox.critical(self.window, tr("main.sync.title"),
                                     tr("main.sync.failed", error=result.message))
            return
        self.last_ok = datetime.now().strftime("%Y-%m-%d %H:%M")
        _set_setting(LAST_KEY, self.last_ok)
        if result.downloaded and result.uploaded:
            text = tr("main.sync.done_both")
        elif result.downloaded:
            text = tr("main.sync.done_down")
        elif result.uploaded:
            text = tr("main.sync.done")
        else:
            text = tr("main.sync.no_changes")
        if result.downloaded or result.uploaded:
            self._log("ok", text)
        self._set_state("online")
        if manual or result.downloaded:
            self.window.show_toast(text)

    def _ask_conflict(self, conflicts: list[str]) -> bool | None:
        """True: az itteni marad, False: a másik gépé, None: később."""
        names = "\n".join(f"- {c}" for c in conflicts[:12])
        if len(conflicts) > 12:
            names += f"\n- … (+{len(conflicts) - 12})"
        box = QMessageBox(self.window)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("main.sync.conflict_title"))
        box.setText(tr("main.sync.conflict_text", names=names))
        keep_local = box.addButton(tr("main.sync.keep_local"), QMessageBox.ButtonRole.AcceptRole)
        keep_remote = box.addButton(tr("main.sync.keep_remote"), QMessageBox.ButtonRole.AcceptRole)
        later = box.addButton(tr("main.sync.later"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(later)
        box.exec()
        clicked = box.clickedButton()
        if clicked is keep_local:
            return True
        if clicked is keep_remote:
            return False
        return None

    def sync_on_quit(self) -> None:
        """Kilépéskor (automatikus szinkronnál): gyors feltöltés, egyszer. Rövid ideig
        vár – ha nincs hálózat, a helyi mentés megmarad, a következő indításkor felmegy."""
        if self._quit_done or not auto_enabled() or not self.configured():
            return
        self._quit_done = True
        self._timer.stop()
        self._local_timer.stop()
        self.window.statusBar().showMessage(tr("sync.state.uploading_quit"))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        QApplication.processEvents()
        try:
            result = data_sync.upload_only(self.repo, self.branch)
        finally:
            QApplication.restoreOverrideCursor()
        if result.ok:
            if result.uploaded:
                self.last_ok = datetime.now().strftime("%Y-%m-%d %H:%M")
                _set_setting(LAST_KEY, self.last_ok)
                self._log("ok", tr("sync.log.quit_upload"))
        else:
            self._log("error", tr("sync.log.quit_failed", error=result.message.splitlines()[0]))

    # ------------------------------------------------------------ részletek ablak

    def show_details(self) -> None:
        SyncStatusDialog(self, self.window).exec()


class SyncStatusDialog(QDialog):
    def __init__(self, controller: DataSyncController, parent: QWidget) -> None:
        super().__init__(parent)
        self.c = controller
        self.setWindowTitle(tr("sync.dialog.title"))
        self.resize(620, 480)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.state_label = QLabel()
        self.url_label = QLabel()
        self.url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.last_label = QLabel()
        self.pending_label = QLabel()
        self.message_label = QLabel()
        self.message_label.setWordWrap(True)
        form.addRow(tr("sync.dialog.state"), self.state_label)
        form.addRow(tr("sync.dialog.url"), self.url_label)
        form.addRow(tr("sync.dialog.last"), self.last_label)
        form.addRow(tr("sync.dialog.pending"), self.pending_label)
        form.addRow("", self.message_label)
        layout.addLayout(form)

        self.auto_check = QCheckBox(tr("sync.dialog.auto"))
        self.auto_check.setToolTip(tr("sync.dialog.auto_tip"))
        self.auto_check.setChecked(auto_enabled())
        self.auto_check.toggled.connect(lambda on: _set_setting(AUTO_KEY, on))
        layout.addWidget(self.auto_check)

        layout.addWidget(QLabel(f"<b>{tr('sync.dialog.events')}</b>"))
        self.events = QListWidget()
        layout.addWidget(self.events, 1)

        buttons = QHBoxLayout()
        self.sync_button = QPushButton(tr("sync.dialog.sync_now"))
        self.sync_button.clicked.connect(lambda: self.c.start_sync(manual=True))
        self.url_button = QPushButton(tr("sync.dialog.change_url"))
        self.url_button.clicked.connect(self._open_settings)
        close = QPushButton(tr("sync.dialog.close"))
        close.clicked.connect(self.accept)
        buttons.addWidget(self.sync_button)
        buttons.addWidget(self.url_button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        controller.state_changed.connect(self._refresh)
        self.finished.connect(lambda _r: controller.state_changed.disconnect(self._refresh))
        self._refresh()

    def _open_settings(self) -> None:
        self.accept()
        self.c.window.open_settings(page="sync")

    def _refresh(self) -> None:
        c = self.c
        configured = c.configured()
        self.state_label.setText(f"<span style='color:{COLORS[c.state]}'>{c.indicator.text()}</span>")
        self.url_label.setText(data_sync.remote_url(c.repo) if configured else tr("sync.dialog.no_url"))
        self.last_label.setText(c.last_ok or "–")
        dirty, ahead = data_sync.local_status(c.repo, c.branch) if configured else (0, 0)
        self.pending_label.setText(tr("sync.dialog.pending_value", dirty=str(dirty), ahead=str(ahead)))
        show_msg = c.state in ("error", "offline") and bool(c.message)
        self.message_label.setText(f"<span style='color:{COLORS['error']}'>{c.message}</span>" if show_msg else "")
        self.message_label.setVisible(show_msg)
        self.sync_button.setEnabled(not c.busy)
        self.url_button.setEnabled(not c.busy)
        self.events.clear()
        icons = {"ok": "✔", "info": "ⓘ", "error": "⚠"}
        for stamp, kind, text in c.events:
            item = QListWidgetItem(f"{stamp}  {icons.get(kind, '•')}  {text.splitlines()[0] if text else ''}")
            item.setToolTip(text)
            if kind == "error":
                item.setForeground(Qt.GlobalColor.red)
            self.events.addItem(item)
        if not c.events:
            self.events.addItem(tr("sync.dialog.no_events"))
