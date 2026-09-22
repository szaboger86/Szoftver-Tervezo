"""Kuka ablak: kukába dobott projektek, profilok és feladatok listázása és
visszaállítása - egy közös QDialog, három füllel, ugyanazon minta szerint
(30 napos - vagy Beállításokban módosított - auto-purge, .trash_meta.json),
amit eredetileg a profil-kuka vezetett be (l. Storage 'Kuka (trash)'
szekciói)."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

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


class KukaWindow(QDialog):
    """Nem-modális, külön ablak - a MainWindow toolbar/menü Kuka gombja
    nyitja, gyorsítótárazva (ugyanaz a minta, mint a LogDialog-nál)."""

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

        self.setWindowTitle(tr("kuka.window_title"))
        self.resize(700, 500)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.projects_list = QListWidget()
        self.tabs.addTab(self.projects_list, tr("kuka.tab.projects"))

        self.profiles_list = QListWidget()
        self.tabs.addTab(self.profiles_list, tr("kuka.tab.profiles"))

        self.tasks_list = QListWidget()
        self.tabs.addTab(self.tasks_list, tr("kuka.tab.tasks"))

        self.reload_all()

    def reload_all(self) -> None:
        self._reload_projects()
        self._reload_profiles()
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
