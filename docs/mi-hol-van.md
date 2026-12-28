# Mi hol van a projektben?

Fejlesztői térkép: „ha ezt akarom módosítani, hol keressem?" – a jövőbeli énemnek.
(Felhasználói leírás: `README.md`; a program beépített súgója: `tervezo/help/`.)

## Gyorskereső

| Mit akarok módosítani | Hol van |
|---|---|
| **A program neve / főablak címe** (csatornánként: Fejlesztői / Előzetes / –) | `settings/translations.py` → `main.window_title` |
| Bármely felirat, szöveg (HU/EN) | `settings/translations.py` (kulcs alapú szótár, `tr("kulcs")`) |
| Verzió, csatorna (`dev` / `preview` / `stable`) | `version_info.py` (`APP_VERSION`, `BUILD_CHANNEL`) |
| Útvonalak, adatmappa (dev: repó gyökere; egyébként `~/.config/szoftvertervezo/`) | `config.py` |
| Színek, téma, gombok/lista kinézete (QSS) | `tervezo/ui/styles/light.qss`, `dark.qss`; betöltés: `tervezo/ui/theme.py` |
| Nyilak ikonjai (fül, spinbox, feladat fel/le) | `assets/icons/*.svg`, bekötés a QSS-ekben |
| Alkalmazás-ikon | `assets/icons/app_icon.png` |
| Főablak: menük, eszköztár, állapotsor, tálcaikon | `tervezo/ui/main_window.py` |
| Projektkártya (főnézet) | `tervezo/ui/widgets.py` → `ProjectCard`; kirakás: `flow_layout.py` |
| Projekt részletnézet, fülek (Áttekintés/Napló/Feladatok/Dokumentumok) | `tervezo/ui/project_dialog.py` → `ProjectDetailsWidget` |
| Egy feladat-sor (nyilak, Elkezdés, cím 2 sorban, tooltip) | `tervezo/ui/widgets.py` → `TaskRowWidget`, `ElidedTitleLabel` |
| Feladat szerkesztése / részletei | `widgets.py` → `TaskEditDialog`, `TaskDetailsDialog` |
| Napló szövegformázó eszköztár | `widgets.py` → `build_richtext_toolbar` |
| Profil-váltó sáv | `widgets.py` → `ProfileSwitcherBar` |
| Új projekt varázsló | `tervezo/ui/new_project_dialog.py` |
| Sablon feladatok ablak / lista | `tervezo/ui/template_tasks_dialog.py`; kiinduló lista: `tervezo/core/sablon_feladatok.json`; éles példány: `<adatmappa>/sablon_feladatok.json` |
| Kuka | `tervezo/ui/kuka_window.py`; logika: `storage.py` (`trash_task`, `purge_*`) |
| Beállítások ablak és a beállítások olvasása/írása | `settings/settings.py` |
| Névjegy | `tervezo/ui/about_dialog.py` |
| Beépített súgó (Shift+F1) | szövegek: `tervezo/help/*.md`; megjelenítés: `tervezo/ui/help_topics.py` |
| Toast (felugró jelzés az ablak tetején) | `tervezo/ui/toast_notification.py` |
| Színmagyarázó (lebegő legend) | `tervezo/ui/status_legend_widget.py` |
| Felső sáv: „Folyamatban: …" | `tervezo/ui/in_progress_task_label.py` |
| Tálcamenü gyorsáttekintés / feladat-popup | `main_window.py` (`_rebuild_tray_menu`), `tervezo/ui/task_overview_popup.py` |
| Log-ablak | `tervezo/ui/log_dialog.py`; naplózás beállítása: `tervezo/core/app_logging.py` |

## Adat és logika (`tervezo/core/`)

| Fájl | Mi van benne |
|---|---|
| `models.py` | `Project`, `TaskItem`, `ProjectStatus`, `TaskStatus`, mérföldkő – az adatmodell |
| `storage.py` | Minden fájlolvasás/-írás: projekt, feladatok, napló, profilok, dokumentumok, kuka |
| `workspace.py` | A `Projektek/` mappa, export/import zip |
| `documents.py` | Dokumentumok kezelése |
| `migrate_covers.py` | Egyszeri eszköz: régi borítóképek áthelyezése |

Projekt-mappa felépítése: `project.json`, `naplo.html`, `feladatok.json`, `docs/`, `profiles/`, `assets/`, `.trash/`.

## Adatszinkron (két gép)

- **Logika** (git műveletek, ütközés-észlelés): `tervezo/core/data_sync.py`
- **„Mi változott" emberi nyelven**: `tervezo/core/change_summary.py`
- **Felület** (háttérszál, állapotjelző, kilépéskori feltöltés, felfüggesztés): `tervezo/ui/data_sync_ui.py`
- **Ütközés-ablak**: `tervezo/ui/conflict_dialog.py`
- **Rendszer-értesítés (KDE)**: `tervezo/ui/desktop_notify.py` (`notify-send`-et hív)
- **Napló**: `logs/sync.log`
- Súgó-szöveg: `tervezo/help/03-adatszinkron.md`

## Indítás, csomagolás, ágak

| Mit | Hol |
|---|---|
| Belépési pont (QApplication, app-id, ikon) | `main.py` |
| `.deb` építése | `packaging/deb/build_deb.sh` (+ `control.in`, `postinst.in`, `root/…`) |
| Indító szkript / `.desktop` a telepített csomagban | `packaging/deb/root/usr/bin/tervezo.in`, `…/share/applications/` |
| Fejlesztői venv | `build_venv.sh`, `build_venv.desktop` (útvonalfüggetlen, `%k`) |
| Függőségek (a .deb-ben lévő PySide6-hoz igazítva) | `requirements.txt` |
| Segédszkriptek | `dev_tools/`, `reset_done_tasks.sh` |

**Ágak:** `dev` → `preview` → `main`. Az ágak tartalma azonos; **csak két fájl tér el
szándékosan**: `version_info.py` (`BUILD_CHANNEL`) és `settings/translations.py`
(főablak címe). Merge-nél ezek ütköznek – mindig a célág saját értékét kell megtartani.
A `build_deb.sh` futtatási jogát (100755) ne veszítse el egyik ág sem.

## Régebbi tervek, történet

`szoftvertervezo.md`, `szoftvertervezo_v2.md` (specifikációk), `tervezo_teljes_tortenet.md`,
`tervezo_2026-07-26_osszefoglalo.md`, `changelog.md`, `windows_build.md` (Windows build – még nem létezik).
