"""Alkalmazás vizuális témájának betöltése és alkalmazása.

Két független választás: mód (light/dark) és téma-stílus
(default / breeze / oxygen). Az "default" a saját QSS (styles/light.qss,
styles/dark.qss); a breeze/oxygen natív Qt stílus + QPalette + native.qss.
Mentés: settings.json "theme_mode" és "theme_style" (get_theme_mode(),
get_theme_style() a settings.settings-ben).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QStyleFactory, QWidget

from config import (
    SPIN_ARROW_DOWN_DARK_PATH,
    SPIN_ARROW_DOWN_LIGHT_PATH,
    SPIN_ARROW_UP_DARK_PATH,
    SPIN_ARROW_UP_LIGHT_PATH,
    TAB_ARROW_LEFT_DARK_PATH,
    TAB_ARROW_LEFT_LIGHT_PATH,
    TAB_ARROW_RIGHT_DARK_PATH,
    TAB_ARROW_RIGHT_LIGHT_PATH,
)
from tervezo.core.app_logging import logging

STYLES_DIR = Path(__file__).parent / "styles"

NATIVE_STYLES = ("breeze", "oxygen")

_NATIVE_COLORS = {
    "light": {"BADGE_OK": "#27ae60", "BADGE_WARN": "#c0392b", "GOOD": "#2e7d32",
              "INPROGRESS_BG": "#e3f1e3", "INPROGRESS_LINE": "#b5d8b5"},
    "dark": {"BADGE_OK": "#2ecc71", "BADGE_WARN": "#e0685a", "GOOD": "#6fcf73",
             "INPROGRESS_BG": "#1c2a1c", "INPROGRESS_LINE": "#2f4a2f"},
}

_PALETTES = {
    "light": {
        "window": "#eff0f1", "base": "#fcfcfc", "alt": "#f3f4f5", "text": "#232629",
        "muted": "#8e9194", "highlight": "#3daee9", "link": "#2980b9",
        "tooltip_bg": "#232629", "tooltip_fg": "#eff0f1",
        "light": "#ffffff", "midlight": "#e1e3e5", "mid": "#bcc0c4", "dark": "#8e9194",
    },
    "dark": {
        "window": "#31363b", "base": "#232629", "alt": "#2a2e32", "text": "#eff0f1",
        "muted": "#7f8c8d", "highlight": "#3daee9", "link": "#3daee9",
        "tooltip_bg": "#31363b", "tooltip_fg": "#eff0f1",
        "light": "#4d5359", "midlight": "#40464c", "mid": "#4d5359", "dark": "#1b1e20",
    },
}


def _qss_url(path: Path) -> str:
    """Abszolút fájl-útvonalat alakít QSS url()-ben használható formára.

    A QSS mindig forward slash-t vár az útvonalban, Windows-on a Path
    backslash-eket ad vissza - erre készülünk fel, ha valaha oda is
    portolódna az app.
    """
    return str(path).replace("\\", "/")


def load_theme(name: str = "light") -> str:
    """Beolvassa a megadott nevű .qss fájlt, és visszaadja a tartalmát.

    A fájlban szereplő {{TAB_ARROW_LEFT}} / {{TAB_ARROW_RIGHT}} és
    {{SPIN_ARROW_UP}} / {{SPIN_ARROW_DOWN}} placeholdereket lecseréli a
    ténylegesen telepített/dev környezetben érvényes abszolút
    ikon-útvonalra (config.py-ból), a name paraméter (pl. "light" /
    "dark") alapján a megfelelő szín-variánsra - mert a QSS statikus
    szöveg, relatív útvonalat vagy feltételes logikát nem tudna
    megbízhatóan feloldani.

    Hiba esetén (pl. hiányzó fájl) üres stringet ad vissza, hogy az
    alkalmazás induláskor ne akadjon el egy hibás/hiányzó téma miatt.
    """
    qss_path = STYLES_DIR / f"{name}.qss"
    if name == "dark":
        arrow_left_path = TAB_ARROW_LEFT_DARK_PATH
        arrow_right_path = TAB_ARROW_RIGHT_DARK_PATH
        spin_up_path = SPIN_ARROW_UP_DARK_PATH
        spin_down_path = SPIN_ARROW_DOWN_DARK_PATH
    else:
        arrow_left_path = TAB_ARROW_LEFT_LIGHT_PATH
        arrow_right_path = TAB_ARROW_RIGHT_LIGHT_PATH
        spin_up_path = SPIN_ARROW_UP_LIGHT_PATH
        spin_down_path = SPIN_ARROW_DOWN_LIGHT_PATH

    try:
        stylesheet = qss_path.read_text(encoding="utf-8")
        stylesheet = stylesheet.replace("{{TAB_ARROW_LEFT}}", _qss_url(arrow_left_path))
        stylesheet = stylesheet.replace(
            "{{TAB_ARROW_RIGHT}}", _qss_url(arrow_right_path)
        )
        stylesheet = stylesheet.replace("{{SPIN_ARROW_UP}}", _qss_url(spin_up_path))
        stylesheet = stylesheet.replace(
            "{{SPIN_ARROW_DOWN}}", _qss_url(spin_down_path)
        )
        return stylesheet
    except OSError as e:
        logging.warning(f"Téma betöltése sikertelen ({qss_path}): {e}")
        return ""


# A Breeze a menüsor/eszköztár hátterét a KDE címsor-színéből rajzolja, nem a
# QPalette-ből, ezért sötét módban világos maradna - ezt külön felülírjuk.
_BREEZE_BARS_QSS = """
QMenuBar, QToolBar {
    background-color: palette(window);
    border: none;
}
QMenuBar {
    color: palette(window-text);
}
QMenuBar::item {
    background: transparent;
    color: palette(window-text);
    padding: 4px 8px;
}
QMenuBar::item:selected {
    background-color: palette(highlight);
    color: palette(highlighted-text);
}
"""


# Az Oxygen a menüsor szövegét sötét módban is feketén rajzolná; a hátteret
# (gradiens) meghagyjuk, csak a szöveg színét állítjuk a palette-ből.
_OXYGEN_MENUBAR_QSS = """
QMenuBar {
    color: palette(window-text);
}
QMenuBar::item {
    background: transparent;
    color: palette(window-text);
    padding: 4px 8px;
}
QMenuBar::item:selected {
    background-color: palette(highlight);
    color: palette(highlighted-text);
}
"""


def _native_stylesheet(mode: str, style: str = "") -> str:
    """A natív stílusokhoz (Breeze/Oxygen) tartozó, csak egyedi elemekre
    vonatkozó QSS (styles/native.qss), a mód szerinti jelvény-színekkel."""
    colors = _NATIVE_COLORS[mode]
    try:
        text = (STYLES_DIR / "native.qss").read_text(encoding="utf-8")
    except OSError as e:
        logging.warning(f"native.qss betöltése sikertelen: {e}")
        return ""
    for key, value in colors.items():
        text = text.replace("{{%s}}" % key, value)
    if style == "breeze":
        text += _BREEZE_BARS_QSS
    elif style == "oxygen":
        text += _OXYGEN_MENUBAR_QSS
    return text


def _native_palette(mode: str) -> QPalette:
    """Breeze-színvilágú világos/sötét QPalette a natív stílusokhoz."""
    c = _PALETTES[mode]
    pal = QPalette()
    roles = {
        QPalette.Window: c["window"],
        QPalette.WindowText: c["text"],
        QPalette.Base: c["base"],
        QPalette.AlternateBase: c["alt"],
        QPalette.Text: c["text"],
        QPalette.Button: c["window"],
        QPalette.ButtonText: c["text"],
        QPalette.ToolTipBase: c["tooltip_bg"],
        QPalette.ToolTipText: c["tooltip_fg"],
        QPalette.Highlight: c["highlight"],
        QPalette.HighlightedText: "#ffffff",
        QPalette.Link: c["link"],
        QPalette.LinkVisited: c["link"],
        QPalette.BrightText: "#ffffff",
        QPalette.PlaceholderText: c["muted"],
        QPalette.Light: c["light"],
        QPalette.Midlight: c["midlight"],
        QPalette.Mid: c["mid"],
        QPalette.Dark: c["dark"],
        QPalette.Shadow: "#000000",
    }
    for role, color in roles.items():
        # Mindhárom csoportra (Active/Inactive/Disabled) kell: a Breeze az
        # inaktív csoportból rajzolja a menüsor/eszköztár hátterét.
        for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
            pal.setColor(group, role, QColor(color))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(c["muted"]))
    return pal


def _find_style(name: str) -> str | None:
    """A QStyleFactory-ban szereplő, kis-nagybetűre érzéketlenül egyező név."""
    for key in QStyleFactory.keys():
        if key.lower() == name.lower():
            return key
    return None


def available_styles() -> list[str]:
    """Az elérhető témák: 'default' mindig, 'breeze'/'oxygen' csak ha a Qt látja."""
    return ["default"] + [n for n in NATIVE_STYLES if _find_style(n)]


_original_style: str | None = None


def _repolish_all(app) -> None:
    """Élő váltás után minden widgetet újra-polish-ol, hogy a stílus ne
    használjon a régi palette/stílus alapján gyorsítótárazott rajzolást
    (pl. Oxygen eszköztár/menüsor háttere)."""
    for widget in app.allWidgets():
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
        QWidget.update(widget)  # az item view-k update()-je másik szignatúrájú


def apply_theme(app, mode: str = "light", style: str = "default") -> str:
    """Alkalmazza a témát: mode = 'light'|'dark', style = 'default'|'breeze'|'oxygen'.

    'default': a saját QSS (light.qss / dark.qss), az eredeti Qt stílussal.
    'breeze'/'oxygen': natív Qt stílus + QPalette a módhoz + native.qss az
    egyedi elemekre. Ha a stílus nem elérhető, 'default'-ra esik vissza.
    Visszaadja a ténylegesen alkalmazott stílus nevét.
    """
    global _original_style
    if mode not in ("light", "dark"):
        mode = "light"
    if _original_style is None:
        _original_style = app.style().objectName()

    native = _find_style(style) if style in NATIVE_STYLES else None
    if style in NATIVE_STYLES and native is None:
        logging.warning(f"A(z) {style} stílus nem elérhető, alapértelmezett téma lép életbe")

    if native:
        app.setStyle(native)
        app.setPalette(_native_palette(mode))
        app.setStyleSheet(_native_stylesheet(mode, native.lower()))
        applied = native.lower()
    else:
        app.setStyle(_original_style)
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet(load_theme(mode))
        applied = "default"
    _repolish_all(app)
    logging.info(f"Téma alkalmazva: mód={mode}, stílus={applied}")
    return applied
