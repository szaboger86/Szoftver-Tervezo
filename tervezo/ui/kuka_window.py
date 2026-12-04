"""Kuka ablak: kukába dobott projektek, profilok és feladatok listázása és
visszaállítása - egy közös QDialog, három füllel, ugyanazon minta szerint
(30 napos - vagy Beállításokban módosított - auto-purge, .trash_meta.json),
amit eredetileg a profil-kuka vezetett be (l. Storage 'Kuka (trash)'
szekciói)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from settings.settings import SettingsDialog
from settings.translations import tr

from ..core.storage import Storage
from ..core.workspace import Workspace


class _TrashRowWidget(QWidget):
    """Egy sor a Kuka valamelyik fülén: felirat + Visszaállítás gomb."""

    def __init__(self, label: str, on_restore, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)

        text = QLabel(label)
        text.setWordWrap(True)
        layout.addWidget(text, 1)

        restore_btn = QPushButton(tr("kuka.restore_btn"))
        restore_btn.clicked.connect(on_restore)
        layout.addWidget(restore_btn)


class KukaWindow(QMainWindow):
    """Nem-modális, külön ablak (menüsorral + státuszsorral) - a MainWindow
    toolbar/menü Kuka gombja nyitja, gyorsítótárazva (ugyanaz a minta, mint
    a LogDialog-nál)."""

    def __init__(
        self,
        storage: Storage,
        workspace: Workspace,
        parent: QWidget | None = None,
        on_restored: Callable[[Path], None] | None = None,
    ):
        super().__init__(parent)
        self.storage = storage
        self.workspace = workspace
        # Visszaállítás után hívva (a projekt mappájával) - a MainWindow
        # ezen keresztül frissítheti a kártyarácsot / az esetleg nyitott
        # oldalsáv-nézetet, hogy ne kelljen kézzel újranyitni a projektet.
        self._on_restored = on_restored

        self._projects_count = 0
        self._profiles_count = 0
        self._tasks_count = 0

        self.setWindowTitle(tr("kuka.window_title"))
        self.resize(700, 500)

        self._build_menu()

        # Permanens (jobb oldali) státuszsor-widget, NEM showMessage() - egy
        # sima showMessage()-t a QMainWindow menü/eszköztár hover-viselkedése
        # időnként felülír (üres állapot-tippel), amíg az egér egy menüelem
        # fölött van, és nem mindig áll vissza utána. A permanens widgetet
        # ez nem érinti.
        self._total_label = QLabel()
        self.statusBar().addPermanentWidget(self._total_label)

        central = QWidget()
        layout = QVBoxLayout(central)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.setCentralWidget(central)

        # Minden lap: lista + alatta "Lap ürítése" gomb (csak az adott lap
        # tartalmát törli véglegesen, megerősítés után).
        self.projects_list = QListWidget()
        self.empty_projects_btn = self._add_tab(
            self.projects_list, "kuka.tab.projects", self._empty_projects
        )

        self.profiles_list = QListWidget()
        self.empty_profiles_btn = self._add_tab(
            self.profiles_list, "kuka.tab.profiles", self._empty_profiles
        )

        self.tasks_list = QListWidget()
        self.empty_tasks_btn = self._add_tab(
            self.tasks_list, "kuka.tab.tasks", self._empty_tasks
        )

        self.reload_all()

    # ---------- Menü ----------
    def _build_menu(self) -> None:
        # A menüt és az action-öket is instance-attribútumként tartjuk (nem
        # csak helyi változóként) - PySide-ban egy addMenu()-vel létrehozott
        # QMenu Python-wrapperét, ha semmi nem tartja élve, a GC időnként
        # idő előtt eltakarítja, ami "already deleted" hibát okoz később.
        self._file_menu = self.menuBar().addMenu(tr("main.menu.file"))

        self._empty_action = QAction(tr("kuka.menu.empty"), self)
        self._empty_action.triggered.connect(self._on_empty_trash)
        self._file_menu.addAction(self._empty_action)

        self._file_menu.addSeparator()

        self._settings_action = QAction(tr("main.action.settings"), self)
        self._settings_action.triggered.connect(self._open_settings)
        self._file_menu.addAction(self._settings_action)

        self._file_menu.addSeparator()

        self._exit_action = QAction(tr("main.action.quit"), self)
        self._exit_action.triggered.connect(self.close)
        self._file_menu.addAction(self._exit_action)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self, only_trash=True)
        dialog.exec()

    def _on_empty_trash(self) -> None:
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        res = QMessageBox.warning(
            self,
            tr("kuka.empty_confirm_title"),
            tr("kuka.empty_confirm_text"),
            buttons,
        )
        if res != QMessageBox.StandardButton.Yes:
            return

        self.storage.purge_all_trash(self.workspace.projects_dir, max_age_days=0)
        self.reload_all()

    def reload_all(self) -> None:
        self._reload_projects()
        self._reload_profiles()
        self._reload_tasks()

    def _update_status_bar(self) -> None:
        total = self._projects_count + self._profiles_count + self._tasks_count
        self._total_label.setText(tr("kuka.status_total", count=str(total)))
        self._empty_action.setEnabled(total > 0)
        # Fülfeliratok darabszámmal, a lap ürítése gomb csak ha van mit.
        for index, (key, count, btn) in enumerate(
            (
                ("kuka.tab.projects", self._projects_count, self.empty_projects_btn),
                ("kuka.tab.profiles", self._profiles_count, self.empty_profiles_btn),
                ("kuka.tab.tasks", self._tasks_count, self.empty_tasks_btn),
            )
        ):
            label = tr(key)
            self.tabs.setTabText(index, f"{label} ({count})" if count else label)
            btn.setEnabled(count > 0)

    # ---------- Lapok ürítése ----------
    def _add_tab(self, list_widget: QListWidget, title_key: str, on_empty) -> QPushButton:
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(list_widget, 1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        btn = QPushButton(QIcon.fromTheme("edit-delete"), tr("kuka.empty_tab_btn"))
        btn.setToolTip(tr("kuka.empty_tab_tip"))
        btn.clicked.connect(on_empty)
        bottom.addWidget(btn)
        page_layout.addLayout(bottom)

        self.tabs.addTab(page, tr(title_key))
        return btn

    def _confirm_empty_tab(self, what_key: str, count: int) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("kuka.empty_tab_confirm_title", what=tr(what_key)))
        box.setText(tr("kuka.empty_tab_confirm_text", count=str(count), what=tr(what_key).lower()))
        box.setInformativeText(tr("kuka.empty_tab_confirm_info"))
        delete_btn = box.addButton(tr("kuka.empty_tab_confirm_yes"), QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = box.addButton(tr("common.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.exec()
        return box.clickedButton() is delete_btn

    def _run_empty(self, action) -> None:
        try:
            action()
        except OSError as exc:
            QMessageBox.warning(self, tr("kuka.empty_tab_btn"), str(exc))

    def _empty_projects(self) -> None:
        entries = self.storage.list_trashed_projects(self.workspace.projects_dir)
        if not entries or not self._confirm_empty_tab("kuka.tab.projects", len(entries)):
            return

        def run() -> None:
            for trash_folder_name, _meta in entries:
                self.storage.delete_trashed_project(
                    self.workspace.projects_dir, trash_folder_name
                )

        self._run_empty(run)
        self._reload_projects()

    def _empty_profiles(self) -> None:
        entries = [
            (project_dir, trash_folder_name)
            for project_dir in self.storage.list_projects(self.workspace.projects_dir)
            for trash_folder_name, _meta in self.storage.list_trashed_profiles(project_dir)
        ]
        if not entries or not self._confirm_empty_tab("kuka.tab.profiles", len(entries)):
            return

        def run() -> None:
            for project_dir, trash_folder_name in entries:
                self.storage.delete_trashed_profile(project_dir, trash_folder_name)

        self._run_empty(run)
        self._reload_profiles()

    def _empty_tasks(self) -> None:
        if not self._tasks_count or not self._confirm_empty_tab(
            "kuka.tab.tasks", self._tasks_count
        ):
            return

        def run() -> None:
            for project_dir in self.storage.list_projects(self.workspace.projects_dir):
                project = self.storage.read_project(project_dir)
                if project.profiles_enabled:
                    for profile_name in self.storage.list_active_profile_names(project_dir):
                        self.storage.delete_trashed_tasks(project_dir, profile_name)
                else:
                    self.storage.delete_trashed_tasks(project_dir, None)

        self._run_empty(run)
        self._reload_tasks()

    # ---------- Projektek ----------
    def _reload_projects(self) -> None:
        self.projects_list.clear()
        entries = self.storage.list_trashed_projects(self.workspace.projects_dir)
        for trash_folder_name, meta in entries:
            label = f"{meta.original_name}  —  " + tr(
                "kuka.deleted_at_label", date=meta.timestamp
            )
            self._add_row(
                self.projects_list,
                label,
                lambda _=None, n=trash_folder_name, orig=meta.original_name: (
                    self._restore_project(n, orig)
                ),
            )
        self._maybe_add_empty_row(self.projects_list, entries)
        self._projects_count = len(entries)
        self._update_status_bar()

    def _restore_project(self, trash_folder_name: str, original_name: str) -> None:
        name = self._prompt_restore_name(original_name, self._project_name_exists)
        if name is None:
            return
        try:
            self.storage.restore_project_from_trash(
                self.workspace.projects_dir, trash_folder_name, name
            )
        except OSError as exc:
            QMessageBox.warning(self, tr("kuka.restore_btn"), str(exc))
            return
        self._reload_projects()
        self._notify_restored(self.workspace.projects_dir / name)

    def _project_name_exists(self, name: str) -> bool:
        return (self.workspace.projects_dir / name).exists()

    # ---------- Profilok ----------
    def _reload_profiles(self) -> None:
        self.profiles_list.clear()
        entries: list[tuple[Path, str, object]] = []
        for project_dir in self.storage.list_projects(self.workspace.projects_dir):
            for trash_folder_name, meta in self.storage.list_trashed_profiles(
                project_dir
            ):
                entries.append((project_dir, trash_folder_name, meta))

        for project_dir, trash_folder_name, meta in entries:
            label = (
                f"{project_dir.name} / {meta.original_name}  —  "
                + tr("kuka.deleted_at_label", date=meta.timestamp)
            )
            self._add_row(
                self.profiles_list,
                label,
                lambda _=None, pd=project_dir, n=trash_folder_name, orig=meta.original_name: (
                    self._restore_profile(pd, n, orig)
                ),
            )
        self._maybe_add_empty_row(self.profiles_list, entries)
        self._profiles_count = len(entries)
        self._update_status_bar()

    def _restore_profile(
        self, project_dir: Path, trash_folder_name: str, original_name: str
    ) -> None:
        def conflicts(name: str) -> bool:
            if not self.storage.is_valid_profile_name(name):
                return True
            return name in self.storage.list_active_profile_names(project_dir)

        name = self._prompt_restore_name(original_name, conflicts)
        if name is None:
            return
        try:
            self.storage.restore_from_trash(project_dir, trash_folder_name, name)
        except OSError as exc:
            QMessageBox.warning(self, tr("kuka.restore_btn"), str(exc))
            return
        self._reload_profiles()
        self._notify_restored(project_dir)

    # ---------- Feladatok ----------
    def _reload_tasks(self) -> None:
        self.tasks_list.clear()
        entries: list[tuple[Path, str, str | None, object]] = []
        for project_dir in self.storage.list_projects(self.workspace.projects_dir):
            project = self.storage.read_project(project_dir)
            if project.profiles_enabled:
                for profile_name in self.storage.list_active_profile_names(
                    project_dir
                ):
                    for task in self.storage.list_trashed_tasks(
                        project_dir, profile_name
                    ):
                        entries.append((project_dir, project.name, profile_name, task))
            else:
                for task in self.storage.list_trashed_tasks(project_dir, None):
                    entries.append((project_dir, project.name, None, task))

        for project_dir, project_name, profile_name, task in entries:
            if profile_name:
                title = tr(
                    "kuka.task_row_label_profile",
                    project=project_name,
                    profile=profile_name,
                    title=task.title,
                )
            else:
                title = tr(
                    "kuka.task_row_label", project=project_name, title=task.title
                )
            label = f"{title}  —  " + tr(
                "kuka.deleted_at_label", date=task.deleted_at or ""
            )
            self._add_row(
                self.tasks_list,
                label,
                lambda _=None, pd=project_dir, tid=task.id, pr=profile_name: (
                    self._restore_task(pd, tid, pr)
                ),
            )
        self._maybe_add_empty_row(self.tasks_list, entries)
        self._tasks_count = len(entries)
        self._update_status_bar()

    def _restore_task(
        self, project_dir: Path, task_id: int, profile: str | None
    ) -> None:
        self.storage.restore_task_from_trash(project_dir, task_id, profile)
        self._reload_tasks()
        self._notify_restored(project_dir)

    # ---------- Közös segédek ----------
    def _notify_restored(self, project_dir: Path) -> None:
        if self._on_restored is not None:
            self._on_restored(project_dir)

    def _add_row(self, list_widget: QListWidget, label: str, on_restore) -> None:
        row = _TrashRowWidget(label, on_restore)
        item = QListWidgetItem()
        item.setSizeHint(row.sizeHint())
        list_widget.addItem(item)
        list_widget.setItemWidget(item, row)

    def _maybe_add_empty_row(self, list_widget: QListWidget, entries: list) -> None:
        if not entries:
            list_widget.addItem(QListWidgetItem(tr("kuka.empty")))

    def _prompt_restore_name(self, default_name: str, conflicts) -> str | None:
        name = default_name
        while True:
            name, ok = QInputDialog.getText(
                self,
                tr("kuka.restore_btn"),
                tr("kuka.restore_name_prompt"),
                text=name,
            )
            name = name.strip()
            if not ok or not name:
                return None
            if conflicts(name):
                QMessageBox.warning(
                    self,
                    tr("kuka.restore_btn"),
                    tr("kuka.restore_name_taken", name=name),
                )
                continue
            return name
