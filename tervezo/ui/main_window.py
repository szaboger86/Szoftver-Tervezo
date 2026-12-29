# - FIGYELEM!: Az alkalmazás neve (címsoron lévő) a translation_ui -ből jön
from __future__ import annotations

import tempfile
import zipfile
from datetime import date
from pathlib import Path

from config import ICON_PATH
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QIcon, QTextDocumentFragment
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QSystemTrayIcon,
    QToolBar,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)
from settings.settings import (
    SettingsDialog,
    get_card_status_style,
    get_close_to_tray,
    get_project_view_mode,
    get_splitter_sizes,
    get_trash_auto_purge_enabled,
    get_trash_retention_days,
    save_splitter_sizes,
)
from settings.translations import language_signal, tr
from tervezo.core.migrate_covers import migrate_absolute_covers

from ..core.models import TaskStatus
from ..core.storage import Storage
from ..core.workspace import Workspace
from .about_dialog import AboutDialog
from .data_sync_ui import DataSyncController
from .flow_layout import FlowLayout
from .in_progress_task_label import InProgressTaskLabel
from .kuka_window import KukaWindow
from .log_dialog import LogDialog
from .new_project_dialog import NewProjectDialog
from .project_dialog import DOCUMENTS_TAB_INDEX, ProjectDetailsWidget, ProjectDialog
from .status_legend_widget import StatusLegendWidget
from .task_overview_popup import TaskOverviewPopup
from .toast_notification import ToastNotification

from .widgets import ProjectCard, ProjectPickerDialog


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._log_dialog: LogDialog | None = None
        self._kuka_window: KukaWindow | None = None
        self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(
            1100, 720
        )  # Ha valamiért a showMaximized() nem működik, legalább legyen egy normális kezdeti méret.

        self.storage = Storage()
        self.ws = Workspace()
        self.ws.ensure()
        self.ws.ensure_default_project()
        self._auto_purge_trash()

        self._build_ui()
        self._build_menu()
        self._build_toolbar()
        self._apply_status_style(initial=True)
        self._build_status_bar()
        self.retranslate_ui()

        self._apply_view_mode_visibility()

        self.reload_cards()

        self.reload_cards()

        self._force_quit = False
        self._build_tray_icon()

        language_signal.changed.connect(self._on_language_changed)

    # ---------- Kuka (trash) ----------
    def _auto_purge_trash(self) -> None:
        """Induláskor hívva: a Beállításokban engedélyezett auto-purge esetén
        véglegesen eltávolítja a megőrzési időnél régebbi, kukába dobott
        projekteket/profilokat/feladatokat - mindhárom szinten ugyanazzal
        a megőrzési idővel (settings.get_trash_retention_days())."""
        if not get_trash_auto_purge_enabled():
            return

        self.storage.purge_all_trash(
            self.ws.projects_dir, max_age_days=get_trash_retention_days()
        )

    def open_kuka_window(self) -> None:
        if self._kuka_window is None:
            self._kuka_window = KukaWindow(
                self.storage, self.ws, self, on_restored=self._on_kuka_restored
            )
            self._kuka_window.destroyed.connect(self._on_kuka_window_destroyed)
        else:
            self._kuka_window.reload_all()
        self._kuka_window.show()
        self._kuka_window.raise_()
        self._kuka_window.activateWindow()

    def _on_kuka_window_destroyed(self) -> None:
        self._kuka_window = None

    def _on_kuka_restored(self, project_dir: Path) -> None:
        """A Kuka ablak Visszaállítás gombja hívja - a kártyarács mindig
        frissül (pl. visszaállított projekt újra megjelenjen), az oldalsáv
        pedig csak akkor, ha épp az érintett projektet mutatja (és csak a
        feladat-/profil-listát frissítjük, a naplót/áttekintést és a
        mentetlen-változás alapállapotot nem bántjuk, nehogy elvesszen egy
        el nem mentett szerkesztés)."""
        self.reload_cards()

        details = getattr(self, "_sidebar_details", None)
        if details is None or details.project.path != project_dir:
            return
        details.tasks = self.storage.read_tasks(
            project_dir, profile=details.active_profile
        )
        details._reload_tasks()
        details._reload_profile_switcher()

    # ---------- UI ----------
    def _build_ui(self) -> None:
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("CardsScroll")
        self.scroll_area.setWidgetResizable(True)

        self.cards_container = QWidget()
        self.cards_container.setObjectName("CardsContainer")
        self.flow_layout = FlowLayout(self.cards_container, margin=12, spacing=12)

        self.scroll_area.setWidget(self.cards_container)

        # --- Jobb oldali panel: ide kerül a ProjectDetailsWidget,
        # ha a Beállításokban "Oldalsáv" nézetmód van kiválasztva ---
        self.details_panel = QWidget()
        self.details_layout = QVBoxLayout(self.details_panel)
        self.details_layout.setContentsMargins(0, 0, 0, 0)
        self._reset_sidebar_placeholder()

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.scroll_area)
        self.splitter.addWidget(self.details_panel)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)

        saved_sizes = get_splitter_sizes()
        if saved_sizes:
            self.splitter.setSizes(saved_sizes)
        else:
            # Alapból keskenyebb oldalsáv, mint korábban (650/450 helyett)
            self.splitter.setSizes([800, 300])

        self.splitter.splitterMoved.connect(self._on_splitter_moved)

        # --- Eszköztár alatti sáv: aktuálisan folyamatban lévő projekt ---
        self.in_progress_bar = QWidget()
        self.in_progress_bar.setObjectName("InProgressBar")
        self.in_progress_bar.setFixedHeight(28)
        bar_layout = QHBoxLayout(self.in_progress_bar)
        bar_layout.setContentsMargins(8, 4, 8, 4)

        self.top_in_progress_label = InProgressTaskLabel(self.storage, self.ws, self)
        self.top_in_progress_label.project_open_requested.connect(
            self._open_project_in_dialog
        )
        bar_layout.addStretch(1)
        bar_layout.addWidget(self.top_in_progress_label)
        bar_layout.addStretch(1)
        self.top_in_progress_label.refresh()

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)

        central_widget = QWidget()
        central_layout = QVBoxLayout(central_widget)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(self.in_progress_bar)
        central_layout.addWidget(separator)
        central_layout.addWidget(self.splitter)

        self.setCentralWidget(central_widget)

        self.status_legend = StatusLegendWidget(self)
        self.status_legend.closed.connect(self._on_status_legend_closed)
        # A pozíció (ha nincs elmentett) az alsó sarokhoz igazodik – ezt csak
        # azután érdemes véglegesíteni, hogy a MainWindow felvette a végleges
        # (pl. maximalizált) méretét, ezért egy körrel később futtatjuk.
        QTimer.singleShot(0, self.status_legend._clamp_into_parent)
        self.toast = ToastNotification(self)

    def _reset_sidebar_placeholder(self) -> None:
        self._sidebar_details = None

        while self.details_layout.count():
            item = self.details_layout.takeAt(0)
            if item is None:
                continue
            w = item.widget()
            if w:
                w.deleteLater()

        placeholder = QLabel(tr("main.sidebar.placeholder"))
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setWordWrap(True)
        self.details_layout.addWidget(placeholder)

    def _apply_view_mode_visibility(self) -> None:
        """A jobb oldali panel csak 'sidebar' nézetmódban látszódjon."""
        is_sidebar_mode = get_project_view_mode() == "sidebar"
        self.details_panel.setVisible(is_sidebar_mode)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "status_legend"):
            self.status_legend._clamp_into_parent()
        if hasattr(self, "toast"):
            self.toast.reposition()

    def _on_splitter_moved(self, _pos: int, _index: int) -> None:
        # Csak akkor mentjük el, ha ténylegesen látszik az oldalsáv –
        # dialog módban a panel el van rejtve, nem akarjuk elmenteni
        # egy "összement" (0 széles) állapotot.
        if self.details_panel.isVisible():
            save_splitter_sizes(self.splitter.sizes())

    # ---------- Menü ----------
    def _build_menu(self):
        # A menüben a szövegek a retranslate_ui() metódusban kerülnek beállításra.

        # --- Menüsáv és Fájl menü
        self.file_menu = self.menuBar().addMenu("")

        self.new_project_action = QAction(QIcon.fromTheme("document-new"), "", self)
        self.new_project_action.triggered.connect(self.new_project)
        self.file_menu.addAction(self.new_project_action)

        self.file_menu.addSeparator()

        self.add_document_action = QAction(
            QIcon.fromTheme("document-open-recent"), "", self
        )
        self.add_document_action.triggered.connect(self.add_document_from_menu)
        self.file_menu.addAction(self.add_document_action)

        # --- Megnyitás / Mentés / Beállítások
        self.open_action = QAction(QIcon.fromTheme("document-open"), "", self)
        self.open_action.triggered.connect(self.import_workspace)
        self.file_menu.addAction(self.open_action)

        self.save_action = QAction(QIcon.fromTheme("document-save"), "", self)
        self.save_action.triggered.connect(self.export_workspace)
        self.file_menu.addAction(self.save_action)

        self.file_menu.addSeparator()

        self.upload_data_action = QAction(QIcon.fromTheme("cloud-upload"), "", self)
        self.upload_data_action.triggered.connect(self.sync_data)
        self.file_menu.addAction(self.upload_data_action)

        # --- Beállítások
        self.settings_action = QAction(QIcon.fromTheme("preferences-system"), "", self)
        self.settings_action.triggered.connect(lambda: self.open_settings())
        self.file_menu.addAction(self.settings_action)

        self.file_menu.addSeparator()

        # --- Kilépés
        self.quit_action = QAction(QIcon.fromTheme("application-exit"), "", self)
        self.quit_action.triggered.connect(self._quit_app)
        self.file_menu.addAction(self.quit_action)

        # --- Eszközök menü
        self.tools_menu = self.menuBar().addMenu("")

        self.log_action = QAction(QIcon.fromTheme("utilities-log-viewer"), "", self)
        self.log_action.triggered.connect(self.open_log_dialog)
        self.tools_menu.addAction(self.log_action)

        self.migrate_covers_action = QAction(QIcon.fromTheme("edit-copy"), "", self)
        self.migrate_covers_action.triggered.connect(self.run_migrate_covers)
        self.tools_menu.addAction(self.migrate_covers_action)

        self.kuka_menu_action = QAction(QIcon.fromTheme("user-trash"), "", self)
        self.kuka_menu_action.triggered.connect(self.open_kuka_window)
        self.tools_menu.addAction(self.kuka_menu_action)

        # --- Súgó menü
        self.help_menu = self.menuBar().addMenu(tr("main.menu.help"))

        self.help_topics_action = QAction(
            QIcon.fromTheme("help-contents"), tr("main.action.help_topics"), self
        )
        self.help_topics_action.setShortcut("Shift+F1")
        self.help_topics_action.triggered.connect(self.open_help)
        self.help_menu.addAction(self.help_topics_action)
        self.help_menu.addSeparator()

        self.about_action = QAction(
            QIcon.fromTheme("help-about"), tr("main.action.about"), self
        )
        self.about_action.triggered.connect(self.open_about)
        self.help_menu.addAction(self.about_action)

    # --- Tálcaikon
    def _build_tray_icon(self) -> None:
        self.tray_icon = QSystemTrayIcon(QIcon(str(ICON_PATH)), self)
        self.tray_icon.setToolTip(tr("main.window_title"))

        self.tray_menu = QMenu()
        self.tray_menu.aboutToShow.connect(self._rebuild_tray_menu)
        self.tray_icon.setContextMenu(self.tray_menu)

        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_main_window()

    def _show_main_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _rebuild_tray_menu(self) -> None:
        self.tray_menu.clear()

        open_action = self.tray_menu.addAction(tr("main.tray.open"))
        open_action.triggered.connect(self._show_main_window)

        self.tray_menu.addSeparator()

        self._add_task_submenu(
            tr("main.tray.in_progress"), TaskStatus.IN_PROGRESS, tab_index=2
        )
        self._add_task_submenu(tr("main.tray.next"), TaskStatus.PENDING, tab_index=1)

        self.tray_menu.addSeparator()

        quit_action = self.tray_menu.addAction(tr("main.action.quit"))
        quit_action.triggered.connect(self._quit_app)

    def _add_task_submenu(self, title: str, status: TaskStatus, tab_index: int) -> None:
        submenu = self.tray_menu.addMenu(title)
        found_any = False

        for project_dir in self.storage.list_projects(self.ws.projects_dir):
            project = self.storage.read_project(project_dir)
            tasks = [
                t
                for t in self.storage.read_tasks(project_dir)
                if t.status == status and t.deleted_at is None
            ]
            if not tasks:
                continue

            found_any = True
            project_menu = submenu.addMenu(project.name)
            for task in tasks:
                plain_text = QTextDocumentFragment.fromHtml(task.html).toPlainText()
                action = project_menu.addAction(plain_text or "…")
                action.triggered.connect(
                    lambda checked=False,
                    p=project_dir,
                    i=tab_index: self._open_project_in_dialog(p, i)
                )

        if not found_any:
            empty_action = submenu.addAction(tr("main.tray.empty"))
            empty_action.setEnabled(False)

    def _add_readonly_menu_label(self, menu: QMenu, text: str) -> None:
        """Csak megjelenítő, nem kattintható menütétel – jól olvasható, egyedi színnel."""
        label = QLabel(text)
        label.setStyleSheet("padding: 4px 24px; color: palette(text);")
        label.setWordWrap(True)

        action = QWidgetAction(menu)
        action.setDefaultWidget(label)
        action.setEnabled(False)  # kattintásra reagáljon-e: nem
        menu.addAction(action)

    def _quit_app(self) -> None:
        self.data_sync.sync_on_quit()
        self._force_quit = True
        self.tray_icon.hide()
        app = QApplication.instance()
        assert app is not None
        app.quit()

    def closeEvent(self, event) -> None:
        if self._force_quit or not get_close_to_tray():
            # Csak akkor tényleges kilépés (nem tálcára-küldés), itt kell
            # rákérdezni az esetlegesen nyitott, mentetlen oldalsáv-tartalomra
            # — tálcára küldéskor ("close_to_tray") az app életben marad,
            # a nyitott projekt is megmarad, nincs mit elveszíteni.
            if not self._sidebar_confirm_discard():
                self._force_quit = False
                event.ignore()
                return
            self.data_sync.sync_on_quit()
            self.tray_icon.hide()
            event.accept()
            return

        event.ignore()
        self.hide()
        self.tray_icon.showMessage(
            tr("main.window_title"),
            tr("main.tray.minimized_message"),
            QSystemTrayIcon.MessageIcon.Information,
            2000,
        )

    # --- Tálcaikon: vége --------

    def open_log_dialog(self) -> None:
        if self._log_dialog is None:
            self._log_dialog = LogDialog(self)
            self._log_dialog.destroyed.connect(self._on_log_dialog_destroyed)
        self._log_dialog.show()
        self._log_dialog.raise_()
        self._log_dialog.activateWindow()

    def run_migrate_covers(self) -> None:
        migrated = migrate_absolute_covers(self.ws.projects_dir)

        if not migrated:
            QMessageBox.information(
                self,
                tr("main.migrate_covers.title"),
                tr("main.migrate_covers.none_found_text"),
            )
            return

        QMessageBox.information(
            self,
            tr("main.migrate_covers.title"),
            tr("main.migrate_covers.done_text").format(names="\n".join(migrated)),
        )

        self.reload_cards()

    def _on_log_dialog_destroyed(self) -> None:
        self._log_dialog = None

    def open_help(self, key: str | None = None) -> None:
        from .help_topics import show_help

        show_help(self, key)

    def open_about(self) -> None:
        dialog = AboutDialog(self)
        dialog.exec()

    def open_settings(self, page: str | None = None) -> None:
        dialog = SettingsDialog(self, projects_dir=self.ws.projects_dir,
                                sync_controller=self.data_sync, start_page=page)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Nézetmód-váltás után egyszerűbb, ha a sidebar visszaáll
            # placeholder állapotba, mint egy régi módban nyitott
            # tartalmat mutatni tovább.

            self._reset_sidebar_placeholder()
            self._apply_view_mode_visibility()
            self._apply_status_style()
            self.reload_cards()

    def _build_toolbar(self) -> None:
        self.toolbar = QToolBar("", self)
        self.toolbar.setMovable(False)
        self.addToolBar(self.toolbar)

        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)

        self.act_new_project_toolbar = QAction(
            QIcon.fromTheme("document-new"), "", self
        )
        self.act_new_project_toolbar.triggered.connect(self.new_project)
        self.toolbar.addAction(self.act_new_project_toolbar)

        self.act_show_status_legend = QAction(QIcon.fromTheme("view-visible"), "", self)
        self.act_show_status_legend.triggered.connect(self._show_status_legend)
        self.act_show_status_legend.setVisible(
            False
        )  # csak akkor látszik, ha a legend el van rejtve
        self.toolbar.addAction(self.act_show_status_legend)

        self.toolbar.addSeparator()

        self.act_show_kuka = QAction(QIcon.fromTheme("user-trash"), "", self)
        self.act_show_kuka.triggered.connect(self.open_kuka_window)
        self.toolbar.addAction(self.act_show_kuka)

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("main.window_title"))

        self.file_menu.setTitle(tr("main.menu.file"))
        self.new_project_action.setText(tr("main.action.new_project"))
        self.add_document_action.setText(tr("main.action.add_document"))

        self.open_action.setText(tr("main.action.import_workspace"))
        self.save_action.setText(tr("main.action.export_workspace"))

        self.upload_data_action.setText(tr("main.action.upload_data"))

        self.settings_action.setText(tr("main.action.settings"))
        self.quit_action.setText(tr("main.action.quit"))
        self.tools_menu.setTitle(tr("main.menu.tools"))
        self.log_action.setText(tr("main.action.open_log"))
        self.kuka_menu_action.setText(tr("main.menu.tools.kuka"))
        self.about_action.setText(tr("main.action.about"))
        self.help_topics_action.setText(tr("main.action.help_topics"))

        self.toolbar.setWindowTitle(tr("main.toolbar.name"))
        self.act_new_project_toolbar.setText(tr("main.action.new_project_toolbar"))
        self.next_task_label.setText(tr("main.status_bar.next_task"))

        self.act_show_status_legend.setText(tr("main.action.show_status_legend"))
        self.status_legend.retranslate_ui()

        self.act_show_kuka.setText(tr("main.action.show_kuka"))

        self.migrate_covers_action.setText(tr("main.action.migrate_covers"))

        self.in_progress_label.refresh()
        self.top_in_progress_label.refresh()

    def _build_status_bar(self) -> None:
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        # "Folyamatban: <Projekt> - <Feladat>" — projektfüggetlen, ciklikusan
        # lapozó widget, csak akkor látszik, ha van IN_PROGRESS feladat.
        self.in_progress_label = InProgressTaskLabel(self.storage, self.ws, self)
        self.in_progress_label.project_open_requested.connect(
            self._open_project_in_dialog
        )
        self.status_bar.addPermanentWidget(self.in_progress_label)
        self.in_progress_label.refresh()

        self.next_task_label = QLabel()
        self.next_task_label.setObjectName("NextTaskLabel")
        self.next_task_label.setStyleSheet("padding: 2px 8px; border-radius: 4px;")
        self.next_task_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_task_label.mousePressEvent = self._show_task_overview_popup

        self.status_bar.addPermanentWidget(self.next_task_label)

        # Adatszinkron: Online / Offline jelző a bal oldalon (kattintásra részletek, hibák)
        self.data_sync = DataSyncController(self)
        self.status_bar.addWidget(self.data_sync.indicator)
        # Eszköztár: Szinkron felfüggesztése / folytatása (erre a munkamenetre)
        self.toolbar.addSeparator()
        self.toolbar.addAction(self.data_sync.pause_action)

    def _show_task_overview_popup(self, event) -> None:
        popup = TaskOverviewPopup(self.storage, self.ws, self)
        popup.project_open_requested.connect(self._open_project_in_dialog)
        popup.task_changed.connect(self.in_progress_label.refresh)
        popup.task_changed.connect(self.top_in_progress_label.refresh)

        # A popup a shadow számára margót tartalmaz a látható kártya körül,
        # ezért a pozíciót ezzel a margóval korrigáljuk, hogy a kártya
        # vizuálisan ugyanoda kerüljön, mint a margó bevezetése előtt.
        margin = popup.SHADOW_MARGIN
        pos = self.next_task_label.mapToGlobal(self.next_task_label.rect().topRight())
        pos.setX(pos.x() - popup.sizeHint().width() + margin)
        pos.setY(pos.y() - popup.sizeHint().height() + margin)
        popup.move(pos)
        popup.show()

    def _apply_status_style(self, initial: bool = False) -> None:
        """A kártya-státusz beállításhoz igazítja a lebegő színmagyarázót.

        'label' módban (pötty + felirat) a panel felesleges: elrejtjük, és az
        eszköztáros visszahozó gomb is eltűnik. 'dot' módban a panel látszik.
        """
        if get_card_status_style() == "label":
            self.status_legend.hide()
            self.act_show_status_legend.setVisible(False)
        elif initial or not self.act_show_status_legend.isVisible():
            # Ha a felhasználó korábban maga zárta be (gomb látszik), azt nem
            # nyitjuk vissza; különben megjelenítjük.
            self.status_legend.show_and_raise()
            self.act_show_status_legend.setVisible(False)

    def _on_status_legend_closed(self) -> None:
        self.act_show_status_legend.setVisible(True)

    def _show_status_legend(self) -> None:
        self.status_legend.show_and_raise()
        self.act_show_status_legend.setVisible(False)

    # ---------- Nyelv ----------
    def _on_language_changed(self, _lang_code: str) -> None:
        self.retranslate_ui()
        self.reload_cards()

    def show_toast(self, message: str) -> None:
        self.toast.show_message(message)

    # ---------- Kártyák ----------
    def reload_cards(self) -> None:
        if hasattr(self, "in_progress_label"):
            self.in_progress_label.refresh()
        if hasattr(self, "top_in_progress_label"):
            self.top_in_progress_label.refresh()

        while self.flow_layout.count():
            item = self.flow_layout.takeAt(0)
            widget = item.widget() if item else None
            if widget:
                widget.deleteLater()

        for project_dir in self.storage.list_projects(self.ws.projects_dir):
            project = self.storage.read_project(project_dir)
            card = ProjectCard(project)
            # A projektablak modális eseményciklust indít. Ha közvetlenül a
            # kártya egéreseményéből nyitnánk meg, a Mentés közben futó
            # reload_cards() deleteLater()-rel törölhetné azt a kártyát,
            # amelynek natív egéreseménye még nem ért véget. A sorba állított
            # kapcsolat csak az aktuális egéresemény teljes lefutása után
            # hívja meg az open_project metódust.
            card.clicked.connect(
                self.open_project,
                Qt.ConnectionType.QueuedConnection,
            )
            self.flow_layout.addWidget(card)

    def open_project(self, project_dir: Path) -> None:
        if get_project_view_mode() == "sidebar":
            self._open_project_in_sidebar(project_dir)
        else:
            self._open_project_in_dialog(project_dir)

    def sync_data(self) -> None:
        """Fájl → Adatok szinkronizálása (GitHub): háttérben, a tervezo/ui/data_sync_ui.py
        vezérlővel (állapotjelző az állapotsor bal oldalán)."""
        self.data_sync.start_sync(manual=True)

    def export_workspace(self) -> None:
        default_name = f"Projektek_mentes_{date.today().strftime('%Y-%m-%d')}.zip"  # noqa: DTZ011 (helyi naptári dátum kell, nem UTC)
        path_str, _ = QFileDialog.getSaveFileName(
            self, tr("main.action.export_workspace"), default_name, "Zip fájlok (*.zip)"
        )
        if not path_str:
            return

        try:
            self.ws.export_to_zip(Path(path_str))
        except OSError as exc:
            QMessageBox.critical(self, tr("main.export_error_title"), str(exc))
            return

        QMessageBox.information(
            self,
            tr("main.export_done_title"),
            tr("main.export_done_text", path=path_str),
        )

    def import_workspace(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self, tr("main.action.import_workspace"), "", "Zip fájlok (*.zip)"
        )
        if not path_str:
            return

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            try:
                conflicts = self.ws.preview_conflicts(Path(path_str), tmp_path)
            except (OSError, zipfile.BadZipFile) as exc:
                QMessageBox.critical(self, tr("main.import_error_title"), str(exc))
                return

            if conflicts:
                names = "\n".join(f"- {c}" for c in conflicts)
                reply = QMessageBox.question(
                    self,
                    tr("main.import_conflict_title"),
                    tr("main.import_conflict_text", names=names),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

            extra_local = self.ws.preview_extra_local(tmp_path)
            if extra_local:
                names = "\n".join(f"- {c}" for c in extra_local)
                reply = QMessageBox.question(
                    self,
                    tr("main.import_extra_title"),
                    tr("main.import_extra_text", names=names),
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No
                    | QMessageBox.StandardButton.Cancel,
                )
                if reply == QMessageBox.StandardButton.Cancel:
                    return
                if reply == QMessageBox.StandardButton.No:
                    self.ws.remove_projects(extra_local)

            self.ws.import_from_extracted(tmp_path)

        self.reload_cards()
        QMessageBox.information(
            self, tr("main.import_done_title"), tr("main.import_done_text")
        )

    def _open_project_in_dialog(
        self,
        project_dir: Path,
        initial_tab_index: int | None = None,
        auto_add_document: bool = False,
    ) -> None:
        dlg = ProjectDialog(
            self.storage,
            project_dir,
            self,
            initial_tab_index=initial_tab_index,
            auto_add_document=auto_add_document,
        )
        dlg.project_changed.connect(lambda: QTimer.singleShot(0, self.reload_cards))
        dlg.project_deleted.connect(lambda: QTimer.singleShot(0, self.reload_cards))
        dlg.exec()

    def _sidebar_has_unsaved(self) -> bool:
        """Van-e az oldalsávban nyitott projekt mentetlen módosítással (kérdés nélkül) – a
        háttérben futó adatszinkron ilyenkor nem tölt le, hogy semmit ne írjon felül."""
        details = getattr(self, "_sidebar_details", None)
        if details is None or getattr(details, "_deleted", False):
            return False
        try:
            return details._make_snapshot() != details._last_saved_snapshot
        except Exception:  # noqa: BLE001 – kétség esetén inkább „van mentetlen”
            return True

    def _refresh_sidebar_after_sync(self) -> None:
        """Letöltés után: a nyitott (mentett) projekt újratöltése a friss adatokkal."""
        project_dir = getattr(self, "_sidebar_project_dir", None)
        if project_dir is not None and getattr(self, "_sidebar_details", None) is not None \
                and Path(project_dir).exists() and not self._sidebar_has_unsaved():
            self._open_project_in_sidebar(Path(project_dir))
        elif project_dir is not None and not Path(project_dir).exists():
            self._reset_sidebar_placeholder()

    def _sidebar_confirm_discard(self) -> bool:
        """Ha az oldalsávban van nyitott, mentetlen változást tartalmazó
        projekt, rákérdez, mielőtt elveszítenénk (projektváltás vagy
        app-bezárás). True: szabad folytatni, False: a felhasználó
        Mégse-t választott, maradjon minden a jelenlegi állapotban."""
        details = getattr(self, "_sidebar_details", None)
        if details is None:
            return True
        return details.confirm_close()

    def _open_project_in_sidebar(self, project_dir: Path) -> None:
        if not self._sidebar_confirm_discard():
            return

        while self.details_layout.count():
            item = self.details_layout.takeAt(0)
            if item is None:
                continue
            w = item.widget()
            if w:
                w.deleteLater()

        details = ProjectDetailsWidget(
            self.storage, project_dir, self.details_panel, show_close_button=False
        )
        self._sidebar_details = details
        self._sidebar_project_dir = project_dir

        details.project_changed.connect(lambda: QTimer.singleShot(0, self.reload_cards))
        details.project_deleted.connect(lambda: QTimer.singleShot(0, self.reload_cards))
        details.project_deleted.connect(
            lambda: QTimer.singleShot(0, self._reset_sidebar_placeholder)
        )
        details.close_requested.connect(self._reset_sidebar_placeholder)

        self.details_layout.addWidget(details)

    def new_project(self) -> None:
        dlg = NewProjectDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        result = dlg.get_result()
        if result is None:
            return

        try:
            self.storage.create_project(
                self.ws.projects_dir,
                result["name"],
                description=result["description"],
                purpose=result["purpose"],
                photo_source=result["photo_source"],
                initial_tasks_raw=result["initial_tasks_raw"],
            )
        except FileExistsError:
            QMessageBox.warning(
                self, tr("common.exists_title"), tr("main.project_exists")
            )
            return

        self.reload_cards()

    def add_document_from_menu(self) -> None:
        """Fájl menü -> Dokumentum hozzáadása.

        Ha csak egy projektből indítva (pl. már nyitva van a Dokumentumok
        tab) egyértelmű lenne a cél; innen, a Fájl menüből viszont mindig
        meg kell kérdezni, melyik projekthez adjuk hozzá a fájlt.
        """
        projects = [
            self.storage.read_project(project_dir)
            for project_dir in self.storage.list_projects(self.ws.projects_dir)
        ]
        if not projects:
            QMessageBox.information(
                self,
                tr("widgets.project_picker_title"),
                tr("widgets.project_picker_empty"),
            )
            return

        picker = ProjectPickerDialog(projects, self)
        if picker.exec() != QDialog.DialogCode.Accepted:
            return

        project_path = picker.selected_project_path()
        if project_path is None:
            return

        self._open_project_in_dialog(
            project_path,
            initial_tab_index=DOCUMENTS_TAB_INDEX,
            auto_add_document=True,
        )
