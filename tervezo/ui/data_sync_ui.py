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

import logging
import socket
import threading
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QIcon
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

from config import BASE_DIR, BUILD_CHANNEL
from settings.settings import load_settings, save_settings
from settings.translations import tr

from ..core import data_sync
from ..core.app_logging import SYNC_LOGGER, setup_sync_logging
from ..core.change_summary import last_upload, title_for
from .desktop_notify import notify

# logs/sync.log – MINDEN szinkronkör ide kerül (a beállítástól függetlenül);
# az Adatszinkron ablak eseménylistája csak a fontosakat mutatja (részletes naplóval mindet)
_flog = logging.getLogger(SYNC_LOGGER)

AUTO_KEY = "data_sync_auto"
LOG_KEY = "data_sync_log"
LAST_KEY = "data_sync_last_ok"
LAST_DOWN_KEY = "data_sync_last_download"  # [idő, gép(ek), [sorok]] – a részletek ablakhoz
URL_KEY = "data_sync_url"
LOG_LIMIT = 30
DOWNLOAD_KEY = "data_sync_download_s"  # automatikus szinkronnál ilyen gyakran teljes szinkron (letöltés is)
DOWNLOAD_CHOICES = (30, 60, 120, 300)
DEFAULT_DOWNLOAD_S = 60
VERBOSE_KEY = "data_sync_verbose"  # fejlesztői: minden szinkron a naplóba (mp-re, fajtával, időtartammal)
TOAST_KEY = "data_sync_toast_all"  # fejlesztői: felugró értesítés minden szinkronnál (automatikusnál is)
STAMP = "%Y-%m-%d %H:%M:%S"
LOCAL_POLL_MS = 5 * 1000  # a jelző (· n nincs fent) és a változásfigyelés ilyen gyakran néz rá
IDLE_KEY = "data_sync_idle_s"  # Beállítások → Szinkronizálás: feltöltés ennyi nyugalom után
IDLE_CHOICES = (5, 10, 15, 30, 60)
DEFAULT_IDLE_S = 15


def download_seconds() -> int:
    """Automatikus szinkronnál ilyen gyakran néz rá a GitHubra (a másik gép változásai)."""
    value = load_settings().get(DOWNLOAD_KEY)
    return value if value in DOWNLOAD_CHOICES else DEFAULT_DOWNLOAD_S


def _flag(key: str) -> bool:
    return load_settings().get(key) is True


def idle_seconds() -> int:
    """Ennyi ideig változatlan, fel nem töltött módosítás után tölt fel magától."""
    value = load_settings().get(IDLE_KEY)
    return value if value in IDLE_CHOICES else DEFAULT_IDLE_S

COLORS = {"online": "#27AE60", "offline": "#7F8C8D", "error": "#DA4453", "busy": "#2980B9", "unset": "#7F8C8D"}
PAUSED_COLOR = "#E67E22"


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
        setup_sync_logging()
        self.window = window
        self.host = socket.gethostname()  # ez a gép (a commitokban is ez szerepel)
        self.repo: Path = window.ws.root
        # A dev csatorna külön ágra dolgozik, hogy ne keveredjen a telepítettel
        self.branch = "dev" if BUILD_CHANNEL == "dev" else "main"
        self.state = "unset"
        self.message = ""
        self._runner: _Runner | None = None
        self._quit_done = False
        # Felfüggesztés: csak erre a munkamenetre (a beállításhoz nem nyúl) – nincs
        # háttérszinkron és értesítés; a kézi „Szinkronizálás most” ilyenkor is megy.
        self.paused = False
        self.pause_action = QAction(self)
        self.pause_action.setCheckable(True)
        self.pause_action.toggled.connect(self.set_paused)
        settings = load_settings()
        self.events: list[list[str]] = [e for e in settings.get(LOG_KEY, []) if isinstance(e, list)]
        self.last_ok: str = settings.get(LAST_KEY, "") or ""
        last_down = settings.get(LAST_DOWN_KEY)
        self.last_download: list = last_down if isinstance(last_down, list) and len(last_down) == 3 else []

        self.indicator = QToolButton()
        self.indicator.setAutoRaise(True)
        self.indicator.setCursor(Qt.CursorShape.PointingHandCursor)
        self.indicator.clicked.connect(self.show_details)

        self._timer = QTimer(self)
        self._timer.setInterval(download_seconds() * 1000)
        self._run_kind = "manual"
        self._run_started = 0.0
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
                QTimer.singleShot(1500, lambda: self.start_sync(manual=False, kind="start"))
            else:
                QTimer.singleShot(1500, self.check_online)

    # ------------------------------------------------------------ állapot

    code_dir = BASE_DIR  # a program saját (kód)tárolója – oda adat nem mehet

    def auto_enabled(self) -> bool:
        return auto_enabled()

    def set_paused(self, on: bool) -> None:
        """Szinkron felfüggesztése / folytatása erre a munkamenetre."""
        if on == self.paused:
            return
        self.paused = on
        if self.pause_action.isChecked() != on:
            self.pause_action.blockSignals(True)
            self.pause_action.setChecked(on)
            self.pause_action.blockSignals(False)
        self._sig = None
        self._log("info", tr("sync.log.paused" if on else "sync.log.resumed"))
        self._refresh_indicator()
        self.state_changed.emit()
        if not on and self.configured() and auto_enabled():
            # Folytatáskor rögtön pótolja, ami közben kimaradt
            QTimer.singleShot(0, lambda: self.start_sync(manual=False, kind="resume"))

    def _refresh_pause_action(self) -> None:
        usable = self.configured() and auto_enabled()
        self.pause_action.setEnabled(usable or self.paused)
        self.pause_action.setText(tr("sync.pause.resume" if self.paused else "sync.pause.pause"))
        self.pause_action.setIcon(QIcon.fromTheme(
            "media-playback-start" if self.paused else "media-playback-pause"))
        if usable or self.paused:
            tip = tr("sync.pause.resume_tip" if self.paused else "sync.pause.pause_tip")
        else:
            tip = tr("sync.pause.unavailable_tip")
        self.pause_action.setToolTip(tip)

    def set_auto(self, on: bool) -> None:
        _set_setting(AUTO_KEY, on)

    idle_choices = IDLE_CHOICES
    download_choices = DOWNLOAD_CHOICES

    def download_seconds(self) -> int:
        return download_seconds()

    def set_download_seconds(self, seconds: int) -> None:
        if seconds in DOWNLOAD_CHOICES:
            _set_setting(DOWNLOAD_KEY, seconds)
            self._timer.setInterval(seconds * 1000)

    def flag(self, name: str) -> bool:
        return _flag({"verbose": VERBOSE_KEY, "toast": TOAST_KEY}[name])

    def set_flag(self, name: str, on: bool) -> None:
        _set_setting({"verbose": VERBOSE_KEY, "toast": TOAST_KEY}[name], on)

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
        QTimer.singleShot(0, lambda: self.start_sync(manual=False, kind="connect"))
        return True, ""

    def configured(self) -> bool:
        return data_sync.is_initialized(self.repo) and bool(data_sync.remote_url(self.repo))

    @property
    def busy(self) -> bool:
        return self._runner is not None

    def _log(self, kind: str, text: str, to_file: bool = True) -> None:
        """kind: ok / info / error – az ablak eseménylistájába (és a beállításokba)."""
        if to_file:
            _flog.log(logging.ERROR if kind == "error" else logging.INFO, text.replace("\n", " | "))
        stamp = datetime.now().strftime(STAMP)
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
        color = COLORS[self.state]
        if self.paused and self.state in ("online", "offline"):
            dot, color = "⏸", PAUSED_COLOR
            texts[self.state] = tr("sync.state.paused") + (
                f" · {tr('sync.state.pending', n=str(pending))}" if pending else "")
        self.indicator.setText(f"{dot} {texts[self.state]}")
        self.indicator.setStyleSheet(f"color: {color}; padding: 0 6px;")
        self._refresh_pause_action()
        tip = [tr("sync.tip.click")]
        if self.paused:
            tip.insert(0, tr("sync.tip.paused"))
        if self.last_ok:
            tip.insert(0, tr("sync.tip.last", time=self.last_ok))
        if self.configured() and not self.busy:
            who, when = self.last_remote_upload()
            line = tr("sync.tip.where", branch=self.branch_label(), host=self.host)
            if who:
                line += " · " + tr("sync.tip.last_upload", host=who, time=when[11:16] if len(when) >= 16 else when)
            tip.insert(0, line)
        if self.message and self.state in ("error", "offline"):
            tip.insert(0, self.message.splitlines()[0])
        self.indicator.setToolTip("\n".join(tip))

    def branch_label(self) -> str:
        return tr("sync.branch.main" if self.branch == "main" else "sync.branch.dev", branch=self.branch)

    def last_remote_upload(self) -> tuple[str, str]:
        """Ki és mikor töltötte fel a GitHubon lévő legutóbbi állapotot (a legutóbbi letöltés szerint)."""
        if not self.configured():
            return "", ""
        return last_upload(self.repo, f"origin/{self.branch}")

    # ------------------------------------------------------------ műveletek

    def _run(self, fn, done, *args, quiet: bool = False) -> bool:
        """quiet: csendes háttérművelet (pl. kapcsolat-ellenőrzés) – a jelző nem vált
        „Szinkronizálás…”-ra, hogy ne tűnjön szinkronnak, ami nem az."""
        if self._runner is not None:
            return False
        self._runner = _Runner()  # szülő nélkül: a szál akkor is biztonságosan jelezhet
        self._runner.finished.connect(lambda result: self._finished(done, result))
        if not quiet:
            self._set_state("busy")
        self._runner.start(fn, *args)
        return True

    def _finished(self, done, result) -> None:
        self._runner = None
        done(result)

    def _periodic(self) -> None:
        """Időzítve (download_seconds): automatikus szinkronnál teljes szinkron (a másik gép
        változásai is lejönnek), különben csak az elérhetőség ellenőrzése."""
        if self.paused:
            return  # felfüggesztve: csendben marad (a jelző a helyi állapotot így is mutatja)
        if auto_enabled():
            self.start_sync(manual=False, kind="timer")
        else:
            self.check_online()

    def _poll_local(self) -> None:
        """15 mp-enként: a jelző frissítése; automatikus szinkronnál, ha a fel nem töltött
        módosítás IDLE_UPLOAD_S óta nem változott (befejezted a szerkesztést), feltöltés."""
        if not self.configured() or self.busy:
            return
        self._refresh_indicator()
        if self.paused or not auto_enabled() or self.state == "error":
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
            self.start_sync(manual=False, kind="idle")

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

        self._run(data_sync.check_online, done, self.repo, quiet=True)

    def start_sync(self, manual: bool, kind: str | None = None) -> None:
        """Teljes szinkron a háttérben. Kézi indításnál előbb beköt (cím), és a jobb oldali
        nyitott projekt mentetlen módosításairól kérdez."""
        if self.paused and not manual:
            return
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
            text = tr("sync.log.skipped_unsaved", kind=tr(f"sync.kind.{kind or 'auto'}"))
            if _flag(VERBOSE_KEY):
                self._log("info", text)
            else:
                _flog.info(text)
            return  # háttérben: mentetlen szerkesztés alatt nem töltünk le – később újra
        self._run_kind = "manual" if manual else (kind or "auto")
        _flog.info(tr("sync.log.start", kind=tr(f"sync.kind.{self._run_kind}")))
        self._run_started = time.monotonic()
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
        self.last_ok = datetime.now().strftime(STAMP)
        _set_setting(LAST_KEY, self.last_ok)
        if result.downloaded and result.uploaded:
            text = tr("main.sync.done_both")
        elif result.downloaded:
            text = tr("main.sync.done_down")
        elif result.uploaded:
            text = tr("main.sync.done")
        else:
            text = tr("main.sync.no_changes")
        verbose, toast_all = _flag(VERBOSE_KEY), _flag(TOAST_KEY)
        kind = tr(f"sync.kind.{self._run_kind}")
        seconds = f"{time.monotonic() - self._run_started:.1f}".replace(".", ",")
        line = tr("sync.log.run", kind=kind, text=text, s=seconds)
        if verbose:
            self._log("ok", line)
        else:
            _flog.info(line)  # a naplófájlba minden kör bekerül

        # Mi ment fel / mi jött le – emberi nyelven (change_summary), a naplóba és az eseményekbe
        source = ", ".join(result.sources) or tr("sync.other_machine")
        if result.uploaded and result.sent:
            self._log("ok", tr("sync.log.sent", host=self.host, title=title_for(result.sent)) + "\n"
                      + "\n".join(f"• {x}" for x in result.sent), to_file=False)
            for x in result.sent:
                _flog.info(f"  ↑ {x}")
        if result.downloaded and result.changes:
            self._log("ok", tr("sync.log.received", source=source, title=title_for(result.changes)) + "\n"
                      + "\n".join(f"• {x}" for x in result.changes), to_file=False)
            for x in result.changes:
                _flog.info(f"  ↓ ({source}) {x}")
            self.last_download = [self.last_ok, source, result.changes[:200]]
            _set_setting(LAST_DOWN_KEY, self.last_download)
        if (result.downloaded or result.uploaded) and not verbose \
                and not (result.uploaded and result.sent) and not (result.downloaded and result.changes):
            self._log("ok", text, to_file=False)  # nincs konkrétabb összefoglaló
        self._set_state("online")

        # Felugró: letöltésnél a gép és a cím; egyébként a szokásos
        if result.downloaded and result.changes:
            toast = f"{source}: {title_for(result.changes, 90)}"
        else:
            toast = text
        if self.paused and not manual:
            return  # felfüggesztve: nincs felugró értesítés
        if toast_all:
            self.window.show_toast(tr("sync.toast.run", kind=kind, text=toast))
        elif manual or result.downloaded:
            self.window.show_toast(toast)

    def _ask_conflict(self, conflicts: list[str]) -> bool | None:
        """True: az itteni marad, False: a másik gépé, None: később. Az ablak emberi nyelven
        mutatja, mi változott a két oldalon, melyik gépen és mikor."""
        from ..core.change_summary import ConflictInfo, SideInfo, conflict_info
        from .conflict_dialog import ConflictDialog

        try:
            info = conflict_info(self.repo, conflicts)
        except Exception:  # noqa: BLE001 – a részletek hibája ne akassza meg a döntést
            _flog.exception("Ütközés-részletek nem olvashatók")
            info = ConflictInfo(SideInfo(), SideInfo(), list(conflicts), list(conflicts))
        _flog.info(tr("sync.log.conflict", items="; ".join(info.items)))
        return ConflictDialog(info, self.host, self.window).exec_choice()

    def sync_on_quit(self) -> None:
        """Kilépéskor (automatikus szinkronnál): gyors feltöltés, egyszer. Rövid ideig
        vár – ha nincs hálózat, a helyi mentés megmarad, a következő indításkor felmegy."""
        if self._quit_done or not auto_enabled() or not self.configured():
            return
        if self.paused and not self._confirm_quit_upload():
            self._quit_done = True
            return
        self._quit_done = True
        self._timer.stop()
        self._local_timer.stop()
        self.window.statusBar().showMessage(tr("sync.state.uploading_quit"))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        # Tálcaikonból kilépve az ablak rejtett, az állapotsor nem látszik: ilyenkor
        # rendszer-értesítés (KDE) mutatja a szinkronizálást.
        hidden = not self.window.isVisible()
        note_id = 0
        if hidden:
            note_id = notify(tr("sync.notify.title"), tr("sync.state.uploading_quit"), timeout_ms=0)
        QApplication.processEvents()
        try:
            result = data_sync.upload_only(self.repo, self.branch)
        finally:
            QApplication.restoreOverrideCursor()
        if result.ok:
            if result.uploaded:
                self.last_ok = datetime.now().strftime(STAMP)
                _set_setting(LAST_KEY, self.last_ok)
                self._log("ok", tr("sync.log.quit_upload"))
            if hidden:
                notify(
                    tr("sync.notify.title"),
                    tr("sync.log.quit_upload") if result.uploaded else tr("sync.notify.nothing"),
                    replace_id=note_id,
                )
        else:
            error = result.message.splitlines()[0]
            self._log("error", tr("sync.log.quit_failed", error=error))
            if hidden:
                notify(
                    tr("sync.notify.title"),
                    tr("sync.log.quit_failed", error=error),
                    replace_id=note_id,
                    icon="dialog-warning",
                    timeout_ms=10000,
                )

    def _confirm_quit_upload(self) -> bool:
        """Felfüggesztve, kilépéskor: ha van fel nem töltött változás, megkérdezi, feltöltse-e.
        False: nem tölt fel (a változások helyben maradnak, a következő indításkor felmennek)."""
        dirty, ahead = data_sync.local_status(self.repo, self.branch)
        pending = dirty + ahead
        if not pending:
            return False
        box = QMessageBox(self.window)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(tr("sync.pause.quit_title"))
        box.setText(tr("sync.pause.quit_text", n=str(pending)))
        box.setInformativeText(tr("sync.pause.quit_info"))
        upload = box.addButton(tr("sync.pause.quit_upload"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("sync.pause.quit_keep"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(upload)
        box.exec()
        if box.clickedButton() is upload:
            return True
        self._log("info", tr("sync.log.quit_skipped"))
        return False

    # ------------------------------------------------------------ részletek ablak

    def show_details(self) -> None:
        SyncStatusDialog(self, self.window).exec()


class SyncStatusDialog(QDialog):
    def __init__(self, controller: DataSyncController, parent: QWidget) -> None:
        super().__init__(parent)
        self.c = controller
        self.setWindowTitle(tr("sync.dialog.title"))
        # Akkora, hogy az eseménylista is kényelmesen elférjen (a felhasználó
        # kézzel ennyire húzta szét); kis képernyőn a rendelkezésre álló
        # terület 90%-a a felső határ.
        width, height = 780, 640
        screen = parent.screen() if parent is not None else None
        if screen is not None:
            avail = screen.availableGeometry()
            width = min(width, int(avail.width() * 0.9))
            height = min(height, int(avail.height() * 0.9))
        self.resize(width, height)
        self.setMinimumSize(560, 460)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.host_label = QLabel(controller.host)
        self.branch_label = QLabel(controller.branch_label())
        self.uploader_label = QLabel()
        self.state_label = QLabel()
        self.url_label = QLabel()
        self.url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.last_label = QLabel()
        self.pending_label = QLabel()
        self.message_label = QLabel()
        self.message_label.setWordWrap(True)
        form.addRow(tr("sync.dialog.this_host"), self.host_label)
        form.addRow(tr("sync.dialog.branch"), self.branch_label)
        form.addRow(tr("sync.dialog.state"), self.state_label)
        form.addRow(tr("sync.dialog.url"), self.url_label)
        form.addRow(tr("sync.dialog.last"), self.last_label)
        form.addRow(tr("sync.dialog.last_upload"), self.uploader_label)
        form.addRow(tr("sync.dialog.pending"), self.pending_label)
        form.addRow("", self.message_label)
        layout.addLayout(form)

        self.auto_check = QCheckBox(tr("sync.dialog.auto"))
        self.auto_check.setToolTip(tr("sync.dialog.auto_tip"))
        self.auto_check.setChecked(auto_enabled())
        self.auto_check.toggled.connect(lambda on: _set_setting(AUTO_KEY, on))
        layout.addWidget(self.auto_check)

        # Legutóbb letöltve: mi jött a másik gépről (emberi nyelven)
        self.down_title = QLabel()
        self.down_title.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.down_title)
        self.down_list = QListWidget()
        self.down_list.setMaximumHeight(110)
        self.down_list.setWordWrap(True)
        self.down_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.down_list)

        layout.addWidget(QLabel(f"<b>{tr('sync.dialog.events')}</b>"))
        self.events = QListWidget()
        # Hosszú sorok tördelése vízszintes görgetés helyett
        self.events.setWordWrap(True)
        self.events.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.events.setMinimumHeight(140)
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
        color = PAUSED_COLOR if c.paused and c.state in ("online", "offline") else COLORS[c.state]
        self.state_label.setText(f"<span style='color:{color}'>{c.indicator.text()}</span>")
        self.url_label.setText(data_sync.remote_url(c.repo) if configured else tr("sync.dialog.no_url"))
        self.last_label.setText(c.last_ok or "–")
        who, when = c.last_remote_upload() if configured and not c.busy else ("", "")
        self.uploader_label.setText(f"{who}, {when}" if who else "–")
        dirty, ahead = data_sync.local_status(c.repo, c.branch) if configured else (0, 0)
        self.pending_label.setText(tr("sync.dialog.pending_value", dirty=str(dirty), ahead=str(ahead)))
        show_msg = c.state in ("error", "offline") and bool(c.message)
        self.message_label.setText(f"<span style='color:{COLORS['error']}'>{c.message}</span>" if show_msg else "")
        self.message_label.setVisible(show_msg)
        self.sync_button.setEnabled(not c.busy)
        self.url_button.setEnabled(not c.busy)
        self.down_list.clear()
        if c.last_download:
            stamp, source, lines = c.last_download
            self.down_title.setText(f"<b>{tr('sync.dialog.last_download')}</b> – {source}, {stamp}")
            for line in lines:
                self.down_list.addItem(f"• {line}")
        else:
            self.down_title.setText(f"<b>{tr('sync.dialog.last_download')}</b> – {tr('sync.dialog.nothing_yet')}")
        self.down_list.setVisible(bool(c.last_download))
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
