"""
def confirm_close(self) -> bool: függvényeben belül:

# DEBUG: mentetlen állapot esetén megmutatja, melyik snapshot-rész változott.
        # Hibakereséshez ideiglenesen visszakapcsolható.
        # print("=== SIDEBAR DIRTY ===")
        .....
        .....
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRect, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QFontMetrics, QPalette, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from config import ASSETS_DIR
from settings.translations import tr

from ..core import documents as documents_core
from ..core.models import ProfileData, ProjectStatus, TaskItem, TaskStatus
from ..core.storage import Storage
from .template_tasks_dialog import TemplateTasksDialog
from .widgets import (
    DocumentConflictDialog,
    DocumentRenameDialog,
    DocumentRowWidget,
    MilestoneDialog,
    ProfileSwitcherBar,
    TaskDetailsDialog,
    TaskEditDialog,
    TaskRowWidget,
    build_richtext_toolbar,
)

class MilestoneDelegate(QStyledItemDelegate):
    """Mérföldkő-elem rajzolása: félkövér cím + dátum, alatta a leírás rövidítve."""

    _PAD = 6
    _DESC_LINES = 2
    SELECTED_BG = QColor("#1c4f9c")  # sötétkék kijelölés
    SELECTED_FG = QColor("#ffffff")
    HOVER_BG = QColor("#cfd2d6")  # sötétebb szürke hover

    def _desc_font(self, base: QFont) -> QFont:
        f = QFont(base)
        f.setPointSizeF(max(base.pointSizeF() - 1, 6))
        return f

    def sizeHint(self, option, index) -> QSize:
        m = index.data(Qt.ItemDataRole.UserRole)
        title_h = QFontMetrics(option.font).lineSpacing()
        h = self._PAD * 2 + title_h
        if m is not None and (m.description or "").strip():
            h += QFontMetrics(self._desc_font(option.font)).lineSpacing() * self._DESC_LINES
        return QSize(0, h)

    def paint(self, painter, option, index) -> None:
        m = index.data(Qt.ItemDataRole.UserRole)
        painter.save()
        self.initStyleOption(option, index)
        option.text = ""
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        # A hátteret mi rajzoljuk, hogy a rendszertéma ne írja felül.
        if selected:
            painter.fillRect(option.rect, self.SELECTED_BG)
            main = self.SELECTED_FG
        else:
            if hovered:
                painter.fillRect(option.rect, self.HOVER_BG)
            main = option.palette.color(QPalette.ColorRole.Text)
        if m is not None:
            dim = QColor(main)
            dim.setAlphaF(0.8)
            r = option.rect.adjusted(self._PAD, self._PAD, -self._PAD, -self._PAD)

            bold = QFont(option.font)
            bold.setBold(True)
            painter.setFont(bold)
            painter.setPen(main)
            fm = QFontMetrics(bold)
            line = fm.lineSpacing()
            date_w = QFontMetrics(option.font).horizontalAdvance(m.date) + 12
            painter.drawText(
                QRect(r.left(), r.top(), r.width() - date_w, line),
                Qt.AlignmentFlag.AlignVCenter,
                fm.elidedText(m.title, Qt.TextElideMode.ElideRight, r.width() - date_w),
            )
            painter.setFont(option.font)
            painter.setPen(dim)
            painter.drawText(
                QRect(r.right() - date_w, r.top(), date_w, line),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                m.date,
            )

            desc = (m.description or "").strip()
            if desc:
                dfont = self._desc_font(option.font)
                painter.setFont(dfont)
                dfm = QFontMetrics(dfont)
                dline = dfm.lineSpacing()
                painter.drawText(
                    QRect(r.left(), r.top() + line, r.width(), dline * self._DESC_LINES),
                    int(Qt.AlignmentFlag.AlignTop) | int(Qt.TextFlag.TextWordWrap),
                    self._clip(desc, dfm, r.width()),
                )
        painter.restore()

    def _clip(self, text: str, fm: QFontMetrics, width: int) -> str:
        """Legfeljebb _DESC_LINES sor, az utolsó "…"-tal vágva."""
        lines: list[str] = []
        for para in text.split("\n"):
            words, cur = para.split(), ""
            for w in words:
                trial = f"{cur} {w}".strip()
                if cur and fm.horizontalAdvance(trial) > width:
                    lines.append(cur)
                    cur = w
                else:
                    cur = trial
            lines.append(cur)
        if len(lines) > self._DESC_LINES:
            lines = lines[: self._DESC_LINES]
            lines[-1] = fm.elidedText(lines[-1] + " …", Qt.TextElideMode.ElideRight, width)
        else:
            lines[-1:] = [fm.elidedText(lines[-1], Qt.TextElideMode.ElideRight, width)] if lines else []
        return "\n".join(lines)


DOCUMENTS_TAB_INDEX = (
    5  # Áttekintés(0), Napló(1), Következő(2), Folyamatban(3), Kész(4), Dokumentumok(5)
)


class ProjectDetailsWidget(QWidget):
    """Projekt-részletnézet tartalma (tabok + gombsor).

    Ez a widget önmagában is beágyazható akár egy QDialog-ba
    (lásd ProjectDialog lentebb), akár a főablak egy jobb oldali
    panelébe (sidebar nézet) — a tényleges tartalom és logika egy helyen
    van, csak a "kereten" (dialógus vs. sidebar) múlik, hogyan jelenik meg.

    Profilos projekteknél (project.profiles_enabled) a Státusz, Kezdés/
    befejezés dátum, Mérföldkövek, Napló és Feladatok mezők az AKTUÁLIS
    profilhoz (self.active_profile) tartoznak, és profilváltáskor
    újratöltődnek. A Borítókép, "Mire jó a program" és Rövid leírás
    projekt-szintű, közös mezők maradnak minden profil között.
    """

    project_changed = Signal()
    project_deleted = Signal()
    close_requested = Signal()

    def __init__(
        self,
        storage: Storage,
        project_dir: Path,
        parent: QWidget | None = None,
        show_close_button: bool = True,
        initial_tab_index: int | None = None,
        auto_add_document: bool = False,
    ):
        super().__init__(parent)
        self.storage = storage
        self.project = storage.read_project(project_dir)

        # Profil-állapot: ha a projekt profilos módban van, az aktuálisan
        # megjelenített profil neve — kezdésnek a project.json-ban rögzített
        # active_profile. Nem-profilos projekteknél None marad, és minden
        # profilfüggő mező a project-szintű értékeket tükrözi.
        self.active_profile: str | None = (
            self.project.active_profile if self.project.profiles_enabled else None
        )
        self.profile_data: ProfileData = self._load_profile_data(self.active_profile)
        self.tasks: list[TaskItem] = storage.read_tasks(
            project_dir, profile=self.active_profile
        )

        self._deleted = False
        self._pending_cover_path: Path | None = None
        self._pending_cover_removed = False
        self.pending_documents = documents_core.PendingDocumentChanges()
        self._show_document_extensions = True

        layout = QVBoxLayout(self)
        self.name_label = QLabel(self.project.name)
        name_font = self.name_label.font()
        name_font.setPointSize(name_font.pointSize() + 2)
        name_font.setBold(True)
        self.name_label.setFont(name_font)
        layout.addWidget(self.name_label)

        self.profile_switcher = ProfileSwitcherBar()
        self.profile_switcher.profile_selected.connect(
            self._on_profile_switch_requested
        )
        self.profile_switcher.add_profile_requested.connect(
            self._on_add_profile_requested
        )
        self.profile_switcher.remove_profile_requested.connect(
            self._on_remove_profile_requested
        )

        layout.addWidget(self.profile_switcher)
        self._reload_profile_switcher()
        self.profile_switcher.setVisible(self.project.profiles_enabled)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)

        self._build_overview_tab()
        self._build_journal_tab()
        self._build_tasks_tabs()
        self._build_documents_tab()

        button_row = QHBoxLayout()
        self.delete_btn = QPushButton(tr("common.delete"))
        self.delete_btn.clicked.connect(self._on_delete)
        button_row.addWidget(self.delete_btn)
        button_row.addStretch(1)

        save_btn = QPushButton(tr("common.save"))
        save_btn.clicked.connect(self._on_save)
        button_row.addWidget(save_btn)

        if show_close_button:
            close_btn = QPushButton(tr("common.close"))
            close_btn.clicked.connect(self._on_close_clicked)
            button_row.addWidget(close_btn)

        if initial_tab_index is not None:
            self.tabs.setCurrentIndex(initial_tab_index)

        layout.addLayout(button_row)

        # A QTextEdit.toHtml() nem feltétlen ad ugyanolyan szöveget egy
        # frissen setHtml()-lel betöltött, még nem "normalizált" dokumentumon,
        # mint egy már egyszer toHtml()-en átment dokumentumon (pl. px -> pt
        # mértékegység-átírás, <br/> becsomagolása <span>-be). Ha ezt nem
        # vesszük figyelembe, a bezáráskor készülő snapshot mindig eltérne
        # az induláskori baseline-tól, holott a felhasználó semmit nem
        # módosított — ezért itt egyszer előre "áthajtjuk" a naplót ezen a
        # normalizáláson, mielőtt a baseline snapshot-ot elkészítjük.
        self.journal_editor.setHtml(self.journal_editor.toHtml())

        self._last_saved_snapshot = self._make_snapshot()

        if auto_add_document:
            # A widget-hierarchia teljes felépülése UTÁN indítjuk a
            # fájlválasztót, ugyanazon okból, mint a borítókép-választónál
            # (lásd _on_choose_cover) - itt egy körrel távolabbról, a Fájl
            # menüből induló hívás miatt, ezért külön singleShot.
            QTimer.singleShot(0, self._on_add_document)

    # ---------- Profilok ----------
    def _load_profile_data(self, profile: str | None) -> ProfileData:
        """Az aktuális profil (vagy nem-profilos esetben a project) adatai.

        Nem-profilos projekteknél a ProfileData csak egy ideiglenes,
        memóriabeli tükrözés a project mezőiről — sosem íródik fájlba,
        csak a form-mezők közös feltöltésének/kiolvasásának egységesítésére
        szolgál (lásd _reload_profile_dependent_fields /
        _collect_profile_dependent_fields).
        """
        if profile is None:
            return ProfileData(
                status=self.project.status,
                start_date=self.project.start_date,
                end_date=self.project.end_date,
                milestones=list(self.project.milestones),
            )
        return self.storage.read_profile_data(self.project.path, profile)

    def _reload_profile_switcher(self) -> None:
        if not self.project.profiles_enabled:
            return
        names = self.storage.list_active_profile_names(self.project.path)
        statuses = {
            name: self.storage.read_profile_data(self.project.path, name).status
            for name in names
        }
        self.profile_switcher.set_profiles(names, statuses, self.active_profile)

    def _on_profile_switch_requested(self, new_profile: str) -> None:
        if new_profile == self.active_profile:
            return

        if not self.confirm_close(reason="profile_switch"):
            # A felhasználó Mégse-t választott — a switcher gombjait
            # vissza kell állítani az aktuális (még nem váltott) profilra.
            self._reload_profile_switcher()
            return

        self.active_profile = new_profile
        self._reload_for_active_profile()

    def _on_add_profile_requested(self) -> None:
        """Új profil létrehozása a "+" gombra kattintva.

        Ugyanaz a mentetlen-változás védelem, mint profilváltáskor: ha az
        aktuális profilon van el nem mentett módosítás, előbb azt kell
        lezárni (Mentés/Elvetés), csak utána kérjük a nevet és hozzuk
        létre az új profilt.
        """

        if not self.confirm_close(reason="add_profile"):
            return

        name, ok = QInputDialog.getText(
            self,
            tr("project.profile.add_title"),
            tr("project.profile.add_name_prompt"),
        )

        name = name.strip()
        if not ok or not name:
            return

        if not self.storage.is_valid_profile_name(name):
            QMessageBox.warning(
                self,
                tr("project.profile.add_title"),
                tr("project.profile.invalid_name"),
            )
            return

        try:
            self.storage.create_profile(self.project.path, name)
        except FileExistsError:
            QMessageBox.warning(
                self,
                tr("project.profile.add_title"),
                tr("project.profile.name_taken", name=name),
            )
            return

        self.active_profile = name
        self._reload_for_active_profile()

    def _on_remove_profile_requested(self, name: str) -> None:
        """Profil kukába dobása a switcher-sáv jobbklikk-menüjéből.

        Az utolsó megmaradó aktív profilt nem lehet így törölni - ahhoz a
        Beállításokban a "Több profil" kapcsolót kell kikapcsolni.
        """
        active_names = self.storage.list_active_profile_names(self.project.path)
        if len(active_names) <= 1:
            QMessageBox.warning(
                self,
                tr("project.profile.remove_title"),
                tr("project.profile.remove_last_warning"),
            )
            return

        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        res = QMessageBox.warning(
            self,
            tr("project.profile.remove_title"),
            tr("project.profile.remove_confirm_text", name=name),
            buttons,
        )
        if res != QMessageBox.StandardButton.Yes:
            return

        was_active = name == self.active_profile
        self.storage.trash_profile(self.project.path, name)

        if was_active:
            self.active_profile = next(n for n in active_names if n != name)
            self._reload_for_active_profile()
        else:
            self._reload_profile_switcher()

    def _reload_for_active_profile(self) -> None:
        """A profilfüggő mezők (Áttekintés-rész, Napló, Feladatok)
        újratöltése az self.active_profile alapján, profilváltás után."""
        self.profile_data = self._load_profile_data(self.active_profile)
        self.tasks = self.storage.read_tasks(
            self.project.path, profile=self.active_profile
        )

        self._reload_profile_dependent_overview_fields()
        self.journal_editor.setHtml(
            self.storage.read_journal(self.project.path, profile=self.active_profile)
        )
        self.journal_editor.setHtml(self.journal_editor.toHtml())
        self._reload_tasks()
        self._reload_profile_switcher()

        self._last_saved_snapshot = self._make_snapshot()

    # ---------- Áttekintés ----------
    def _build_overview_tab(self) -> None:
        tab = QWidget()
        form = QFormLayout(tab)

        # --- Borítókép ---
        cover_row = QHBoxLayout()
        self.cover_preview = QLabel()
        self.cover_preview.setFixedSize(120, 90)
        self.cover_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_preview.setStyleSheet(
            "border: 1px solid #d0d3d9; border-radius: 6px;"
            "background-color: #eef0f3; color: #888;"
        )

        cover_row.addWidget(self.cover_preview)

        cover_buttons = QVBoxLayout()
        choose_cover_btn = QPushButton("Borítókép választása…")
        choose_cover_btn.clicked.connect(self._on_choose_cover)
        cover_buttons.addWidget(choose_cover_btn)

        remove_cover_btn = QPushButton(tr("common.delete"))
        remove_cover_btn.clicked.connect(self._on_remove_cover)
        cover_buttons.addWidget(remove_cover_btn)
        cover_buttons.addStretch(1)

        cover_row.addLayout(cover_buttons)
        cover_row.addStretch(1)
        form.addRow("Borítókép", cover_row)

        self._reload_cover_preview()

        # --- Projekt-szintű, közös mezők (minden profil között megosztott) ---
        self.purpose_edit = QPlainTextEdit(self.project.purpose)
        self.purpose_edit.setFixedHeight(100)
        form.addRow(tr("project.purpose_label"), self.purpose_edit)

        self.description_edit = QLineEdit(self.project.description)
        form.addRow(tr("project.description_label"), self.description_edit)

        # --- Profilfüggő mezők (nem-profilos esetben a project tükrözése) ---
        self.status_combo = QComboBox()
        for status in ProjectStatus:
            self.status_combo.addItem(f"{status.icon} {status.label}", status)
        form.addRow(tr("project.status_label"), self.status_combo)

        self.start_date_edit = QLineEdit()
        self.start_date_edit.setPlaceholderText(tr("common.date_placeholder"))
        form.addRow(tr("project.start_date_label"), self.start_date_edit)

        self.end_date_edit = QLineEdit()
        self.end_date_edit.setPlaceholderText(tr("common.date_placeholder"))
        form.addRow(tr("project.end_date_label"), self.end_date_edit)

        self.milestone_list = QListWidget()
        self.milestone_list.setItemDelegate(MilestoneDelegate(self.milestone_list))
        self.milestone_list.setMouseTracking(True)
        self.milestone_list.itemDoubleClicked.connect(self._on_edit_milestone)
        form.addRow(tr("project.milestones_label"), self.milestone_list)

        ms_buttons = QHBoxLayout()
        add_ms_btn = QPushButton(tr("common.add_ellipsis"))
        add_ms_btn.clicked.connect(self._on_add_milestone)
        remove_ms_btn = QPushButton(tr("common.delete"))
        remove_ms_btn.clicked.connect(self._on_remove_milestone)
        ms_buttons.addWidget(add_ms_btn)
        ms_buttons.addWidget(remove_ms_btn)
        form.addRow("", ms_buttons)

        self._reload_profile_dependent_overview_fields()

        self.tabs.addTab(tab, tr("project.tab.overview"))

    def _reload_profile_dependent_overview_fields(self) -> None:
        """A Státusz/dátumok/mérföldkövek mezők feltöltése self.profile_data-ból.

        Induláskor és profilváltás után egyaránt ezt hívjuk, hogy a form
        mindig az aktuálisan aktív profil (vagy nem-profilos esetben a
        project) adatait mutassa.
        """
        idx = self.status_combo.findData(self.profile_data.status)
        if idx >= 0:
            self.status_combo.setCurrentIndex(idx)

        self.start_date_edit.setText(self.profile_data.start_date or "")
        self.end_date_edit.setText(self.profile_data.end_date or "")

        self._reload_milestones()

    def _reload_cover_preview(self, override_path: Path | str | None = None) -> None:
        path = override_path or self.project.photo_path
        if path and Path(path).exists():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                self.cover_preview.setPixmap(
                    pixmap.scaled(
                        self.cover_preview.width(),
                        self.cover_preview.height(),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                return
        self.cover_preview.setPixmap(QPixmap())
        self.cover_preview.setText("Nincs borítókép")

    def _on_choose_cover(self) -> None:
        # A dialógust csak a kattintás eseményének teljes lezárása UTÁN
        # nyitjuk meg (singleShot(0, ...)): ha a modális fájlválasztót
        # közvetlenül a "clicked" jelzésből, szinkron módon nyitjuk meg,
        # a Qt belső "egér alatti widget" nyomkövetése inkonzisztens
        # állapotba kerülhet a dialógus bezárásakor, ami natív
        # szegmentálási hibát okoz (dangling widget-mutató).
        QTimer.singleShot(0, self._open_cover_dialog)

    def _open_cover_dialog(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Borítókép választása",
            "",
            "Képek (*.png *.jpg *.jpeg *.bmp *.webp)",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if not file_path:
            return

        chosen = Path(file_path).resolve()
        assets_dir = (self.project.path / ASSETS_DIR).resolve()

        try:
            chosen.relative_to(assets_dir)
            already_in_assets = True
        except ValueError:
            already_in_assets = False

        if already_in_assets:
            # Már a projekt assets mappájában van -> nem másolunk, kérdés nélkül használjuk.
            self._pending_cover_path = None
            self._pending_cover_removed = False
            self.project.photo = f"{ASSETS_DIR}/{chosen.name}"
        else:
            # Külső fájl -> mentéskor bemásoljuk az assets mappába.
            self._pending_cover_path = chosen
            self._pending_cover_removed = False

        self._reload_cover_preview(override_path=chosen)

    def _on_remove_cover(self) -> None:
        self._pending_cover_path = None
        self._pending_cover_removed = True
        self.project.photo = None
        self._reload_cover_preview()

    def _reload_milestones(self) -> None:
        self.milestone_list.clear()
        for m in self.profile_data.milestones:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, m)
            tip = f"{m.date} — {m.title}"
            if m.description.strip():
                tip += f"\n\n{m.description.strip()}"
            item.setToolTip(tip)
            self.milestone_list.addItem(item)

    def _on_add_milestone(self) -> None:
        dlg = MilestoneDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            milestone = dlg.get_milestone()
            if milestone:
                self.profile_data.milestones.append(milestone)
                self._reload_milestones()

    def _on_edit_milestone(self, item: QListWidgetItem) -> None:
        milestone = item.data(Qt.ItemDataRole.UserRole)
        dlg = MilestoneDialog(self, milestone)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        edited = dlg.get_milestone()
        if edited:
            # helyben frissítünk, hogy az ismeretlen (extra) mezők megmaradjanak
            milestone.date = edited.date
            milestone.title = edited.title
            milestone.description = edited.description
            self._reload_milestones()

    def _on_remove_milestone(self) -> None:
        item = self.milestone_list.currentItem()
        if not item:
            return
        milestone = item.data(Qt.ItemDataRole.UserRole)
        self.profile_data.milestones.remove(milestone)
        self._reload_milestones()

    # ---------- Napló ----------
    def _build_journal_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.journal_editor = QTextEdit()
        self.journal_editor.setHtml(
            self.storage.read_journal(self.project.path, profile=self.active_profile)
        )

        toolbar = build_richtext_toolbar(self.journal_editor, self)
        new_entry_btn = QPushButton(tr("project.new_journal_entry"))
        new_entry_btn.clicked.connect(self._on_new_journal_entry)
        toolbar.addSeparator()
        toolbar.addWidget(new_entry_btn)

        layout.addWidget(toolbar)
        layout.addWidget(self.journal_editor, 1)

        self.tabs.addTab(tab, tr("project.tab.journal"))

    def _on_new_journal_entry(self) -> None:
        html = self.journal_editor.toHtml()
        cursor = self.journal_editor.textCursor()
        cursor.movePosition(cursor.MoveOperation.Start)
        if not self.storage.has_today_header(html):
            cursor.insertHtml(self.storage.build_today_header_html())
        self.journal_editor.setTextCursor(cursor)
        self.journal_editor.setFocus()

    # ---------- Feladatok ----------
    def _build_tasks_tabs(self) -> None:
        next_tab = QWidget()
        next_layout = QVBoxLayout(next_tab)
        self.next_tasks_list = QListWidget()
        next_layout.addWidget(self.next_tasks_list, 1)

        add_row = QHBoxLayout()
        self.new_task_edit = QLineEdit()
        self.new_task_edit.setPlaceholderText(tr("project.new_task_placeholder"))
        add_task_btn = QPushButton(tr("common.add"))
        add_task_btn.clicked.connect(self._on_add_task)
        add_row.addWidget(self.new_task_edit, 1)
        add_row.addWidget(add_task_btn)
        next_layout.addLayout(add_row)

        template_tasks_btn = QPushButton(tr("project.template_tasks_btn"))
        template_tasks_btn.clicked.connect(self._on_template_tasks)
        next_layout.addWidget(template_tasks_btn)

        self.tabs.addTab(next_tab, tr("project.tab.next_tasks"))

        in_progress_tab = QWidget()
        in_progress_layout = QVBoxLayout(in_progress_tab)
        self.in_progress_tasks_list = QListWidget()
        in_progress_layout.addWidget(self.in_progress_tasks_list, 1)
        self.tabs.addTab(in_progress_tab, tr("project.tab.in_progress_tasks"))

        done_tab = QWidget()
        done_layout = QVBoxLayout(done_tab)
        self.done_tasks_list = QListWidget()
        done_layout.addWidget(self.done_tasks_list, 1)
        self.tabs.addTab(done_tab, tr("project.tab.done_tasks"))

        self._reload_tasks()

    def _reload_tasks(self) -> None:
        self.next_tasks_list.clear()
        self.in_progress_tasks_list.clear()
        self.done_tasks_list.clear()

        list_by_status = {
            TaskStatus.PENDING: (self.next_tasks_list, "pending"),
            TaskStatus.IN_PROGRESS: (self.in_progress_tasks_list, "in_progress"),
        }

        pending_total = sum(
            1
            for t in self.tasks
            if t.status == TaskStatus.PENDING and t.deleted_at is None
        )
        pending_seen = 0

        for task in self.tasks:
            if task.deleted_at is not None:
                continue
            if task.status == TaskStatus.DONE:
                continue

            target_list, mode = list_by_status[task.status]

            if task.status == TaskStatus.PENDING:
                pending_seen += 1
                row = TaskRowWidget(
                    task,
                    mode=mode,
                    index=pending_seen,
                    is_first=(pending_seen == 1),
                    is_last=(pending_seen == pending_total),
                )
            else:
                row = TaskRowWidget(task, mode=mode)

            row.start_requested.connect(self._on_task_start)
            row.toggled.connect(self._on_task_toggled)
            row.edit_requested.connect(self._on_task_edit)
            row.details_requested.connect(self._on_task_details)
            row.delete_requested.connect(self._on_task_delete)
            row.move_requested.connect(self._on_task_move)

            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            # 2 soros cím esetén a sor magasabb lesz -> a lista-elem is kövesse
            row.size_changed.connect(
                lambda item=item, row=row: item.setSizeHint(row.sizeHint())
            )
            target_list.addItem(item)
            target_list.setItemWidget(item, row)

        # Elkészült feladatok: befejezés dátuma szerint csökkenő sorrendben
        # (a legutóbb kész feladat a lista tetején). A completed_at üres/None
        # esetén a feladat a lista végére kerül.
        done_tasks = [
            t
            for t in self.tasks
            if t.status == TaskStatus.DONE and t.deleted_at is None
        ]
        done_tasks.sort(key=lambda t: t.completed_at or "", reverse=True)

        for task in done_tasks:
            row = TaskRowWidget(task, mode="done")

            row.start_requested.connect(self._on_task_start)
            row.toggled.connect(self._on_task_toggled)
            row.edit_requested.connect(self._on_task_edit)
            row.details_requested.connect(self._on_task_details)
            row.delete_requested.connect(self._on_task_delete)
            row.move_requested.connect(self._on_task_move)

            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            row.size_changed.connect(
                lambda item=item, row=row: item.setSizeHint(row.sizeHint())
            )
            self.done_tasks_list.addItem(item)
            self.done_tasks_list.setItemWidget(item, row)

    def _on_add_task(self) -> None:
        title = self.new_task_edit.text().strip()
        if not title:
            return

        dlg = TaskEditDialog(self, title=title)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_id = self.storage.next_task_id(self.tasks)
        self.tasks.append(
            TaskItem(
                id=new_id,
                title=dlg.get_title(),
                html=dlg.get_html(),
                status=TaskStatus.PENDING,
                created_at=datetime.now().strftime("%Y.%m.%d"),  # noqa: DTZ005 (helyi dátum kell)
            )
        )
        self.new_task_edit.clear()
        self._reload_tasks()

    def _on_template_tasks(self) -> None:
        dlg = TemplateTasksDialog(self, storage=self.storage, existing_tasks=self.tasks)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        created_at = datetime.now().strftime("%Y.%m.%d")  # noqa: DTZ005 (helyi dátum kell)
        for item in dlg.selected_template_items():
            new_id = self.storage.next_task_id(self.tasks)
            self.tasks.append(
                TaskItem(
                    id=new_id,
                    title=item["title"],
                    html=item["title"],
                    status=TaskStatus.PENDING,
                    template_id=item["id"],
                    created_at=created_at,
                )
            )

        self._reload_tasks()

    def _on_task_start(self, task_id: int) -> None:
        for t in self.tasks:
            if t.id == task_id:
                t.status = TaskStatus.IN_PROGRESS
                break
        self._persist_tasks_now()
        self._reload_tasks()

    def _on_task_toggled(self, task_id: int, checked: bool) -> None:
        # checked=True: folyamatban -> kész. checked=False: kész -> folyamatban.
        for t in self.tasks:
            if t.id == task_id:
                t.status = TaskStatus.DONE if checked else TaskStatus.IN_PROGRESS
                t.completed_at = (
                    datetime.now().astimezone().strftime("%Y.%m.%d %H:%M")
                    if checked
                    else None
                )
                break
        self._persist_tasks_now()
        self._reload_tasks()

    def _on_task_edit(self, task_id: int) -> None:
        task = next((t for t in self.tasks if t.id == task_id), None)
        if not task:
            return
        dlg = TaskEditDialog(self, title=task.title, html=task.html)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            task.title = dlg.get_title()
            task.html = dlg.get_html()
            self._reload_tasks()

    def _on_task_details(self, task_id: int) -> None:
        task = next((t for t in self.tasks if t.id == task_id), None)
        if not task:
            return
        dlg = TaskDetailsDialog(
            self, title=task.title, html=task.html, created_at=task.created_at
        )
        dlg.exec()

    def _on_task_delete(self, task_id: int) -> None:
        # Kuka: nem távolítjuk el a listából, csak deleted_at-et állítunk -
        # a _reload_tasks kiszűri a megjelenítésből. Azonnal lemezre is
        # írjuk (_persist_tasks_now), nincs szükség a Mentés gombra.
        for t in self.tasks:
            if t.id == task_id:
                t.deleted_at = datetime.now().isoformat(timespec="seconds")
                break
        self._persist_tasks_now()
        self._reload_tasks()

    def _on_task_move(self, task_id: int, direction: int) -> None:
        pending_indices = [
            i
            for i, t in enumerate(self.tasks)
            if t.status == TaskStatus.PENDING and t.deleted_at is None
        ]
        try:
            pos = next(
                p for p, i in enumerate(pending_indices) if self.tasks[i].id == task_id
            )
        except StopIteration:
            return

        new_pos = pos + direction
        if not (0 <= new_pos < len(pending_indices)):
            return

        i, j = pending_indices[pos], pending_indices[new_pos]
        self.tasks[i], self.tasks[j] = self.tasks[j], self.tasks[i]
        self._reload_tasks()

    # ---------- Dokumentumok ----------
    def _build_documents_tab(self) -> None:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.documents_stack = QStackedWidget()
        layout.addWidget(self.documents_stack, 1)

        # --- Üres állapot: nagy, hívogató feltöltés-gomb ---
        empty_page = QWidget()
        empty_layout = QVBoxLayout(empty_page)
        empty_layout.addStretch(1)
        empty_upload_btn = QPushButton(tr("project.document.upload_first"))
        empty_upload_btn.clicked.connect(self._on_add_document)
        empty_layout.addWidget(empty_upload_btn, 0, Qt.AlignmentFlag.AlignCenter)
        empty_layout.addStretch(1)
        self.documents_stack.addWidget(empty_page)

        # --- Van tartalom: kompakt eszköztár + lista ---
        list_page = QWidget()
        list_layout = QVBoxLayout(list_page)

        toolbar_row = QHBoxLayout()
        add_doc_btn = QPushButton(tr("project.document.add"))
        add_doc_btn.clicked.connect(self._on_add_document)
        toolbar_row.addWidget(add_doc_btn)
        toolbar_row.addStretch(1)
        list_layout.addLayout(toolbar_row)

        self.documents_list = QListWidget()
        list_layout.addWidget(self.documents_list, 1)
        self.documents_stack.addWidget(list_page)

        self.tabs.addTab(tab, tr("project.tab.documents"))
        self._reload_documents()

    def _reload_documents(self) -> None:
        filenames = documents_core.effective_document_list(
            self.project, self.pending_documents
        )

        self.documents_list.clear()
        for filename in filenames:
            row = DocumentRowWidget(
                filename, show_extension=self._show_document_extensions
            )
            row.open_requested.connect(self._on_document_open)
            row.rename_requested.connect(self._on_document_rename)
            row.delete_requested.connect(self._on_document_delete)

            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            self.documents_list.addItem(item)
            self.documents_list.setItemWidget(item, row)

        self.documents_stack.setCurrentIndex(1 if filenames else 0)

    def _on_add_document(self) -> None:
        # A fájlválasztót a kattintás eseményének lezárása UTÁN nyitjuk meg,
        # ugyanazon okból, mint a borítókép-választónál (lásd _on_choose_cover).
        QTimer.singleShot(0, self._open_document_file_dialog)

    def _open_document_file_dialog(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("project.document.choose_file_title"),
            "",
            "",
            options=QFileDialog.Option.DontUseNativeDialog,
        )
        if not file_path:
            return

        source = Path(file_path).resolve()
        self._try_add_document(source)

    def _try_add_document(self, source: Path, *, overwrite: bool = False) -> None:
        try:
            documents_core.request_add_document(
                self.pending_documents, self.project, source, overwrite=overwrite
            )
        except FileExistsError:
            self._resolve_document_conflict(
                source.name,
                on_overwrite=lambda: self._try_add_document(source, overwrite=True),
                on_new_name=lambda new_name: self._try_add_document_as(
                    source, new_name
                ),
            )
            return
        self._reload_documents()

    def _try_add_document_as(
        self, source: Path, new_name: str, *, overwrite: bool = False
    ) -> None:
        """Hozzáadás egyedi néven: a forrás fájl tartalma marad, csak a cél
        fájlnév más, mint amit request_add_document a forrás nevéből venne.
        """
        try:
            documents_core.request_add_document(
                self.pending_documents,
                self.project,
                source,
                overwrite=overwrite,
                target_name=new_name,
            )
        except FileExistsError:
            self._resolve_document_conflict(
                new_name,
                on_overwrite=lambda: self._try_add_document_as(
                    source, new_name, overwrite=True
                ),
                on_new_name=lambda picked_name: self._try_add_document_as(
                    source, picked_name
                ),
            )
            return
        self._reload_documents()

    def _on_document_open(self, filename: str) -> None:
        if filename in self.pending_documents.additions:
            path = self.pending_documents.additions[filename]
        else:
            path = self.storage.document_path(self.project.path, filename)

        if not path.exists():
            QMessageBox.warning(
                self,
                tr("project.document.open_error_title"),
                tr("project.document.open_error_text", name=filename),
            )
            return

        suffix = path.suffix.lower()
        if suffix in (".md", ".txt"):
            self._open_text_preview(path, filename)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_text_preview(self, path: Path, filename: str) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle(filename)
        dlg.resize(600, 500)
        layout = QVBoxLayout(dlg)

        viewer = QTextEdit()
        viewer.setReadOnly(True)
        viewer.setPlainText(path.read_text(encoding="utf-8", errors="replace"))
        layout.addWidget(viewer, 1)

        close_btn = QPushButton(tr("common.close"))
        close_btn.clicked.connect(dlg.accept)
        layout.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)

        dlg.exec()

    def _on_document_rename(self, filename: str) -> None:
        new_name = self._ask_new_document_name(filename)
        if not new_name or new_name == filename:
            return
        self._try_rename_document(filename, new_name)

    def _ask_new_document_name(self, current_filename: str) -> str | None:
        """Külön mezős átnevező dialógus (név + kiterjesztés) - lásd
        DocumentRenameDialog docstringjét arról, miért nem QInputDialog.

        A "Kiterjesztés megjelenítése" checkbox állapota megosztott a
        Dokumentumok tab listájával: elfogadás esetén a dialógusban
        beállított érték lesz az új közös állapot, és a lista is frissül.
        """
        dlg = DocumentRenameDialog(
            current_filename, self, show_extension=self._show_document_extensions
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None

        if dlg.new_show_extension() != self._show_document_extensions:
            self._show_document_extensions = dlg.new_show_extension()
            self._reload_documents()
        return dlg.new_filename()

    def _try_rename_document(
        self, current_filename: str, new_filename: str, *, overwrite: bool = False
    ) -> None:
        try:
            documents_core.request_rename_document(
                self.pending_documents,
                self.project,
                current_filename,
                new_filename,
                overwrite=overwrite,
            )
        except FileExistsError:
            self._resolve_document_conflict(
                new_filename,
                on_overwrite=lambda: self._try_rename_document(
                    current_filename, new_filename, overwrite=True
                ),
                on_new_name=lambda picked_name: self._try_rename_document(
                    current_filename, picked_name
                ),
            )
            return
        self._reload_documents()

    def _on_document_delete(self, filename: str) -> None:
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        res = QMessageBox.warning(
            self,
            tr("project.document.delete_confirm_title"),
            tr("project.document.delete_confirm_text", name=filename),
            buttons,
        )
        if res != QMessageBox.StandardButton.Yes:
            return
        documents_core.request_remove_document(
            self.pending_documents, self.project, filename
        )
        self._reload_documents()

    def _resolve_document_conflict(
        self, filename, *, on_overwrite, on_new_name
    ) -> None:
        """Ütközés-dialógus megjelenítése, majd a választás alapján a megfelelő
        callback meghívása. 'Új név' esetén újra megkérdezi a fájlnevet.
        """
        dlg = DocumentConflictDialog(filename, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        if dlg.choice() == "overwrite":
            on_overwrite()
        elif dlg.choice() == "new_name":
            new_name = self._ask_new_document_name(filename)
            if new_name:
                on_new_name(new_name)

    def _collect_project_from_form(self) -> None:
        """Csak a projekt-szintű, közös mezők (purpose, description) —
        a status/dátumok/mérföldkövek a _collect_profile_dependent_fields-be
        kerültek, mert azok profilonként külön tárolódnak.
        """
        self.project.purpose = self.purpose_edit.toPlainText().strip()
        self.project.description = self.description_edit.text().strip()

    def _collect_profile_dependent_fields(self) -> None:
        """A Státusz/dátumok/mérföldkövek mezők kiolvasása self.profile_data-ba.

        Nem-profilos esetben ez ugyanúgy self.profile_data-ba kerül, amit
        _on_save aztán visszaír a self.project megfelelő mezőibe (lásd ott).
        """
        self.profile_data.status = self.status_combo.currentData()
        self.profile_data.start_date = self.start_date_edit.text().strip() or None
        self.profile_data.end_date = self.end_date_edit.text().strip() or None
        # self.profile_data.milestones már élőben karban van tartva
        # (_on_add_milestone / _on_remove_milestone), nincs itt teendő.

    def _on_save(self) -> None:
        self._collect_project_from_form()
        self._collect_profile_dependent_fields()

        if self._pending_cover_path is not None:
            rel_path = self.storage.set_project_cover(
                self.project.path, self._pending_cover_path
            )
            self.project.photo = rel_path
        elif self._pending_cover_removed:
            self.storage.remove_project_cover(self.project.path)
            self.project.photo = None

        documents_core.commit_pending_documents(
            self.storage, self.project, self.pending_documents
        )

        if self.project.profiles_enabled:
            self.storage.write_profile_data(
                self.project.path, self.active_profile, self.profile_data
            )
        else:
            # Nem-profilos projekt: a profile_data a project mezőire
            # tükröződik vissza, hogy a project.json is naprakész maradjon
            # (pl. a kártyán megjelenő státusz-pötty ebből jön).
            self.project.status = self.profile_data.status
            self.project.start_date = self.profile_data.start_date
            self.project.end_date = self.profile_data.end_date
            self.project.milestones = list(self.profile_data.milestones)

        self.storage.write_project(self.project)
        self.storage.write_journal(
            self.project.path, self.journal_editor.toHtml(), profile=self.active_profile
        )
        self.storage.write_tasks(
            self.project.path, self.tasks, profile=self.active_profile
        )

        self._pending_cover_path = None
        self._pending_cover_removed = False

        self.project_changed.emit()
        self._last_saved_snapshot = self._make_snapshot()
        self._reload_documents()
        self._reload_profile_switcher()

        main_window = self.window()
        if hasattr(main_window, "show_toast"):
            main_window.show_toast(tr("project.changes_saved"))

    def _make_rest_snapshot(self) -> tuple:
        """A feladatlista NÉLKÜLI állapot pillanatképe (a feladatokét lásd
        _tasks_snapshot - külön mert egyes feladat-műveletek, l.
        _persist_tasks_now, azonnal lemezre íródnak, a többi mező viszont
        továbbra is csak a Mentés gombra vagy bezáráskori rákérdezésre)."""
        self._collect_project_from_form()
        self._collect_profile_dependent_fields()
        return (
            self.project.to_dict(),
            self.profile_data.to_dict(),
            self._journal_snapshot(),
            self._pending_cover_path,
            self._pending_cover_removed,
            dict(self.pending_documents.additions),
            frozenset(self.pending_documents.removals),
            dict(self.pending_documents.renames),
        )

    def _tasks_snapshot(self) -> list:
        return [t.to_dict() for t in self.tasks]

    def _make_snapshot(self) -> tuple:
        """A jelenlegi teljes (form + task-lista + profil-adatok) állapot
        pillanatképe, hogy bezáráskor/profilváltáskor/Mentéskor össze tudjuk
        hasonlítani a legutóbb mentettel."""
        return (self._make_rest_snapshot(), self._tasks_snapshot())

    def _persist_tasks_now(self) -> None:
        """Azonnal lemezre írja a feladatokat - törlés és állapotváltás
        (Kezdés / pipa) után hívjuk, hogy ezekhez ne kelljen a Mentés
        gombra várni, se bezáráskor rákérdezni. Csak a snapshot
        feladat-részét frissíti a mentett alapállapotban, a többi mezőt
        (napló, áttekintés stb.) érintetlenül hagyva - azok továbbra is
        helyesen "mentetlen"-ként jelennek meg bezáráskor, ha tényleg van
        bennük el nem mentett módosítás."""
        self.storage.write_tasks(
            self.project.path, self.tasks, profile=self.active_profile
        )
        rest, _old_tasks = self._last_saved_snapshot
        self._last_saved_snapshot = (rest, self._tasks_snapshot())
        self.project_changed.emit()

    def confirm_close(self, reason: str = "close") -> bool:
        """Megerősítő kérdés mentetlen változásra.

        True: szabad bezárni / váltani (nem volt változás, vagy a
        felhasználó Mentést vagy Elvetést választott).
        False: a felhasználó Mégse-t választott, maradjon a jelenlegi
        állapotban (nyitva marad a dialógus, vagy a profil-váltás elmarad).

        Ez a metódus a tényleges döntési logika, gombtól/eseménytől
        függetlenül — hívja a "Bezárás" gomb (_on_close_clicked), a
        ProjectDialog ablakkeret X gombja (closeEvent), az oldalsáv nézet
        (projektváltáskor / app-bezáráskor), és a profil-váltó sáv is
        (_on_profile_switch_requested), amikor a felhasználó másik
        profilra kattint mentetlen változás mellett.

        A `reason` paraméter jelenleg csak dokumentációs célú (melyik
        hívási út futtatta le), a szöveg maga minden esetben ugyanaz —
        ha a jövőben eltérő szöveget szeretnénk profilváltáskor, itt
        könnyen elágaztatható.
        """

        # print(">>> confirm_close CALLED")
        # # A célja az volt, hogy lássuk:

        # egyáltalán meghívódik-e a confirm_close(), és ha igen, hányszor.

        # traceback.print_stack(limit=8)       # Importáld ha kell a hívási lánc nyomkövetéséhez
        # segítségével utána azt is meg tudtuk nézni, ki hívta meg.

        current = self._make_snapshot()

        if self._deleted:
            return True

        if current == self._last_saved_snapshot:
            return True

        # DEBUG: mentetlen állapot esetén megmutatja, melyik snapshot-rész változott.
        # Hibakereséshez ideiglenesen visszakapcsolható.
        # print("=== SIDEBAR DIRTY ===")
        #
        # labels = [
        #     "project",
        #     "profile_data",
        #     "journal",
        #     "tasks",
        #     "pending_cover_path",
        #     "pending_cover_removed",
        # ]
        #
        # for label, old, new in zip(
        #     labels,
        #     self._last_saved_snapshot,
        #     current,
        # ):
        #     if old != new:
        #         print(f"\n--- {label} CHANGED ---")
        #         print("OLD:", repr(old))
        #         print("NEW:", repr(new))

        msg_box = QMessageBox(self)
        msg_box.setIcon(QMessageBox.Icon.Question)
        msg_box.setWindowTitle(tr("project.close_confirm_title"))
        msg_box.setText(tr("project.close_confirm_text"))

        save_btn = msg_box.addButton(
            tr("common.save"),
            QMessageBox.ButtonRole.AcceptRole,
        )
        msg_box.addButton(
            tr("project.close_discard_button"),
            QMessageBox.ButtonRole.DestructiveRole,
        )
        cancel_btn = msg_box.addButton(
            tr("common.cancel"),
            QMessageBox.ButtonRole.RejectRole,
        )
        msg_box.setDefaultButton(save_btn)

        msg_box.exec()
        clicked = msg_box.clickedButton()

        if clicked == cancel_btn:
            return False

        if clicked == save_btn:
            self._on_save()

        return True

    def _on_close_clicked(self) -> None:
        if self.confirm_close():
            self.close_requested.emit()

    def _on_delete(self) -> None:
        buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        res = QMessageBox.warning(
            self,
            tr("project.delete_confirm_title"),
            tr("project.delete_confirm_text", name=self.project.name),
            buttons,
        )
        if res != QMessageBox.StandardButton.Yes:
            return
        self.storage.trash_project(self.project.path.parent, self.project.path)
        self._deleted = True
        self.project_deleted.emit()

    def _journal_snapshot(self) -> tuple:
        """Stabil snapshot a Napló tartalmáról és formázásáról."""
        document = self.journal_editor.document()
        blocks = []

        block = document.begin()

        while block.isValid():
            fragments = []

            iterator = block.begin()

            while not iterator.atEnd():
                fragment = iterator.fragment()

                if fragment.isValid():
                    char_format = fragment.charFormat()
                    font = char_format.font()

                    fragments.append(
                        (
                            fragment.text(),
                            font.family(),
                            font.pointSizeF(),
                            font.bold(),
                            font.italic(),
                            font.underline(),
                        )
                    )

                iterator += 1

            blocks.append(tuple(fragments))
            block = block.next()

        return tuple(blocks)


class ProjectDialog(QDialog):
    """Vékony QDialog-héj a ProjectDetailsWidget köré ('Ablak' nézetmód)."""

    project_changed = Signal()
    project_deleted = Signal()

    def __init__(
        self,
        storage: Storage,
        project_dir: Path,
        parent: QWidget | None = None,
        initial_tab_index: int | None = None,
        auto_add_document: bool = False,
    ):
        super().__init__(parent)

        self.details = ProjectDetailsWidget(
            storage,
            project_dir,
            self,
            initial_tab_index=initial_tab_index,
            auto_add_document=auto_add_document,
        )

        self.setWindowTitle(tr("project.details_title", name=self.details.project.name))
        self.resize(1920, 1080)
        print(f"resize után: {self.size()}")

        layout = QVBoxLayout(self)
        layout.addWidget(self.details)

        self.details.project_changed.connect(self.project_changed)
        self.details.project_deleted.connect(self.project_deleted)
        self.details.project_deleted.connect(self.accept)
        self.details.close_requested.connect(self.accept)

    def closeEvent(self, event) -> None:
        """Az ablakkeret X gombja / Alt+F4 (nem Esc — az a reject()-en megy,
        és szándékosan marad kérdés nélküli, csendes elvetés)."""
        if self.details.confirm_close():
            event.accept()
        else:
            event.ignore()
