"""Súgó → Témakörök (Shift+F1) – a PyStudio Mini súgójának mintájára.

    ┌ Szoftver-Tervező – Súgó ────────────────────────────────────────────┐
    │ [◀] [▶] [⌂ Főoldal]   [ Keresés a súgóban…                      ]   │
    │ Első lépések        │ # Adatok szinkronizálása                      │
    │ Adatok helye        │ ## Miért van előre kitöltve a cím?            │
    │ Adatszinkron      ▸ │ …                                             │
    └─────────────────────┴───────────────────────────────────────────────┘

A témakörök a tervezo/help/*.md fájlok (a fájlnév eleji szám a sorrend, a többi
az azonosító: 03-adatszinkron.md → help:adatszinkron). Hivatkozás egy másik
témakörre: [szöveg](help:kuka). A súgó szándékosan NEM tartalmaz személyes
adatot (felhasználónevet, gépnevet, címet) – mindig általános példákkal.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from settings.translations import tr

HELP_DIR = Path(__file__).resolve().parent.parent / "help"
ID_ROLE = Qt.ItemDataRole.UserRole


@dataclass
class Topic:
    key: str
    title: str
    text: str


def load_topics() -> list[Topic]:
    topics = []
    for path in sorted(HELP_DIR.glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        key = re.sub(r"^\d+-", "", path.stem)
        first = next(
            (line for line in text.splitlines() if line.startswith("# ")), f"# {key}"
        )
        topics.append(Topic(key, first[2:].strip(), text))
    return topics


class HelpWindow(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("help.window_title"))
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.resize(1000, 680)
        self.topics = load_topics()
        self._by_key = {t.key: t for t in self.topics}
        self._history: list[str] = []
        self._position = -1

        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.back = self._tool("◀", tr("help.back"), self.go_back)
        self.forward = self._tool("▶", tr("help.forward"), self.go_forward)
        home = self._tool(
            tr("help.home"),
            tr("help.home_tip"),
            lambda: self.topics and self.show_topic(self.topics[0].key),
        )
        bar.addWidget(self.back)
        bar.addWidget(self.forward)
        bar.addWidget(home)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("help.search_placeholder"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._find_next)
        bar.addWidget(self.search, 1)
        layout.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.list = QListWidget()
        for topic in self.topics:
            item = QListWidgetItem(topic.title)
            item.setData(ID_ROLE, topic.key)
            self.list.addItem(item)
        self.list.currentItemChanged.connect(
            lambda item, _prev: (
                item is not None and self.show_topic(item.data(ID_ROLE), record=True)
            )
        )
        split.addWidget(self.list)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(self._on_link)
        split.addWidget(self.view)
        split.setStretchFactor(1, 1)
        split.setSizes([240, 760])
        layout.addWidget(split, 1)

        bottom = QHBoxLayout()
        self.found = QLabel("")
        bottom.addWidget(self.found)
        bottom.addStretch(1)
        close = QPushButton(tr("help.close"))
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        layout.addLayout(bottom)

        if self.topics:
            self.show_topic(self.topics[0].key)

    def _tool(self, text: str, tip: str, slot) -> QToolButton:
        button = QToolButton()
        button.setText(text)
        button.setToolTip(tip)
        button.setAutoRaise(True)
        button.clicked.connect(slot)
        return button

    # ------------------------------------------------------------ navigáció

    def show_topic(self, key: str, record: bool = True) -> None:
        topic = self._by_key.get(key)
        if topic is None:
            return
        self.view.setMarkdown(topic.text)
        if record and (self._position < 0 or self._history[self._position] != key):
            self._history = self._history[: self._position + 1] + [key]
            self._position = len(self._history) - 1
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(ID_ROLE) == key and self.list.currentItem() is not item:
                self.list.blockSignals(True)
                self.list.setCurrentItem(item)
                self.list.blockSignals(False)
        self.back.setEnabled(self._position > 0)
        self.forward.setEnabled(self._position < len(self._history) - 1)
        if self.search.text():
            self._find_next(from_top=True)

    def go_back(self) -> None:
        if self._position > 0:
            self._position -= 1
            self.show_topic(self._history[self._position], record=False)

    def go_forward(self) -> None:
        if self._position < len(self._history) - 1:
            self._position += 1
            self.show_topic(self._history[self._position], record=False)

    def _on_link(self, url: QUrl) -> None:
        text = url.toString()
        if text.startswith("help:"):
            self.show_topic(text[5:])
        else:
            QDesktopServices.openUrl(url)

    # ------------------------------------------------------------ keresés

    def _filter(self, query: str) -> None:
        """Csak azok a témakörök látszanak, amelyekben szerepel a keresett szöveg."""
        query = query.strip().casefold()
        hits = 0
        for row in range(self.list.count()):
            item = self.list.item(row)
            topic = self._by_key[item.data(ID_ROLE)]
            visible = not query or query in topic.text.casefold()
            item.setHidden(not visible)
            hits += visible
        self.found.setText(tr("help.found", n=str(hits)) if query else "")
        current = self.list.currentItem()
        if query and (current is None or current.isHidden()):
            first = next(
                (
                    self.list.item(r)
                    for r in range(self.list.count())
                    if not self.list.item(r).isHidden()
                ),
                None,
            )
            if first is not None:
                self.list.setCurrentItem(first)
        elif query:
            self._find_next(from_top=True)

    def _find_next(self, from_top: bool = False) -> None:
        """Enter: a következő előfordulás kijelölése a megnyitott témakörben."""
        query = self.search.text().strip()
        if not query:
            return
        if from_top:
            cursor = self.view.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            self.view.setTextCursor(cursor)
        if not self.view.find(query) and not from_top:
            cursor = self.view.textCursor()
            cursor.movePosition(cursor.MoveOperation.Start)
            self.view.setTextCursor(cursor)
            self.view.find(query)


def show_help(anchor: QWidget, key: str | None = None) -> HelpWindow:
    """Megnyitja (vagy előhozza) a súgót; főablakonként egy példány. Modális
    ablakból (pl. Beállítások) hívva annak gyereke lesz, hogy kattintható maradjon."""
    window = anchor.window()
    dialog = window.findChild(HelpWindow, options=Qt.FindChildOption.FindDirectChildrenOnly)
    if dialog is None:
        dialog = HelpWindow(window)
    if key:
        dialog.show_topic(key)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
    return dialog
