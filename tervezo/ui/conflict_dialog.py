"""Ütközés-ablak az adatszinkronhoz: mi változott ezen és a másik gépen (emberi nyelven),
melyik gép és mikor – és melyik változat maradjon az ütköző tételeknél.

    ┌ Ütközés ───────────────────────────────────────────────────────────┐
    │ Ütköző tétel: ⚠ „Build” projekt feladatai                           │
    │ ┌ Ezen a gépen (gép-A) ──────┐ ┌ A másik gépen (gép-B) ─────────┐ │
    │ │ utoljára: ma 10:12         │ │ utoljára: ma 10:40             │ │
    │ │ ⚠ „Teszt”: következő → kész│ │ ⚠ „Teszt” → „Teszt v2”         │ │
    │ │ • Napló szerkesztve        │ │ • új projekt: „Zene”           │ │
    │ └────────────────────────────┘ └────────────────────────────────┘ │
    │ [Az itteni marad] [A másik gépé marad]          [Később döntök]    │
    └────────────────────────────────────────────────────────────────────┘

Eredmény (exec_choice): True = az itteni marad, False = a másik gépé, None = később.
"""

from __future__ import annotations

import html
from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from settings.translations import tr

from ..core.change_summary import ConflictInfo, SideInfo


def friendly_time(stamp: str) -> str:
    """„2026-12-05 10:12” → „ma 10:12” / „tegnap 10:12” / „2026-12-03 10:12”."""
    try:
        when = datetime.strptime(stamp, "%Y-%m-%d %H:%M")
    except ValueError:
        return stamp or "–"
    today = date.today()
    if when.date() == today:
        return tr("conflict.today", time=when.strftime("%H:%M"))
    if when.date() == today - timedelta(days=1):
        return tr("conflict.yesterday", time=when.strftime("%H:%M"))
    return stamp


class ConflictDialog(QDialog):
    def __init__(self, info: ConflictInfo, this_host: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._choice: bool | None = None
        self.setWindowTitle(tr("conflict.title"))
        width, height = 860, 580
        screen = parent.screen() if parent is not None else None
        if screen is not None:
            avail = screen.availableGeometry()
            width = min(width, int(avail.width() * 0.9))
            height = min(height, int(avail.height() * 0.9))
        self.resize(width, height)
        self.setMinimumSize(560, 420)

        layout = QVBoxLayout(self)
        intro = QLabel(tr("conflict.intro"))
        intro.setWordWrap(True)
        layout.addWidget(intro)

        items = "".join(f"<li>⚠ {html.escape(item)}</li>" for item in info.items)
        items_label = QLabel(f"<b>{tr('conflict.items')}</b><ul style='margin-top:2px'>{items}</ul>")
        items_label.setTextFormat(Qt.TextFormat.RichText)
        items_label.setWordWrap(True)
        layout.addWidget(items_label)

        sides = QHBoxLayout()
        local_host = info.local.host or this_host
        remote_host = info.remote.host or tr("conflict.other_machine")
        sides.addWidget(self._side_box(tr("conflict.local_title", host=local_host), info.local))
        sides.addWidget(self._side_box(tr("conflict.remote_title", host=remote_host), info.remote))
        layout.addLayout(sides, 1)

        # Részletek: a nyers fájllista (összecsukva)
        self.details_button = QToolButton()
        self.details_button.setText(tr("conflict.details"))
        self.details_button.setCheckable(True)
        self.details_button.setArrowType(Qt.ArrowType.RightArrow)
        self.details_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.details_button.setAutoRaise(True)
        self.details_label = QLabel("<br>".join(html.escape(f) for f in info.files))
        self.details_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details_label.setVisible(False)
        self.details_button.toggled.connect(self._toggle_details)
        layout.addWidget(self.details_button)
        layout.addWidget(self.details_label)

        note = QLabel(tr("conflict.note"))
        note.setWordWrap(True)
        note.setObjectName("SettingsHint")
        layout.addWidget(note)

        buttons = QHBoxLayout()
        keep_local = QPushButton(tr("conflict.keep_local"))
        keep_local.setToolTip(tr("conflict.keep_local_tip", host=local_host))
        keep_local.clicked.connect(lambda: self._finish(True))
        keep_remote = QPushButton(tr("conflict.keep_remote"))
        keep_remote.setToolTip(tr("conflict.keep_remote_tip", host=remote_host))
        keep_remote.clicked.connect(lambda: self._finish(False))
        later = QPushButton(tr("conflict.later"))
        later.setToolTip(tr("conflict.later_tip"))
        later.clicked.connect(lambda: self._finish(None))
        for button in (keep_local, keep_remote):
            button.setAutoDefault(False)
        later.setDefault(True)  # egy véletlen Enter ne döntsön
        buttons.addWidget(keep_local)
        buttons.addWidget(keep_remote)
        buttons.addStretch(1)
        buttons.addWidget(later)
        layout.addLayout(buttons)

    def _side_box(self, title: str, side: SideInfo) -> QGroupBox:
        box = QGroupBox(title)
        box_layout = QVBoxLayout(box)
        when = QLabel(tr("conflict.last_change", time=friendly_time(side.time)))
        box_layout.addWidget(when)
        view = QTextBrowser()
        view.setOpenLinks(False)
        parts = []
        if side.conflict:
            rows = "".join(f"<li>{html.escape(line)}</li>" for line in side.conflict)
            parts.append(f"<p><b>⚠ {tr('conflict.section_conflict')}</b></p><ul>{rows}</ul>")
        else:
            parts.append(f"<p><b>⚠ {tr('conflict.section_conflict')}</b></p>"
                         f"<p><i>{tr('conflict.no_readable')}</i></p>")
        if side.other:
            rows = "".join(f"<li>{html.escape(line)}</li>" for line in side.other)
            parts.append(f"<p><b>• {tr('conflict.section_other')}</b></p>"
                         f"<ul style='color:gray'>{rows}</ul>")
        view.setHtml("".join(parts))
        box_layout.addWidget(view, 1)
        return box

    def _toggle_details(self, on: bool) -> None:
        self.details_label.setVisible(on)
        self.details_button.setArrowType(Qt.ArrowType.DownArrow if on else Qt.ArrowType.RightArrow)

    def _finish(self, choice: bool | None) -> None:
        self._choice = choice
        self.accept() if choice is not None else self.reject()

    def exec_choice(self) -> bool | None:
        self.exec()
        return self._choice
