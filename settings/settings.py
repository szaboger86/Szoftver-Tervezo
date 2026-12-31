"""Beállítások ablak – kategória-fa bal oldalt, tartalom jobb oldalt."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import Property, QPropertyAnimation, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config import ICON_PATH, SETTINGS_FILE

from .translations import get_language, set_language, tr


def load_settings() -> dict:
    """Betölti a settings.json tartalmát, vagy üres dict-et ad vissza, ha nincs."""
    if not SETTINGS_FILE.exists():
        return {}
    try:
        with SETTINGS_FILE.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_settings(data: dict) -> None:
    """Elmenti a data dict-et a settings.json-ba."""
    with SETTINGS_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def apply_saved_language() -> None:
    """Induláskor hívandó: beállítja a mentett nyelvet (ha van)."""
    data = load_settings()
    lang = data.get("language")
    if lang in ("hu", "en"):
        set_language(lang)


def get_theme_mode() -> str:
    """Mentett mód: 'light' vagy 'dark' (alapból 'light'). A régi "theme"
    kulcsot is elfogadja (korábbi verziók beállításai)."""
    data = load_settings()
    mode = data.get("theme_mode", data.get("theme"))
    return mode if mode in ("light", "dark") else "light"


def get_theme_style() -> str:
    """Mentett téma-stílus: 'default', 'breeze' vagy 'oxygen' (alapból 'default')."""
    style = load_settings().get("theme_style")
    return style if style in ("default", "breeze", "oxygen") else "default"


def get_theme() -> str:
    """Kompatibilitási alias: a mentett mód ('light' / 'dark')."""
    return get_theme_mode()


def get_card_status_style() -> str:
    """Státusz a projekt-kártyákon: 'dot' (csak pötty + lebegő színmagyarázó
    panel, ez az alapérték) vagy 'label' (pötty + felirat, panel nélkül)."""
    data = load_settings()
    style = data.get("card_status_style")
    return style if style in ("dot", "label") else "dot"


def get_project_view_mode() -> str:
    """Visszaadja a projekt-megnyitás nézetmódját: 'dialog' vagy 'sidebar'."""
    data = load_settings()
    mode = data.get("project_view_mode")
    return mode if mode in ("dialog", "sidebar") else "dialog"


def get_splitter_sizes() -> list[int] | None:
    """Visszaadja a mentett splitter-arányt (kártyák / oldalsáv), vagy None-t."""
    data = load_settings()
    sizes = data.get("splitter_sizes")
    if isinstance(sizes, list) and len(sizes) == 2:
        return sizes
    return None


def save_splitter_sizes(sizes: list[int]) -> None:
    """Elmenti a splitter jelenlegi méretarányát."""
    data = load_settings()
    data["splitter_sizes"] = list(sizes)
    save_settings(data)


def get_close_to_tray() -> bool:
    """Igaz, ha bezáráskor az app a tálcára kicsinyítve fusson tovább (alapból igen)."""
    data = load_settings()
    value = data.get("close_to_tray")
    return value if isinstance(value, bool) else True


# A Kuka (projekt/profil/feladat) alapértelmezett megőrzési ideje, ha a
# felhasználó még nem állított be sajátot - ugyanaz, mint a storage.py
# TRASH_MAX_AGE_DAYS konstansa (itt nem importáljuk onnan, hogy a settings
# modul ne kösse magát a core réteghez).
DEFAULT_TRASH_RETENTION_DAYS = 30


def get_trash_auto_purge_enabled() -> bool:
    """Igaz, ha a Kuka tartalma a megőrzési idő után automatikusan,
    véglegesen törlődjön induláskor (alapból igen)."""
    data = load_settings()
    value = data.get("trash_auto_purge_enabled")
    return value if isinstance(value, bool) else True


def get_trash_retention_days() -> int:
    """A Kuka megőrzési ideje napokban (alapból 30)."""
    data = load_settings()
    value = data.get("trash_retention_days")
    return value if isinstance(value, int) and value > 0 else DEFAULT_TRASH_RETENTION_DAYS


# (név, logging szint, szín) - ez a sorrend jelenik meg a legördülőkben
LOG_LEVELS = [
    ("DEBUG", logging.DEBUG, "#8a8a8a"),
    ("INFO", logging.INFO, "#3fa7ff"),
    ("WARNING", logging.WARNING, "#e0a020"),
    ("ERROR", logging.ERROR, "#e05050"),
    ("CRITICAL", logging.CRITICAL, "#ff2020"),
]


def get_log_level_name() -> str:
    """Visszaadja a mentett naplózási szint NEVÉT (pl. 'INFO'), alapból 'INFO'."""
    data = load_settings()
    name = data.get("log_level")
    valid_names = {n for n, _v, _c in LOG_LEVELS}
    return name if name in valid_names else "INFO"


def get_log_level() -> int:
    """Visszaadja a mentett naplózási szintet numerikusan (logging.DEBUG stb.)."""
    return logging.getLevelName(get_log_level_name())


class ToggleSwitch(QAbstractButton):
    """Klasszikus csúszka-kapcsoló (iOS/Android-stílusú): balra=ki (szürke),
    jobbra=be (zöld), animált gomb-csúszással.

    Checkable QAbstractButton — a checked állapot Qt-szinten is lekérdezhető
    (isChecked()), és a toggled(bool) szignál a szokásos módon jelez.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(48, 26)

        self._knob_position = 3.0  # a gomb bal széle, pixelben (animált érték)
        self._animation = QPropertyAnimation(self, b"knob_position", self)
        self._animation.setDuration(150)

        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked: bool) -> None:
        end_value = self.width() - self.height() + 3.0 if checked else 3.0
        self._animation.stop()
        self._animation.setStartValue(self._knob_position)
        self._animation.setEndValue(end_value)
        self._animation.start()

    def get_knob_position(self) -> float:
        return self._knob_position

    def set_knob_position(self, value: float) -> None:
        self._knob_position = value
        self.update()

    knob_position = Property(float, get_knob_position, set_knob_position)

    def setChecked(self, checked: bool) -> None:
        # Kezdeti / kódból történő állítás esetén (nem felhasználói
        # kattintás) a gomb pozíciója animáció nélkül, azonnal ugorjon a
        # helyére - az animáció csak a toggled-jelzésen keresztüli,
        # felhasználó általi váltáskor fusson (lásd _on_toggled).
        super().setChecked(checked)
        self._knob_position = self.width() - self.height() + 3.0 if checked else 3.0
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        track_color = QColor("#2ecc71") if self.isChecked() else QColor("#c0c3c9")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(
            0, 0, self.width(), self.height(), self.height() / 2, self.height() / 2
        )

        knob_diameter = self.height() - 6
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(int(self._knob_position), 3, knob_diameter, knob_diameter)

        painter.end()


# Az első profil neve, amikor a "Több profil" kapcsolót bekapcsolják -
# a felhasználó ezt később átnevezheti a ProjectDialog profil-váltó sávján.
DEFAULT_FIRST_PROFILE_NAME = "Alap"


class SettingsDialog(QDialog):
    """Az alkalmazás beállítás ablaka."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        projects_dir: Path | None = None,
        only_trash: bool = False,
        sync_controller=None,
        start_page: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SettingsDialog")
        # Adatszinkron (tervezo/ui/data_sync_ui.py vezérlője) – a „Szinkronizálás” laphoz;
        # start_page="sync": rögtön ezen a lapon nyílik (pl. ha még nincs beállítva)
        self._sync = sync_controller
        self._start_page = start_page

        self.setWindowTitle(tr("settings.title"))
        self.setMinimumSize(600, 400)

        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))

        self._projects_dir = projects_dir
        # Ha igaz (a Kuka ablak "Beállítások" menüpontja nyitja meg), csak
        # a Kuka lapot mutatjuk, kategória-fa nélkül - a többi beállítás
        # innen nem elérhető, ahogy azt kérték.
        self._only_trash = only_trash

        # Projektenkénti "Több profil" kapcsoló-állapotok: Path -> bool.
        # A kezdeti (dialógus-nyitáskori) állapotot is eltároljuk, hogy az
        # accept()-ben csak azokra a projektekre hívjunk enable/disable-t,
        # amiknél a felhasználó ténylegesen váltott - a kapcsoló maga csak
        # a "Rendben" gombra hat, nem azonnal (lásd _on_project_toggle_changed
        # docstringje).
        self._project_toggles: dict[Path, ToggleSwitch] = {}
        self._project_initial_state: dict[Path, bool] = {}

        self._build_ui()

    # ---------- UI felépítés ----------
    def _build_ui(self) -> None:
        main_layout = QVBoxLayout(self)

        content_layout = QHBoxLayout()
        main_layout.addLayout(content_layout)

        # --- Bal oldal: kategória-fa (kinyitható/becsukható csoportokkal) ---
        self.category_tree = QTreeWidget()
        self.category_tree.setObjectName("SettingsCategoryTree")
        self.category_tree.setHeaderHidden(True)
        self.category_tree.setFixedWidth(190)
        self.category_tree.setIconSize(QSize(18, 18))
        content_layout.addWidget(self.category_tree)

        # --- Jobb oldal: a kiválasztott kategóriának megfelelő tartalom ---
        self.pages = QStackedWidget()
        content_layout.addWidget(self.pages, stretch=1)

        if self._only_trash:
            self.category_tree.setVisible(False)
            self.pages.addWidget(self._build_trash_page())
            self.pages.setCurrentIndex(0)

            button_box = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok
                | QDialogButtonBox.StandardButton.Cancel
            )
            button_box.accepted.connect(self.accept)
            button_box.rejected.connect(self.reject)
            main_layout.addWidget(button_box)
            return

        # Kategóriák felépítése:
        #   Általános
        #   Megjelenés
        #       Nyelv
        #       Oldalsáv
        #   Feladatok
        #   Projektek
        #       <projekt1>
        #       <projekt2>
        #       ...
        general_item = self._add_top_category(
            tr("settings.category.general"),
            self._build_general_page(),
            "configure",
        )
        appearance_item = self._add_top_category(
            tr("settings.category.appearance"),
            self._build_appearance_page(),
            "view-visible",
        )
        self._add_child_category(
            appearance_item,
            tr("settings.category.language"),
            self._build_language_page(),
            "languages",
        )
        self._add_child_category(
            appearance_item,
            tr("settings.category.theme"),
            self._build_theme_page(),
            "draw-brush",
        )
        self._add_child_category(
            appearance_item,
            tr("settings.category.sidebar_mode"),
            self._build_view_mode_page(),
            "view-split-left-right",
        )
        self._add_top_category(
            tr("settings.category.tasks"), self._build_tasks_page(), "view-task"
        )
        self._add_top_category(
            tr("settings.category.trash"), self._build_trash_page(), "user-trash"
        )
        sync_item = None
        self._sync_item = None
        if self._sync is not None:
            sync_item = self._add_top_category(
                tr("settings.category.sync"), self._build_sync_page(), "folder-sync"
            )
            self._sync_item = sync_item

        projects_item = self._add_top_category(
            tr("settings.category.projects"),
            self._build_projects_overview_page(),
            "document-open-folder",
        )
        self._build_project_child_categories(projects_item)

        appearance_item.setExpanded(True)

        self.category_tree.currentItemChanged.connect(self._on_category_changed)
        self.category_tree.setCurrentItem(sync_item if (self._start_page == "sync" and sync_item)
                                          else general_item)

        # --- Alsó gombsor ---
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def _category_icon(self, icon_name: str | None) -> QIcon:
        """Téma-ikon a kategóriához, a téma szövegszínére festve.

        A Breeze egyszínű ikonjai sötét témában a sötét háttéren alig látszanának,
        ezért egyszínűre (a fa szövegszínére) színezzük őket. Ha a témában nincs
        ilyen ikon, üres ikont adunk (nem hiba).
        """
        if not icon_name:
            return QIcon()
        icon = QIcon.fromTheme(icon_name)
        if icon.isNull():
            return QIcon()
        pixmap = icon.pixmap(QSize(36, 36))  # 2x a 18 px-es megjelenítéshez
        if pixmap.isNull():
            return icon
        color = QColor("#e6ebf3" if get_theme() == "dark" else "#1e2633")
        painter = QPainter(pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), color)
        painter.end()
        return QIcon(pixmap)

    def _add_top_category(
        self, name: str, page: QWidget, icon: str | None = None
    ) -> QTreeWidgetItem:
        item = QTreeWidgetItem([name])
        item.setIcon(0, self._category_icon(icon))
        self.category_tree.addTopLevelItem(item)
        self.pages.addWidget(page)
        item.setData(0, Qt.ItemDataRole.UserRole, self.pages.count() - 1)
        return item

    def _add_child_category(
        self,
        parent_item: QTreeWidgetItem,
        name: str,
        page: QWidget,
        icon: str | None = None,
    ) -> QTreeWidgetItem:
        item = QTreeWidgetItem([name])
        item.setIcon(0, self._category_icon(icon))
        parent_item.addChild(item)
        self.pages.addWidget(page)
        item.setData(0, Qt.ItemDataRole.UserRole, self.pages.count() - 1)
        return item

    def _on_category_changed(
        self, current: QTreeWidgetItem | None, _previous: QTreeWidgetItem | None
    ) -> None:
        if current is None:
            return
        idx = current.data(0, Qt.ItemDataRole.UserRole)
        if idx is not None:
            self.pages.setCurrentIndex(idx)

    # ---------- Egyes oldalak ----------
    def _build_general_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        self.close_to_tray_checkbox = QCheckBox(tr("general.close_to_tray"))
        self.close_to_tray_checkbox.setChecked(get_close_to_tray())
        layout.addWidget(self.close_to_tray_checkbox)

        layout.addWidget(QLabel(tr("settings.placeholder.general")))
        layout.addStretch()
        return page

    def _build_appearance_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(tr("settings.placeholder.appearance")))
        layout.addStretch()
        return page

    def _build_language_page(self) -> QWidget:
        page = QWidget()
        layout = QFormLayout(page)

        self.language_combo = QComboBox()
        self.language_combo.addItem(tr("settings.language.hungarian"), userData="hu")
        self.language_combo.addItem(tr("settings.language.english"), userData="en")

        current_idx = self.language_combo.findData(get_language())
        if current_idx >= 0:
            self.language_combo.setCurrentIndex(current_idx)

        layout.addRow(tr("settings.language.label"), self.language_combo)
        return page

    def _build_theme_page(self) -> QWidget:
        page = QWidget()
        layout = QFormLayout(page)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem(tr("settings.theme.light"), userData="light")
        self.theme_combo.addItem(tr("settings.theme.dark"), userData="dark")

        current_idx = self.theme_combo.findData(get_theme())
        if current_idx >= 0:
            self.theme_combo.setCurrentIndex(current_idx)

        layout.addRow(tr("settings.theme.label"), self.theme_combo)

        from tervezo.ui.theme import available_styles

        self.theme_style_combo = QComboBox()
        for style_name in available_styles():
            self.theme_style_combo.addItem(
                tr(f"settings.theme.style_{style_name}"), userData=style_name
            )
        style_idx = self.theme_style_combo.findData(get_theme_style())
        self.theme_style_combo.setCurrentIndex(max(style_idx, 0))
        layout.addRow(tr("settings.theme.style_label"), self.theme_style_combo)

        self.card_status_combo = QComboBox()
        self.card_status_combo.addItem(
            tr("settings.card_status.dot"), userData="dot"
        )
        self.card_status_combo.addItem(
            tr("settings.card_status.label"), userData="label"
        )
        idx = self.card_status_combo.findData(get_card_status_style())
        if idx >= 0:
            self.card_status_combo.setCurrentIndex(idx)
        layout.addRow(tr("settings.card_status.label_row"), self.card_status_combo)
        return page

    def _build_view_mode_page(self) -> QWidget:
        page = QWidget()
        layout = QFormLayout(page)

        self.view_mode_combo = QComboBox()
        self.view_mode_combo.addItem(
            tr("settings.general.view_mode.dialog"), userData="dialog"
        )
        self.view_mode_combo.addItem(
            tr("settings.general.view_mode.sidebar"), userData="sidebar"
        )

        current_idx = self.view_mode_combo.findData(get_project_view_mode())
        if current_idx >= 0:
            self.view_mode_combo.setCurrentIndex(current_idx)

        layout.addRow(tr("settings.general.view_mode.label"), self.view_mode_combo)
        return page

    def _build_tasks_page(self) -> QWidget:
        # Késleltetett (lazy) import: a tervezo.core.storage a settings
        # csomagot importálja (models.py -> settings.translations), így egy
        # modul-szintű "from tervezo.core.storage import Storage" itt fenn
        # körkörös importot okozna. Metóduson belül importolva a hívás
        # időpontjában mindkét modul már teljesen be van töltve.
        from tervezo.core.storage import Storage

        page = QWidget()
        outer_layout = QVBoxLayout(page)

        outer_layout.addWidget(QLabel(tr("settings.tasks.template_tasks_label")))

        # Lista + jobb oldali gombsor - ez a "keret" a sablon-tételek
        # szerkesztéséhez. A self._template_tasks a memóriabeli munkapéldány,
        # csak a dialógus OK gombjára íródik ki a JSON fájlba.
        row_layout = QHBoxLayout()
        outer_layout.addLayout(row_layout, 1)

        self._storage = Storage()
        self._template_tasks: list[dict] = self._storage.read_template_tasks()

        self.template_tasks_list = QListWidget()
        for item in self._template_tasks:
            self.template_tasks_list.addItem(QListWidgetItem(item["title"]))
        row_layout.addWidget(self.template_tasks_list, 1)

        button_col = QVBoxLayout()
        add_btn = QPushButton(tr("settings.tasks.add_btn"))
        edit_btn = QPushButton(tr("settings.tasks.edit_btn"))
        remove_btn = QPushButton(tr("settings.tasks.remove_btn"))
        add_btn.clicked.connect(self._on_template_task_add)
        edit_btn.clicked.connect(self._on_template_task_edit)
        remove_btn.clicked.connect(self._on_template_task_remove)
        button_col.addWidget(add_btn)
        button_col.addWidget(edit_btn)
        button_col.addWidget(remove_btn)
        button_col.addStretch(1)
        row_layout.addLayout(button_col)

        return page

    # ---------- Feladatok lap: sablon-tételek szerkesztése ----------
    def _next_template_task_id(self) -> str:
        """Új, egyedi 'custom_N' azonosító a kézzel felvett tételeknek."""
        existing_ids = {item["id"] for item in self._template_tasks}
        n = 1
        while f"custom_{n}" in existing_ids:
            n += 1
        return f"custom_{n}"

    def _on_template_task_add(self) -> None:
        title, ok = QInputDialog.getText(
            self, tr("settings.tasks.add_btn"), tr("settings.tasks.title_prompt")
        )
        title = title.strip()
        if not ok or not title:
            return

        self._template_tasks.append(
            {"id": self._next_template_task_id(), "title": title}
        )
        self.template_tasks_list.addItem(QListWidgetItem(title))

    def _on_template_task_edit(self) -> None:
        row = self.template_tasks_list.currentRow()
        if row < 0:
            return

        current_title = self._template_tasks[row]["title"]
        title, ok = QInputDialog.getText(
            self,
            tr("settings.tasks.edit_btn"),
            tr("settings.tasks.title_prompt"),
            text=current_title,
        )
        title = title.strip()
        if not ok or not title:
            return

        self._template_tasks[row]["title"] = title
        self.template_tasks_list.item(row).setText(title)

    def _on_template_task_remove(self) -> None:
        row = self.template_tasks_list.currentRow()
        if row < 0:
            return

        confirm = QMessageBox.question(
            self,
            tr("settings.tasks.remove_btn"),
            tr(
                "settings.tasks.remove_confirm",
                title=self._template_tasks[row]["title"],
            ),
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        del self._template_tasks[row]
        self.template_tasks_list.takeItem(row)

    # ---------- Kuka lap ----------
    def _build_trash_page(self) -> QWidget:
        page = QWidget()
        layout = QFormLayout(page)

        self.trash_auto_purge_checkbox = QCheckBox(
            tr("settings.trash.auto_purge_label")
        )
        self.trash_auto_purge_checkbox.setChecked(get_trash_auto_purge_enabled())
        layout.addRow(self.trash_auto_purge_checkbox)

        self.trash_retention_label = QLabel(tr("settings.trash.retention_days_label"))

        self.trash_retention_spin = QSpinBox()
        self.trash_retention_spin.setRange(1, 3650)
        self.trash_retention_spin.setValue(get_trash_retention_days())

        auto_purge_on = self.trash_auto_purge_checkbox.isChecked()
        self.trash_retention_label.setEnabled(auto_purge_on)
        self.trash_retention_spin.setEnabled(auto_purge_on)
        # A checkbox ki/bekapcsolása a mezőt ÉS a feliratát is szürkítse -
        # setEnabled(False) mindkettőn a "letiltott" paletta szerint jelenik meg.
        self.trash_auto_purge_checkbox.toggled.connect(
            self.trash_retention_label.setEnabled
        )
        self.trash_auto_purge_checkbox.toggled.connect(
            self.trash_retention_spin.setEnabled
        )
        layout.addRow(self.trash_retention_label, self.trash_retention_spin)

        return page

    # ---------- Szinkronizálás lap ----------
    def _build_sync_page(self) -> QWidget:
        """Adatok szinkronizálása a GitHubbal – három fül:
        Fiók (a privát adat-tároló, leírás, SSH-kulcsok), Általános (automatikus szinkron,
        időzítések), Fejlesztői (részletes napló, értesítések). Az OK köti be / menti."""
        from tervezo.core import data_sync

        c = self._sync
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        self.sync_tabs = QTabWidget()
        outer.addWidget(self.sync_tabs)

        # ---------- Fiók: hova szinkronizál, hogyan kell beállítani
        account = QWidget()
        layout = QVBoxLayout(account)
        intro = QLabel(tr("settings.sync.intro"))
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(intro)
        repos = QLabel(tr("settings.sync.repos_note"))
        repos.setWordWrap(True)
        repos.setTextFormat(Qt.TextFormat.RichText)
        repos.setObjectName("SettingsHint")
        layout.addWidget(repos)

        links = QHBoxLayout()
        new_repo = QPushButton(tr("settings.sync.create_repo"))
        new_repo.setToolTip("https://github.com/new?name=szoftvertervezo-adat&visibility=private")
        new_repo.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl("https://github.com/new?name=szoftvertervezo-adat&visibility=private")))
        keys = QPushButton(tr("settings.sync.ssh_keys"))
        keys.setToolTip("https://github.com/settings/keys")
        keys.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/settings/keys")))
        links.addWidget(new_repo)
        links.addWidget(keys)
        links.addStretch(1)
        layout.addLayout(links)

        form = QFormLayout()
        self.sync_url_edit = QLineEdit(c.current_url() or "")
        self.sync_url_edit.setPlaceholderText("git@github.com:felhasznalo/szoftvertervezo-adat.git")
        if not self.sync_url_edit.text():
            self.sync_url_edit.setText(c.suggested_url())
        self._sync_initial_url = c.current_url()
        check = QPushButton(tr("settings.sync.check"))
        check.clicked.connect(self._check_sync_url)
        url_row = QHBoxLayout()
        url_row.addWidget(self.sync_url_edit, 1)
        url_row.addWidget(check)
        form.addRow(tr("settings.sync.url"), url_row)
        self.sync_check_label = QLabel()
        self.sync_check_label.setWordWrap(True)
        form.addRow("", self.sync_check_label)
        why = QLabel(f"<a href='help:adatszinkron'>{tr('settings.sync.why_prefilled')}</a>")
        why.setTextFormat(Qt.TextFormat.RichText)
        why.setToolTip(tr("settings.sync.why_prefilled_tip"))
        why.linkActivated.connect(self._open_help_link)
        form.addRow("", why)
        layout.addLayout(form)
        state = QLabel(tr("settings.sync.state", state=c.indicator.text()) if c.configured()
                       else tr("settings.sync.not_set"))
        state.setWordWrap(True)
        layout.addWidget(state)
        layout.addStretch()
        self.sync_tabs.addTab(account, tr("settings.sync.tab.account"))

        # ---------- Általános: automatikus szinkron és időzítések
        general = QWidget()
        glayout = QVBoxLayout(general)
        gform = QFormLayout()
        self.sync_auto_checkbox = QCheckBox(tr("sync.dialog.auto"))
        self.sync_auto_checkbox.setToolTip(tr("sync.dialog.auto_tip"))
        self.sync_auto_checkbox.setChecked(c.auto_enabled())
        gform.addRow(self.sync_auto_checkbox)
        # Feltöltés ennyi nyugalom után (a módosítás óta változatlan) – kipróbálható, melyik jobb
        self.sync_idle_combo = QComboBox()
        for seconds in c.idle_choices:
            label = tr("settings.sync.idle_minute") if seconds == 60 else tr("settings.sync.idle_seconds", n=str(seconds))
            self.sync_idle_combo.addItem(label, seconds)
        self.sync_idle_combo.setCurrentIndex(max(0, self.sync_idle_combo.findData(c.idle_seconds())))
        self.sync_idle_combo.setToolTip(tr("settings.sync.idle_tip"))
        gform.addRow(tr("settings.sync.idle"), self.sync_idle_combo)
        # A másik gép változásai: ilyen gyakran néz rá (könnyű lekérdezés, ha nincs új, nem tölt le)
        self.sync_download_combo = QComboBox()
        for seconds in c.download_choices:
            label = (tr("settings.sync.every_seconds", n=str(seconds)) if seconds < 60
                     else tr("settings.sync.every_minutes", n=str(seconds // 60)))
            self.sync_download_combo.addItem(label, seconds)
        self.sync_download_combo.setCurrentIndex(max(0, self.sync_download_combo.findData(c.download_seconds())))
        self.sync_download_combo.setToolTip(tr("settings.sync.download_tip"))
        gform.addRow(tr("settings.sync.download"), self.sync_download_combo)
        for combo in (self.sync_idle_combo, self.sync_download_combo):
            combo.setEnabled(self.sync_auto_checkbox.isChecked())
            self.sync_auto_checkbox.toggled.connect(combo.setEnabled)
        glayout.addLayout(gform)
        where = QLabel(tr("settings.sync.where", folder=str(c.repo), branch=c.branch))
        where.setWordWrap(True)
        where.setObjectName("SettingsHint")
        glayout.addWidget(where)
        glayout.addStretch()
        self.sync_tabs.addTab(general, tr("settings.sync.tab.general"))

        # ---------- Fejlesztői: hibakereséshez
        dev = QWidget()
        dlayout = QVBoxLayout(dev)
        dev_hint = QLabel(tr("settings.sync.dev_title"))
        dev_hint.setObjectName("SettingsHint")
        dlayout.addWidget(dev_hint)
        self.sync_verbose_checkbox = QCheckBox(tr("settings.sync.verbose"))
        self.sync_verbose_checkbox.setToolTip(tr("settings.sync.verbose_tip"))
        self.sync_verbose_checkbox.setChecked(c.flag("verbose"))
        self.sync_toast_checkbox = QCheckBox(tr("settings.sync.toast_all"))
        self.sync_toast_checkbox.setToolTip(tr("settings.sync.toast_tip"))
        self.sync_toast_checkbox.setChecked(c.flag("toast"))
        dlayout.addWidget(self.sync_verbose_checkbox)
        dlayout.addWidget(self.sync_toast_checkbox)
        log_hint = QLabel(tr("settings.sync.log_hint"))
        log_hint.setWordWrap(True)
        log_hint.setObjectName("SettingsHint")
        dlayout.addWidget(log_hint)
        dlayout.addStretch()
        self.sync_tabs.addTab(dev, tr("settings.sync.tab.dev"))

        # Még nincs bekötve: a Fiók fülön nyílik; egyébként az Általános a napi használathoz
        self.sync_tabs.setCurrentIndex(1 if c.configured() else 0)
        self._data_sync = data_sync
        return page

    def _check_sync_url(self) -> None:
        url = self.sync_url_edit.text().strip()
        if not url:
            self.sync_check_label.setText(tr("settings.sync.empty"))
            return
        if self._data_sync.is_code_repo(url, self._sync.code_dir):
            self.sync_check_label.setText(f"<span style='color:#DA4453'>{tr('settings.sync.is_code')}</span>")
            return
        from PySide6.QtWidgets import QApplication

        self.sync_check_label.setText(tr("settings.sync.checking"))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        QApplication.processEvents()
        try:
            result = self._data_sync.check_url(url)
        finally:
            QApplication.restoreOverrideCursor()
        if result.ok:
            self.sync_check_label.setText(f"<span style='color:#27AE60'>✔ {tr('settings.sync.ok')}</span>")
        else:
            self.sync_check_label.setText(f"<span style='color:#DA4453'>✖ {result.message}</span>")

    def _open_help_link(self, link: str) -> None:
        from tervezo.ui.help_topics import show_help

        show_help(self, link.removeprefix("help:") or None)

    def _apply_sync(self) -> bool:
        """Rendben: automatikus szinkron mentése; ha a cím változott, bekötés / átállítás.
        False: hiba volt – az ablak nyitva marad."""
        if self._sync is None:
            return True
        self._sync.set_auto(self.sync_auto_checkbox.isChecked())
        self._sync.set_idle_seconds(self.sync_idle_combo.currentData())
        self._sync.set_download_seconds(self.sync_download_combo.currentData())
        self._sync.set_flag("verbose", self.sync_verbose_checkbox.isChecked())
        self._sync.set_flag("toast", self.sync_toast_checkbox.isChecked())
        url = self.sync_url_edit.text().strip()
        if not url or url == (self._sync_initial_url or ""):
            return True
        ok, message = self._sync.apply_url(url)
        if not ok:
            QMessageBox.critical(self, tr("settings.category.sync"), message)
            if self._sync_item is not None:
                self.category_tree.setCurrentItem(self._sync_item)
            self.sync_tabs.setCurrentIndex(0)
        return ok

    # ---------- Projektek lap ----------
    def _build_projects_overview_page(self) -> QWidget:
        """A "Projektek" felső kategória saját lapja - egyelőre csak egy
        rövid tájékoztató szöveg; a tényleges beállítások projektenként,
        a gyerek-kategóriákon (lásd _build_project_child_categories)."""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(tr("settings.projects.overview_label")))
        layout.addStretch()
        return page

    def _build_project_child_categories(self, parent_item: QTreeWidgetItem) -> None:
        """Minden projekthez egy gyerek-kategória + saját beállítás-lap.

        Ha projects_dir nem lett átadva (pl. teszt-környezet), a fa üres
        marad ezen a ponton - ez nem hiba, csak semmi nem listázódik.
        """
        if self._projects_dir is None or not self._projects_dir.exists():
            return

        from tervezo.core.storage import Storage

        storage = Storage()
        for project_dir in storage.list_projects(self._projects_dir):
            project = storage.read_project(project_dir)
            self._add_child_category(
                parent_item,
                project.name,
                self._build_project_settings_page(project_dir),
                "folder-symbolic",
            )

    def _build_project_settings_page(self, project_dir: Path) -> QWidget:
        """Egy adott projekt beállítás-lapja: jelenleg a "Több profil"
        kapcsoló. Később ide kerülhetnek további, projektenkénti
        beállítások is.
        """
        from tervezo.core.storage import Storage

        storage = Storage()
        project = storage.read_project(project_dir)

        page = QWidget()
        layout = QFormLayout(page)

        toggle = ToggleSwitch()
        toggle.setChecked(project.profiles_enabled)
        self._project_toggles[project_dir] = toggle
        self._project_initial_state[project_dir] = project.profiles_enabled

        layout.addRow(tr("settings.projects.multi_profile_label"), toggle)

        return page

    # ---------- Mentés ----------
    def _apply_project_toggle_changes(self) -> bool:
        """A projektenkénti "Több profil" kapcsolók végleges alkalmazása.

        Csak azokra a projektekre hívunk enable_profiles/disable_profiles-t,
        amiknél a dialógus megnyitása óta ténylegesen változott a kapcsoló
        állása - a kapcsoló maga csak vizuális, egészen a "Rendben" gombig.

        Kikapcsoláskor, ha a projektnek több aktív profilja is van, meg
        kell kérdezni, melyiket tartsa meg - ha a felhasználó ezt a
        kérdést Mégse-vel zárja le, az egész accept() megszakad (False-t
        adunk vissza), hogy a dialógus nyitva maradjon, és a kapcsoló ne
        vesszen el állapotában.
        """
        from tervezo.core.storage import Storage

        storage = Storage()

        for project_dir, toggle in self._project_toggles.items():
            was_enabled = self._project_initial_state[project_dir]
            is_enabled = toggle.isChecked()

            if was_enabled == is_enabled:
                continue

            if is_enabled:
                storage.enable_profiles(project_dir, DEFAULT_FIRST_PROFILE_NAME)
            else:
                active_names = storage.list_active_profile_names(project_dir)
                if len(active_names) <= 1:
                    keep_name = (
                        active_names[0]
                        if active_names
                        else (DEFAULT_FIRST_PROFILE_NAME)
                    )
                else:
                    confirm = QMessageBox.question(
                        self,
                        tr("settings.projects.disable_multi_warning_title"),
                        tr(
                            "settings.projects.disable_multi_warning_text",
                            name=project_dir.name,
                        ),
                    )
                    if confirm != QMessageBox.StandardButton.Yes:
                        return False

                    keep_name, ok = QInputDialog.getItem(
                        self,
                        tr("settings.projects.disable_pick_title"),
                        tr(
                            "settings.projects.disable_pick_label",
                            name=project_dir.name,
                        ),
                        active_names,
                        0,
                        editable=False,
                    )
                    if not ok:
                        return False

                storage.disable_profiles(project_dir, keep_profile_name=keep_name)

        return True

    def _apply_theme_live(self, theme: str, style: str) -> None:
        """Azonnal alkalmazza az új témát a futó alkalmazásra, újraindítás
        nélkül - a QSS élőben cserélhető a már létrehozott widgeteken is.
        """
        from PySide6.QtWidgets import QApplication

        from tervezo.ui.theme import apply_theme

        app = QApplication.instance()
        if app is not None:
            apply_theme(app, theme, style)

    def accept(self) -> None:
        if self._only_trash:
            data = load_settings()
            data["trash_auto_purge_enabled"] = self.trash_auto_purge_checkbox.isChecked()
            data["trash_retention_days"] = self.trash_retention_spin.value()
            save_settings(data)
            super().accept()
            return

        if not self._apply_project_toggle_changes():
            return
        if not self._apply_sync():
            return

        selected_language = self.language_combo.currentData()
        selected_view_mode = self.view_mode_combo.currentData()
        selected_theme = self.theme_combo.currentData()

        data = load_settings()

        if selected_language:
            set_language(selected_language)
            data["language"] = selected_language

        if selected_view_mode:
            data["project_view_mode"] = selected_view_mode

        selected_style = self.theme_style_combo.currentData() or "default"
        if selected_theme and (
            selected_theme != get_theme_mode() or selected_style != get_theme_style()
        ):
            data["theme_mode"] = selected_theme
            data["theme_style"] = selected_style
            data.pop("theme", None)  # régi kulcs, a theme_mode váltja
            self._apply_theme_live(selected_theme, selected_style)

        selected_card_status = self.card_status_combo.currentData()
        if selected_card_status:
            data["card_status_style"] = selected_card_status

        data["close_to_tray"] = self.close_to_tray_checkbox.isChecked()
        data["trash_auto_purge_enabled"] = self.trash_auto_purge_checkbox.isChecked()
        data["trash_retention_days"] = self.trash_retention_spin.value()

        self._storage.write_template_tasks(self._template_tasks)

        save_settings(data)

        super().accept()
