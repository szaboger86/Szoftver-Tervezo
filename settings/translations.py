"""Egyszerű fordítási réteg – kulcs alapú szótár, HU/EN nyelvekkel.

Nyelvváltáskor a `language_changed` szignál jelez minden élő ablaknak,
hogy frissítse a saját szövegeit (retranslate_ui), így nem kell
újraindítani az alkalmazást ahhoz, hogy a nyelvváltás érvényre jusson.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal

# Az aktuálisan kiválasztott nyelv (alapértelmezetten magyar)
_current_language = "hu"


class _LanguageSignal(QObject):
    changed = Signal(str)


# Modulszintű, egyetlen példány – erre lehet feliratkozni bárhonnan:
#   from settings.translations import language_signal
#   language_signal.changed.connect(self.retranslate_ui)
language_signal = _LanguageSignal()


_TRANSLATIONS: dict[str, dict[str, str]] = {
    # --- Beállítások ablak ---
    "settings.title": {"hu": "Beállítások", "en": "Settings"},
    "settings.category.general": {"hu": "Általános", "en": "General"},
    "settings.category.appearance": {"hu": "Megjelenés", "en": "Appearance"},
    "settings.category.language": {"hu": "Nyelv", "en": "Language"},
    "settings.category.theme": {"hu": "Téma", "en": "Theme"},
    "settings.category.tasks": {"hu": "Feladatok", "en": "Tasks"},
    "settings.general.view_mode.label": {
        "hu": "Projekt megnyitás módja:",
        "en": "Project open mode:",
    },
    "settings.language.label": {"hu": "Nyelv:", "en": "Language:"},
    "settings.language.hungarian": {"hu": "Magyar", "en": "Hungarian"},
    "settings.language.english": {"hu": "English", "en": "English"},
    "settings.theme.label": {"hu": "Mód:", "en": "Mode:"},
    "settings.theme.style_label": {"hu": "Téma:", "en": "Theme:"},
    "settings.theme.style_default": {"hu": "Alapértelmezett", "en": "Default"},
    "settings.theme.style_breeze": {"hu": "Breeze", "en": "Breeze"},
    "settings.theme.style_oxygen": {"hu": "Oxygen", "en": "Oxygen"},
    "settings.theme.light": {"hu": "Világos", "en": "Light"},
    "settings.theme.dark": {"hu": "Sötét", "en": "Dark"},
    "settings.card_status.label_row": {
        "hu": "Státusz a kártyákon:",
        "en": "Status on cards:",
    },
    "settings.card_status.dot": {
        "hu": "Csak színes pötty (lebegő színmagyarázóval)",
        "en": "Color dot only (with floating legend)",
    },
    "settings.card_status.label": {
        "hu": "Pötty + felirat (színmagyarázó nélkül)",
        "en": "Dot + label (no legend)",
    },
    "settings.placeholder.general": {
        "hu": "Általános beállítások – hamarosan.",
        "en": "General settings – coming soon.",
    },
    "settings.placeholder.appearance": {
        "hu": "Megjelenés (téma, stb.) – hamarosan.",
        "en": "Appearance (theme, etc.) – coming soon.",
    },
    "settings.placeholder.tasks": {
        "hu": "Feladatok háttérszolgáltatás és értesítések – hamarosan.\n(pl. email értesítés :D)",
        "en": "Task background service and notifications – coming soon.\n(e.g. email notifications :D)",
    },
    "settings.tasks.template_tasks_label": {
        "hu": 'Sablon feladatok listája (a projekteknél a "Sablon feladatok" '
        "gombbal vehetők fel):",
        "en": 'Template task list (available via the "Template tasks" '
        "button on projects):",
    },
    "settings.tasks.add_btn": {"hu": "Hozzáadás", "en": "Add"},
    "settings.tasks.edit_btn": {"hu": "Szerkesztés", "en": "Edit"},
    "settings.tasks.remove_btn": {"hu": "Eltávolítás", "en": "Remove"},
    "settings.tasks.title_prompt": {
        "hu": "Feladat szövege:",
        "en": "Task text:",
    },
    "settings.tasks.remove_confirm": {
        "hu": "Biztosan eltávolítod ezt a tételt: „{title}”?",
        "en": "Remove this item: \u201c{title}\u201d?",
    },
    "settings.category.sidebar_mode": {"hu": "Oldalsáv", "en": "Sidebar"},
    "settings.general.view_mode.dialog": {"hu": "Ablak", "en": "Window"},
    "settings.general.view_mode.sidebar": {"hu": "Oldalsáv", "en": "Sidebar"},
    # --- Általános ---
    "common.ok": {"hu": "OK", "en": "OK"},
    "common.cancel": {"hu": "Mégsem", "en": "Cancel"},
    "common.add": {"hu": "Hozzáadás", "en": "Add"},
    "common.add_ellipsis": {"hu": "Hozzáadás...", "en": "Add..."},
    "common.delete": {"hu": "Törlés", "en": "Delete"},
    "common.edit": {"hu": "Szerkesztés", "en": "Edit"},
    "common.save": {"hu": "Mentés", "en": "Save"},
    "common.close": {"hu": "Bezárás", "en": "Close"},
    "common.browse_ellipsis": {"hu": "Tallózás...", "en": "Browse..."},
    "common.custom_color_ellipsis": {"hu": "Egyéni szín...", "en": "Custom color..."},
    "common.date_placeholder": {"hu": "ÉÉÉÉ.HH.NN", "en": "YYYY.MM.DD"},
    "common.exists_title": {"hu": "Létezik", "en": "Already exists"},
    "project.close_discard_button": {"hu": "Elvetés", "en": "Discard"},
    "common.details": {"hu": "Részletek", "en": "Details"},
    "widgets.task_title_label": {"hu": "Cím:", "en": "Title:"},
    # ----------- Főablak ---------------
    "main.window_title": {
        "hu": "Szoftver-Tervező -Fejlesztői",
        "en": "Software-Designer -Developer",
    },
    "main.menu.file": {"hu": "Fájl", "en": "File"},
    "main.menu.help": {"hu": "Súgó", "en": "Help"},
    "main.action.new_project": {"hu": "Új projekt", "en": "New project"},
    "main.action.add_document": {
        "hu": "Dokumentum hozzáadása...",
        "en": "Add document...",
    },
    "main.action.new_project_toolbar": {"hu": "+ Új projekt", "en": "+ New project"},
    "main.status_bar.next_task": {"hu": "Következő feladat", "en": "Next task"},
    "main.status_bar.in_progress_overview": {
        "hu": "Folyamatban lévő feladatok",
        "en": "Tasks in progress",
    },
    # --- Megnyitás / Mentés / Beállítások
    "main.action.open": {"hu": "Megnyitás", "en": "Open"},
    "main.action.save": {"hu": "Mentés", "en": "Save"},
    # ------------ Munkaterület import/export
    "main.action.import_workspace": {"hu": "Importálás...", "en": "Import..."},
    "main.action.export_workspace": {"hu": "Exportálás...", "en": "Export..."},
    "main.export_error_title": {"hu": "Exportálási hiba", "en": "Export error"},
    "main.export_done_title": {"hu": "Exportálás kész", "en": "Export complete"},
    "main.export_done_text": {
        "hu": "A munkaterület mentése elkészült:\n{path}",
        "en": "Workspace export completed:\n{path}",
    },
    # ------------ Adatok szinkronizálása (privát adat-repó, két gép között)
    "main.action.upload_data": {
        "hu": "Adatok szinkronizálása (GitHub)",
        "en": "Sync data (GitHub)",
    },
    "main.sync.title": {"hu": "Adatok szinkronizálása", "en": "Sync data"},
    "main.sync.ask_url": {
        "hu": "A privát adat-repó címe – előbb hozd létre PRIVÁT tárolóként a github.com/new "
        "oldalon, README nélkül\n(pl. git@github.com:felhasznalo/szoftvertervezo-adat.git):",
        "en": "Address of the private data repository – create it first as a PRIVATE repository "
        "on github.com/new, without README\n(e.g. git@github.com:user/planner-data.git):",
    },
    "main.sync.done": {"hu": "Adatok feltöltve.", "en": "Data uploaded."},
    "main.sync.done_down": {
        "hu": "A másik gép adatai letöltve.",
        "en": "Data from the other computer downloaded.",
    },
    "main.sync.done_both": {
        "hu": "Szinkronizálva: letöltve és feltöltve.",
        "en": "Synced: downloaded and uploaded.",
    },
    "main.sync.no_changes": {
        "hu": "Nincs új változás, minden naprakész.",
        "en": "No new changes, everything is up to date.",
    },
    "main.sync.failed": {
        "hu": "A szinkronizálás nem sikerült:\n{error}",
        "en": "Sync failed:\n{error}",
    },
    "main.sync.conflict_title": {"hu": "Ütközés", "en": "Conflict"},
    "main.sync.conflict_text": {
        "hu": "Ezeket a fájlokat mindkét gépen másképp módosítottad:\n\n{names}\n\n"
        "Melyik változat maradjon? (A másik sem vész el: a git-történetben megmarad.)",
        "en": "These files were changed differently on both computers:\n\n{names}\n\n"
        "Which version should be kept? (The other one stays in the git history.)",
    },
    "conflict.title": {"hu": "Ütközés – ugyanazt mindkét gépen módosítottad",
                       "en": "Conflict – the same thing was changed on both computers"},
    "conflict.intro": {
        "hu": "Ami nem ütközik, azt a program magától összefésüli. A választás csak az alábbi "
        "⚠ tételekre vonatkozik: azoknál vagy az itteni, vagy a másik gép változata marad meg.",
        "en": "Everything that does not conflict is merged automatically. The choice only applies "
        "to the ⚠ items below: for those, either this computer's or the other computer's version is kept.",
    },
    "conflict.items": {"hu": "Ütköző tételek:", "en": "Conflicting items:"},
    "conflict.local_title": {"hu": "Ezen a gépen ({host})", "en": "On this computer ({host})"},
    "conflict.remote_title": {"hu": "A másik gépen ({host})", "en": "On the other computer ({host})"},
    "conflict.other_machine": {"hu": "ismeretlen gép", "en": "unknown computer"},
    "conflict.last_change": {"hu": "Utoljára módosítva: {time}", "en": "Last changed: {time}"},
    "conflict.today": {"hu": "ma {time}", "en": "today {time}"},
    "conflict.yesterday": {"hu": "tegnap {time}", "en": "yesterday {time}"},
    "conflict.section_conflict": {"hu": "Ütköző változások – a választás ezekre vonatkozik",
                                  "en": "Conflicting changes – the choice applies to these"},
    "conflict.section_other": {"hu": "Magától összefésülődik (mindenképp megmarad)",
                               "en": "Merged automatically (kept either way)"},
    "conflict.no_readable": {"hu": "(a fájl tartalma itt nem olvasható ki – l. Részletek)",
                             "en": "(the file contents cannot be summarised here – see Details)"},
    "conflict.details": {"hu": "Részletek (fájlok)", "en": "Details (files)"},
    "conflict.note": {
        "hu": "A nem választott változat sem vész el: a privát adat-tároló történetében megmarad.",
        "en": "The version not chosen is not lost: it stays in the private data repository's history.",
    },
    "conflict.keep_local": {"hu": "Az itteni marad", "en": "Keep this computer's"},
    "conflict.keep_remote": {"hu": "A másik gépé marad", "en": "Keep the other computer's"},
    "conflict.later": {"hu": "Később döntök", "en": "Decide later"},
    "conflict.keep_local_tip": {"hu": "Az ütköző tételeknél a(z) {host} változata marad",
                                "en": "For the conflicting items, {host}'s version is kept"},
    "conflict.keep_remote_tip": {"hu": "Az ütköző tételeknél a(z) {host} változata marad",
                                 "en": "For the conflicting items, {host}'s version is kept"},
    "conflict.later_tip": {"hu": "Most nem dönt – a helyi adatok változatlanok, a következő "
                           "szinkronnál újra megkérdezi",
                           "en": "No decision now – local data stays unchanged, you will be asked "
                           "again at the next sync"},
    "sync.log.conflict": {"hu": "Ütközés: {items}", "en": "Conflict: {items}"},
    "main.sync.keep_local": {"hu": "Az itteni", "en": "This computer's"},
    "main.sync.keep_remote": {"hu": "A másik gépé", "en": "The other computer's"},
    "main.sync.later": {"hu": "Később", "en": "Later"},
    "main.sync.postponed": {
        "hu": "Szinkronizálás elhalasztva – a helyi adatok változatlanok.",
        "en": "Sync postponed – local data unchanged.",
    },
    # ------------ Adatszinkron: állapotjelző (állapotsor bal oldala) és részletek ablak
    "sync.state.online": {"hu": "Online", "en": "Online"},
    "sync.state.pending": {"hu": "{n} nincs fent", "en": "{n} not uploaded"},
    "sync.state.offline": {"hu": "Offline", "en": "Offline"},
    "sync.state.paused": {"hu": "Szünetel", "en": "Paused"},
    "sync.pause.pause": {"hu": "Szinkron felfüggesztése", "en": "Pause sync"},
    "sync.pause.resume": {"hu": "Szinkron folytatása", "en": "Resume sync"},
    "sync.pause.pause_tip": {
        "hu": "Erre a munkamenetre leállítja a háttérszinkront és az értesítéseket "
        "(a Beállítások nem változnak; a következő indításkor újra megy)",
        "en": "Stops background sync and notifications for this session "
        "(settings are unchanged; it runs again at the next start)",
    },
    "sync.pause.resume_tip": {
        "hu": "A háttérszinkron folytatása – a közben kimaradtat rögtön pótolja",
        "en": "Resume background sync – catches up right away",
    },
    "sync.pause.unavailable_tip": {
        "hu": "Csak bekapcsolt automatikus szinkronnál (Beállítások → Szinkronizálás)",
        "en": "Only with automatic sync turned on (Settings → Sync)",
    },
    "sync.tip.paused": {
        "hu": "⏸ Felfüggesztve erre a munkamenetre – folytatás: eszköztár → Szinkron folytatása",
        "en": "⏸ Paused for this session – resume: toolbar → Resume sync",
    },
    "sync.pause.quit_title": {"hu": "Szinkron felfüggesztve", "en": "Sync paused"},
    "sync.pause.quit_text": {
        "hu": "A szinkron fel van függesztve, és {n} fel nem töltött változás van.\n"
        "Feltöltsem kilépés előtt?",
        "en": "Sync is paused and there are {n} changes not uploaded.\nUpload them before quitting?",
    },
    "sync.pause.quit_info": {
        "hu": "Ha nem, a változások ezen a gépen maradnak, és a következő indításkor mennek fel – "
        "addig a másik gép nem látja őket.",
        "en": "If not, the changes stay on this computer and are uploaded at the next start – "
        "until then the other computer won't see them.",
    },
    "sync.pause.quit_upload": {"hu": "Feltöltés", "en": "Upload"},
    "sync.pause.quit_keep": {"hu": "Nem, maradjon itt", "en": "No, keep them here"},
    "sync.log.paused": {"hu": "Szinkron felfüggesztve (erre a munkamenetre)",
                        "en": "Sync paused (for this session)"},
    "sync.log.resumed": {"hu": "Szinkron folytatva", "en": "Sync resumed"},
    "sync.log.quit_skipped": {
        "hu": "Kilépéskor nem töltöttem fel (felfüggesztve) – a következő indításkor felmegy",
        "en": "Not uploaded on quit (paused) – it will be uploaded at the next start",
    },
    "sync.state.error": {"hu": "Szinkron-hiba", "en": "Sync error"},
    "sync.state.busy": {"hu": "Szinkronizálás…", "en": "Syncing…"},
    "sync.state.unset": {"hu": "Adatszinkron nincs beállítva", "en": "Data sync not set up"},
    "sync.notify.title": {"hu": "Szinkronizálás", "en": "Synchronization"},
    "sync.notify.nothing": {
        "hu": "Nincs feltöltendő változás.",
        "en": "Nothing to upload.",
    },
    "sync.state.uploading_quit": {
        "hu": "Adatok feltöltése kilépés előtt…",
        "en": "Uploading data before quitting…",
    },
    "sync.tip.click": {
        "hu": "Kattints a részletekért (állapot, hibák, automatikus szinkron)",
        "en": "Click for details (status, errors, automatic sync)",
    },
    "sync.tip.last": {"hu": "Utolsó sikeres szinkron: {time}", "en": "Last successful sync: {time}"},
    "sync.conflict_pending": {
        "hu": "Ütközés – döntés szükséges.",
        "en": "Conflict – a decision is needed.",
    },
    "sync.log.resolved": {"hu": "Ütközés feloldva: {side} változat maradt.", "en": "Conflict resolved: kept {side}."},
    "sync.log.back_online": {"hu": "A GitHub újra elérhető.", "en": "GitHub is reachable again."},
    "sync.log.url": {"hu": "Adat-repó beállítva: {url}", "en": "Data repository set: {url}"},
    "sync.log.quit_upload": {"hu": "Kilépéskor feltöltve.", "en": "Uploaded on quit."},
    "sync.log.quit_failed": {
        "hu": "Kilépéskor nem sikerült feltölteni (a következő indításkor felmegy): {error}",
        "en": "Upload on quit failed (will be uploaded on next start): {error}",
    },
    "sync.dialog.title": {"hu": "Adatszinkron", "en": "Data sync"},
    "sync.dialog.state": {"hu": "Állapot:", "en": "Status:"},
    "sync.dialog.url": {"hu": "Adat-repó:", "en": "Data repository:"},
    "sync.dialog.last": {"hu": "Utolsó sikeres szinkron:", "en": "Last successful sync:"},
    "sync.dialog.pending": {"hu": "Fel nem töltött:", "en": "Not uploaded:"},
    "sync.dialog.pending_value": {
        "hu": "{dirty} nem mentett fájl, {ahead} mentett, de fel nem töltött változás",
        "en": "{dirty} unsaved file(s), {ahead} saved but not uploaded change(s)",
    },
    "sync.dialog.auto": {
        "hu": "Automatikus szinkron (induláskor, futás közben és kilépéskor)",
        "en": "Automatic sync (on start, while running and on quit)",
    },
    "sync.dialog.auto_tip": {
        "hu": "Induláskor le- és feltölt; futás közben módosítás után (a lenti idő elteltével) feltölt,\n"
        "és 5 percenként a másik gép változásait is lehozza; kilépéskor feltölt.",
        "en": "On start: download and upload; while running: uploads after a change (after the delay "
        "below)\nand fetches the other computer's changes every 5 minutes; on quit: uploads.",
    },
    "sync.dialog.events": {"hu": "Események és hibák", "en": "Events and errors"},
    "sync.dialog.sync_now": {"hu": "⇅ Szinkronizálás most", "en": "⇅ Sync now"},
    "sync.dialog.change_url": {"hu": "Cím módosítása…", "en": "Change address…"},
    "sync.dialog.close": {"hu": "Bezárás", "en": "Close"},
    "sync.dialog.no_url": {"hu": "(még nincs beállítva)", "en": "(not set up yet)"},
    "sync.dialog.no_events": {"hu": "Még nincs esemény.", "en": "No events yet."},
    # ------------ Beállítások → Szinkronizálás
    "settings.category.sync": {"hu": "Szinkronizálás", "en": "Sync"},
    "settings.sync.intro": {
        "hu": "<b>Adatok szinkronizálása a GitHubbal</b> – a projektjeid (Projektek mappa) két "
        "gép között, egy <b>privát</b> GitHub-tárolón keresztül. Ami az egyik gépen változott, a "
        "másikon megjelenik; ha ugyanazt mindkét gépen másképp módosítottad, a program megkérdezi, "
        "melyik maradjon.<br><br><b>Beállítás (gépenként egyszer):</b><ol>"
        "<li><b>Tároló létrehozása a GitHubon ↗</b> – a név már kitöltve; <i>Private</i>, README "
        "nélkül → <i>Create repository</i>. (Ha már megvan, ezt hagyd ki.)</li>"
        "<li>A gépnek legyen <b>SSH-kulcsa</b> a GitHubon (<i>SSH-kulcsok ↗</i>) – ugyanaz, amivel "
        "a többi projekted is szinkronizál.</li>"
        "<li>Lent a <b>cím</b>: git@github.com:… formában (a GitHubon: <i>Code</i> → <i>SSH</i>). "
        "<b>Kapcsolat ellenőrzése</b>, majd <b>OK</b> – ezzel bekötöd, és rögtön szinkronizál."
        "</li></ol>Utána: <b>Fájl → Adatok szinkronizálása (GitHub)</b>, vagy bal alul az "
        "állapotjelző (Online / Offline – kattintásra részletek és hibák).",
        "en": "<b>Sync data with GitHub</b> – your projects (Projects folder) between two computers "
        "through a <b>private</b> GitHub repository. Changes made on one computer appear on the other; "
        "if the same thing was changed differently on both, the program asks which to keep.<br><br>"
        "<b>Setup (once per computer):</b><ol><li><b>Create repository on GitHub ↗</b> – name "
        "pre-filled; <i>Private</i>, no README → <i>Create repository</i>. (Skip if it exists.)</li>"
        "<li>The computer needs an <b>SSH key</b> on GitHub (<i>SSH keys ↗</i>).</li>"
        "<li>Below, the <b>address</b> in git@github.com:… form (on GitHub: <i>Code</i> → <i>SSH</i>). "
        "<b>Check connection</b>, then <b>OK</b> – this connects and syncs right away.</li></ol>"
        "Then: <b>File → Sync data (GitHub)</b>, or the status indicator at the bottom left.",
    },
    "settings.sync.create_repo": {"hu": "Tároló létrehozása a GitHubon ↗", "en": "Create repository on GitHub ↗"},
    "settings.sync.ssh_keys": {"hu": "SSH-kulcsok ↗", "en": "SSH keys ↗"},
    "settings.sync.url": {"hu": "A privát adat-tároló címe:", "en": "Private data repository address:"},
    "settings.sync.idle": {"hu": "Feltöltés módosítás után:", "en": "Upload after a change:"},
    "settings.sync.idle_seconds": {"hu": "{n} mp nyugalom után", "en": "after {n} s idle"},
    "settings.sync.idle_minute": {"hu": "1 perc nyugalom után", "en": "after 1 minute idle"},
    "settings.sync.idle_tip": {
        "hu": "Ha a módosítás óta ennyi ideig nem változtatsz tovább, a program magától feltölti.\n"
        "Rövidebb: hamarabb látszik a másik gépen; hosszabb: gépelés közben ritkábban tölt fel.",
        "en": "If nothing else changes for this long after an edit, the program uploads automatically.\n"
        "Shorter: appears sooner on the other computer; longer: uploads less often while typing.",
    },
    "settings.sync.download": {"hu": "A másik gép változásai:", "en": "Other computer's changes:"},
    "settings.sync.every_seconds": {"hu": "{n} mp-enként", "en": "every {n} s"},
    "settings.sync.every_minutes": {"hu": "{n} percenként", "en": "every {n} min"},
    "settings.sync.download_tip": {
        "hu": "Ilyen gyakran néz rá a GitHubra, hogy a másik gép feltöltött-e valamit (könnyű\n"
        "lekérdezés; ha nincs új, nem tölt le). Ennyi idő alatt jelenik meg itt a másik gép módosítása.",
        "en": "How often to check GitHub for the other computer's uploads (light request;\n"
        "nothing is downloaded if there is nothing new).",
    },
    "settings.sync.dev_title": {
        "hu": "Hibakereséshez és a szinkron méréséhez – napi használathoz nem kellenek.",
        "en": "For debugging and measuring sync – not needed for everyday use.",
    },
    "settings.sync.verbose": {
        "hu": "Részletes napló: minden szinkron (az automatikus is) másodpercre pontosan",
        "en": "Detailed log: every sync (automatic too), to the second",
    },
    "settings.sync.verbose_tip": {
        "hu": "Az Adatszinkron ablak eseménylistájában: mikor (mp-re), milyen fajta (kézi / módosítás\n"
        "utáni / időzített / induláskor), mi történt, és mennyi ideig tartott. A mentetlen\n"
        "szerkesztés miatt kihagyott köröket is jelzi.",
        "en": "In the Data sync window's event list: when (to the second), which kind, what happened\n"
        "and how long it took. Runs skipped because of unsaved edits are listed too.",
    },
    "settings.sync.toast_all": {
        "hu": "Felugró értesítés minden szinkronnál (az automatikusnál is)",
        "en": "Pop-up notification on every sync (automatic too)",
    },
    "settings.sync.toast_tip": {
        "hu": "Alapból csak kézi szinkronnál és letöltésnél jelenik meg.",
        "en": "By default only for manual sync and downloads.",
    },
    "sync.kind.manual": {"hu": "kézi", "en": "manual"},
    "sync.kind.idle": {"hu": "módosítás után", "en": "after a change"},
    "sync.kind.timer": {"hu": "időzített", "en": "scheduled"},
    "sync.kind.start": {"hu": "induláskor", "en": "on start"},
    "sync.kind.connect": {"hu": "bekötés után", "en": "after connecting"},
    "sync.kind.resume": {"hu": "folytatáskor", "en": "on resume"},
    "sync.kind.auto": {"hu": "automatikus", "en": "automatic"},
    "sync.log.start": {"hu": "{kind}: indul", "en": "{kind}: starting"},
    "sync.other_machine": {"hu": "a másik gép", "en": "the other computer"},
    "sync.log.sent": {"hu": "Feltöltve innen ({host}): {title}", "en": "Uploaded from {host}: {title}"},
    "sync.branch.main": {"hu": "{branch} (valódi adatok)", "en": "{branch} (real data)"},
    "sync.branch.dev": {"hu": "{branch} (fejlesztői próbaadatok)", "en": "{branch} (development test data)"},
    "sync.tip.where": {"hu": "Ág: {branch} · ez a gép: {host}", "en": "Branch: {branch} · this computer: {host}"},
    "sync.tip.last_upload": {"hu": "utoljára feltöltött: {host}, {time}", "en": "last upload: {host}, {time}"},
    "sync.dialog.this_host": {"hu": "Ez a gép:", "en": "This computer:"},
    "sync.dialog.branch": {"hu": "Ág:", "en": "Branch:"},
    "sync.dialog.last_upload": {"hu": "Legutóbb feltöltött a GitHubra:", "en": "Last uploaded to GitHub by:"},
    "sync.log.received": {"hu": "Letöltve ({source}): {title}", "en": "Downloaded ({source}): {title}"},
    "sync.dialog.last_download": {"hu": "Legutóbb letöltve", "en": "Last downloaded"},
    "sync.dialog.nothing_yet": {"hu": "még semmi", "en": "nothing yet"},
    "sync.log.run": {"hu": "{kind}: {text} ({s} mp)", "en": "{kind}: {text} ({s} s)"},
    "sync.log.skipped_unsaved": {
        "hu": "{kind}: kihagyva – mentetlen szerkesztés a nyitott projektben",
        "en": "{kind}: skipped – unsaved edits in the open project",
    },
    "sync.toast.run": {"hu": "{text} ({kind})", "en": "{text} ({kind})"},
    "settings.sync.tab.account": {"hu": "Fiók", "en": "Account"},
    "settings.sync.tab.general": {"hu": "Általános", "en": "General"},
    "settings.sync.tab.dev": {"hu": "Fejlesztői", "en": "Developer"},
    "settings.sync.repos_note": {
        "hu": "<b>Két külön tároló van a GitHubon:</b> a <i>Szoftver-Tervezo</i> a program "
        "<b>kódja</b> (nyilvános), a <i>szoftvertervezo-adat</i> a <b>te adataid</b> (privát – csak "
        "te látod: github.com/&lt;felhasználó&gt;/szoftvertervezo-adat, bejelentkezve). Ide az "
        "adat-tároló címe kell.",
        "en": "<b>There are two separate repositories on GitHub:</b> <i>Szoftver-Tervezo</i> is the "
        "program's <b>code</b> (public), <i>szoftvertervezo-adat</i> holds <b>your data</b> (private – "
        "only you can see it). The data repository's address goes here.",
    },
    "settings.sync.log_hint": {
        "hu": "Minden szinkronkör a naplófájlba is bekerül: Eszközök → Napló → Szinkron napló "
        "(logs/sync.log).",
        "en": "Every sync run is also written to the log file: Tools → Log → Sync log (logs/sync.log).",
    },
    "settings.sync.check": {"hu": "Kapcsolat ellenőrzése", "en": "Check connection"},
    "settings.sync.why_prefilled": {
        "hu": "Honnan jön a javasolt cím? (Súgó)",
        "en": "Where does the suggested address come from? (Help)",
    },
    "settings.sync.why_prefilled_tip": {
        "hu": "A gépen lévő SSH-kulcs alapján – másik gépen más vagy üres",
        "en": "From this machine's SSH key – different or empty on another machine",
    },
    "settings.sync.checking": {"hu": "Ellenőrzés…", "en": "Checking…"},
    "settings.sync.ok": {
        "hu": "Elérhető – az OK gombbal bekötöd.",
        "en": "Reachable – press OK to connect.",
    },
    "settings.sync.empty": {"hu": "Add meg a címet.", "en": "Enter the address."},
    "settings.sync.is_code": {
        "hu": "Ez a Szoftver-Tervező KÓDJÁNAK a tárolója – a külön, privát adat-tároló címe kell.",
        "en": "This is the program's CODE repository – the separate private data repository is needed.",
    },
    "settings.sync.where": {
        "hu": "Adatmappa: {folder} · ág a tárolóban: {branch} (a fejlesztői és a stabil változat "
        "külön ágra dolgozik)",
        "en": "Data folder: {folder} · branch in the repository: {branch} (development and stable "
        "versions use separate branches)",
    },
    "settings.sync.state": {"hu": "Jelenlegi állapot: {state}", "en": "Current status: {state}"},
    "settings.sync.not_set": {
        "hu": "Még nincs beállítva – a cím megadása után az OK gomb köti be.",
        "en": "Not set up yet – enter the address and press OK to connect.",
    },
    "main.import_error_title": {"hu": "Importálási hiba", "en": "Import error"},
    "main.import_conflict_title": {
        "hu": "Ütköző projektek",
        "en": "Conflicting projects",
    },
    "main.import_conflict_text": {
        "hu": "A következő projektek már léteznek, és felülíródnak:\n\n{names}\n\nFolytatod?",
        "en": "The following projects already exist and will be overwritten:\n\n{names}\n\nContinue?",
    },
    "main.import_done_title": {"hu": "Importálás kész", "en": "Import complete"},
    "main.import_done_text": {
        "hu": "A munkaterület visszaállítása megtörtént.",
        "en": "Workspace import completed.",
    },
    # Ütköző nevek:
    "main.import_extra_title": {
        "hu": "Nem importált, meglévő projektek",
        "en": "Existing projects not in the import",
    },
    "main.import_extra_text": {
        "hu": "A következő projektek megvannak nálad, de nem szerepelnek a most importált mentésben:\n\n{names}\n\nMegtartsuk őket (Igen), vagy töröljük (Nem)?",
        "en": "The following projects exist locally but are not part of this import:\n\n{names}\n\nKeep them (Yes) or delete them (No)?",
    },
    "project.changes_saved": {
        "hu": "Változtatások mentve",
        "en": "Changes saved",
    },
    # --- Beállítások
    "main.action.settings": {"hu": "Beállítások", "en": "Settings"},
    # --- Kilépés
    "main.action.quit": {"hu": "Kilépés", "en": "Quit"},
    "main.toolbar.name": {"hu": "Eszköztár", "en": "Toolbar"},
    "main.project_exists": {
        "hu": "Már van ilyen nevű projekt.",
        "en": "A project with this name already exists.",
    },
    "settings.category.projects": {"hu": "Projektek", "en": "Projects"},
    "settings.projects.overview_label": {
        "hu": "Válassz egy projektet a bal oldali listából a beállításaihoz.",
        "en": "Select a project from the list on the left to see its settings.",
    },
    "settings.projects.multi_profile_label": {
        "hu": "Több profil",
        "en": "Multiple profiles",
    },
    "settings.projects.disable_multi_warning_title": {
        "hu": "Több profil kikapcsolása",
        "en": "Disable multiple profiles",
    },
    "settings.projects.disable_multi_warning_text": {
        "hu": "A(z) „{name}” projektnek jelenleg több aktív profilja van. A több profil kikapcsolásakor csak az általad kiválasztott profil marad meg a projekt gyökerében, a többi inaktívvá válik (később visszaállítható). Folytatod?",
        "en": "The project “{name}” currently has multiple active profiles. Disabling multiple profiles will keep only the profile you choose at the project root; the rest will become inactive (they can be restored later). Continue?",
    },
    "settings.projects.disable_pick_title": {
        "hu": "Melyik profilt tartsuk meg?",
        "en": "Which profile should be kept?",
    },
    "settings.projects.disable_pick_label": {
        "hu": "A(z) „{name}” projektnek több aktív profilja van. Melyiket tartsuk meg profil nélküli módban?",
        "en": "The project “{name}” has multiple active profiles. Which one should remain after disabling profiles?",
    },
    # -- Névjegy / About
    "main.action.about": {"hu": "Névjegy", "en": "About"},
    "main.action.help_topics": {"hu": "Témakörök…", "en": "Help topics…"},
    "help.window_title": {"hu": "Szoftver-Tervező – Súgó", "en": "Software-Designer – Help"},
    "help.back": {"hu": "Vissza", "en": "Back"},
    "help.forward": {"hu": "Előre", "en": "Forward"},
    "help.home": {"hu": "⌂ Főoldal", "en": "⌂ Home"},
    "help.home_tip": {"hu": "Az első témakör", "en": "The first topic"},
    "help.search_placeholder": {
        "hu": "Keresés a súgóban… (pl. kuka, szinkron, SSH)",
        "en": "Search help… (e.g. trash, sync, SSH)",
    },
    "help.found": {"hu": "{n} témakörben szerepel", "en": "Found in {n} topics"},
    "help.close": {"hu": "Bezárás", "en": "Close"},
    "main.sidebar.placeholder": {
        "hu": "Válassz egy projektet a bal oldali listából.",
        "en": "Select a project from the list on the left.",
    },
    # --- Eszközök , Napló ---
    "main.menu.tools": {"hu": "Eszközök", "en": "Tools"},
    "main.action.open_log": {"hu": "Napló megnyitása…", "en": "Open log…"},
    # --- Fedőkép migráció
    "main.action.migrate_covers": {
        "hu": "Fedőképek migrálása...",
        "en": "Migrate cover images...",
    },
    "main.migrate_covers.title": {
        "hu": "Fedőkép migráció",
        "en": "Cover image migration",
    },
    "main.migrate_covers.none_found_text": {
        "hu": "Nem található abszolút útvonalú borítókép — minden projekt rendben van.",
        "en": "No cover image with an absolute path was found — all projects are fine.",
    },
    "main.migrate_covers.done_text": {
        "hu": "Migráció kész.\n\nÉrintett projektek:\n{names}",
        "en": "Migration complete.\n\nAffected projects:\n{names}",
    },
    # --- Névjegy ---
    "about.title": {"hu": "Névjegy", "en": "About"},
    "about.version": {"hu": "Verzió: {version}", "en": "Version: {version}"},
    "about.channel_dev": {
        "hu": "Fejlesztői build (DEV)",
        "en": "Development build (DEV)",
    },
    "about.channel_preview": {"hu": "Előzetes build (Preview)", "en": "Preview build"},
    "about.channel_stable": {"hu": "Stabil kiadás", "en": "Stable release"},
    "about.developer": {"hu": "Fejlesztő: {name}", "en": "Developer: {name}"},
    "about.build_info": {
        "hu": "Build: {commit} ({date})",
        "en": "Build: {commit} ({date})",
    },
    "about.tech_info": {
        "hu": "Python {python_version} · PySide6 {pyside_version}",
        "en": "Python {python_version} · PySide6 {pyside_version}",
    },
    # --- Új projekt dialógus ---
    "new_project.title": {"hu": "Új projekt", "en": "New project"},
    "new_project.no_photo": {"hu": "Nincs kiválasztva", "en": "None selected"},
    "new_project.photo_label": {"hu": "Fotó (opcionális):", "en": "Photo (optional):"},
    "new_project.name_label": {"hu": "Név *:", "en": "Name *:"},
    "new_project.description_label": {
        "hu": "Rövid leírás (ajánlott):",
        "en": "Short description (recommended):",
    },
    "new_project.purpose_label": {
        "hu": "Mire jó a program *:",
        "en": "What is the program for *:",
    },
    "new_project.tasks_label": {"hu": "Kezdeti feladatok:", "en": "Initial tasks:"},
    "new_project.tasks_placeholder": {
        "hu": "Egy sor = egy feladat",
        "en": "One line = one task",
    },
    "new_project.error_required": {
        "hu": "A Név és a 'Mire jó a program' mező kitöltése kötelező.",
        "en": "The Name and 'What is the program for' fields are required.",
    },
    "new_project.choose_photo_title": {
        "hu": "Fotó kiválasztása",
        "en": "Choose photo",
    },
    "new_project.choose_photo_filter": {
        "hu": "Képek (*.png *.jpg *.jpeg *.webp)",
        "en": "Images (*.png *.jpg *.jpeg *.webp)",
    },
    # --- Projekt-részletek dialógus ---
    "project.tab.overview": {"hu": "Áttekintés", "en": "Overview"},
    "project.tab.journal": {"hu": "Napló", "en": "Journal"},
    "project.tab.next_tasks": {"hu": "Következő feladatok", "en": "Upcoming tasks"},
    "project.tab.in_progress_tasks": {
        "hu": "Folyamatban lévő feladatok",
        "en": "In-progress tasks",
    },
    "project.tab.done_tasks": {"hu": "Elkészült feladatok", "en": "Completed tasks"},
    "project.tab.documents": {"hu": "Dokumentumok", "en": "Documents"},
    "project.purpose_label": {
        "hu": "Mire jó a program:",
        "en": "What is the program for:",
    },
    "project.description_label": {
        "hu": "Rövid leírás (kártyán):",
        "en": "Short description (on card):",
    },
    "project.status_label": {"hu": "Státusz:", "en": "Status:"},
    "project.start_date_label": {"hu": "Kezdés dátuma:", "en": "Start date:"},
    "project.end_date_label": {"hu": "Befejezés dátuma:", "en": "End date:"},
    "project.milestones_label": {"hu": "Mérföldkövek:", "en": "Milestones:"},
    "project.new_journal_entry": {
        "hu": "Új bejegyzés (mai dátum)",
        "en": "New entry (today's date)",
    },
    "project.new_task_placeholder": {
        "hu": "Új feladat szövege...",
        "en": "New task text...",
    },
    "project.template_tasks_btn": {
        "hu": "Sablon feladatok...",
        "en": "Template tasks...",
    },
    # --- Sablon feladatok dialógus ---
    "template_tasks.title": {"hu": "Sablon feladatok", "en": "Template tasks"},
    "template_tasks.description": {
        "hu": "Válaszd ki, mely feladatokat szeretnéd felvenni a "
        "Következő feladatok közé.",
        "en": "Choose which tasks you'd like to add to the upcoming tasks list.",
    },
    "template_tasks.status_pending": {"hu": "már felvéve", "en": "already added"},
    "template_tasks.status_in_progress": {"hu": "folyamatban", "en": "in progress"},
    "template_tasks.status_done": {"hu": "kész", "en": "done"},
    # --- Dokumentumok tab ---
    "project.document.upload_first": {
        "hu": "Új dokumentum feltöltése...",
        "en": "Upload first document...",
    },
    "project.document.add": {"hu": "Dokumentum hozzáadása...", "en": "Add document..."},
    "project.document.choose_file_title": {
        "hu": "Dokumentum kiválasztása",
        "en": "Choose document",
    },
    "project.document.open_error_title": {
        "hu": "Megnyitási hiba",
        "en": "Open error",
    },
    "project.document.open_error_text": {
        "hu": "A(z) „{name}” fájl nem található.",
        "en": "The file “{name}” could not be found.",
    },
    "project.document.rename_title": {
        "hu": "Dokumentum átnevezése",
        "en": "Rename document",
    },
    "project.document.rename_name_label": {"hu": "Fájlnév:", "en": "File name:"},
    "project.document.rename_extension_label": {
        "hu": "Kiterjesztés:",
        "en": "Extension:",
    },
    "project.document.rename_no_extension": {
        "hu": "(nincs)",
        "en": "(none)",
    },
    "project.document.rename_show_extension": {
        "hu": "Kiterjesztés megjelenítése",
        "en": "Show extension",
    },
    "project.document.delete_confirm_title": {
        "hu": "Törlés megerősítése",
        "en": "Confirm deletion",
    },
    "project.document.delete_confirm_text": {
        "hu": "Biztosan törlöd a(z) „{name}” dokumentumot?",
        "en": "Are you sure you want to delete the document “{name}”?",
    },
    "project.delete_confirm_title": {
        "hu": "Törlés megerősítése",
        "en": "Confirm deletion",
    },
    "project.delete_confirm_text": {
        "hu": "Biztosan törlöd a(z) „{name}” projektet és minden tartalmát?\n\nEz nem vonható vissza.",
        "en": "Are you sure you want to delete the project “{name}” and all its contents?\n\nThis cannot be undone.",
    },
    "project.close_confirm_title": {
        "hu": "Mentetlen módosítások",
        "en": "Unsaved changes",
    },
    "project.close_confirm_text": {
        "hu": "El szeretnéd menteni a módosításokat, mielőtt bezárod?",
        "en": "Do you want to save your changes before closing?",
    },
    # --- Lebegő szín-magyarázó eszköztár -----
    "status_legend.collapse": {"hu": "Összecsukás", "en": "Collapse"},
    "status_legend.expand": {"hu": "Kibontás", "en": "Expand"},
    "status_legend.close": {"hu": "Elrejtés", "en": "Hide"},
    "main.action.show_status_legend": {
        "hu": "Színmagyarázat mutatása",
        "en": "Show color legend",
    },
    "project.details_title": {"hu": "Részletek – {name}", "en": "Details – {name}"},
    # --- Projekt-státusz ---
    "status.not_started": {"hu": "El sincs kezdve", "en": "Not started"},
    "status.in_progress": {"hu": "Folyamatban", "en": "In progress"},
    "status.done": {"hu": "Kész", "en": "Done"},
    # --- Feladat-sor / mérföldkő / szerkesztés widgetek ---
    "widgets.milestone_title": {"hu": "Mérföldkő", "en": "Milestone"},
    "widgets.milestone_date_label": {"hu": "Dátum:", "en": "Date:"},
    "widgets.milestone_name_label": {"hu": "Cím:", "en": "Title:"},
    "widgets.milestone_description_label": {"hu": "Leírás:", "en": "Description:"},
    "widgets.task_edit_title": {"hu": "Feladat szerkesztése", "en": "Edit task"},
    "widgets.task_details_title": {"hu": "Feladat részletei", "en": "Task details"},
    "widgets.document_open": {"hu": "Megnyitás", "en": "Open"},
    "widgets.document_rename": {"hu": "Átnevezés", "en": "Rename"},
    "widgets.document_conflict_title": {
        "hu": "Fájlnév ütközés",
        "en": "Filename conflict",
    },
    "widgets.document_conflict_text": {
        "hu": "A(z) „{name}” fájl már létezik. Felülírjam, vagy adj meg új nevet?",
        "en": "The file “{name}” already exists. Overwrite it, or choose a new name?",
    },
    "widgets.document_overwrite": {"hu": "Felülírás", "en": "Overwrite"},
    "widgets.document_new_name": {"hu": "Új név", "en": "New name"},
    "widgets.project_picker_title": {
        "hu": "Válassz projektet",
        "en": "Choose project",
    },
    "widgets.project_picker_empty": {
        "hu": "Még nincs egyetlen projekt sem.",
        "en": "There are no projects yet.",
    },
    "project.task.start": {"hu": "Elkezdés", "en": "Start"},
    "project.task.created_at": {
        "hu": "Bekerült: {date}",
        "en": "Added: {date}",
    },
    # --- Formázó eszköztár ---
    "toolbar.bold": {"hu": "Félkövér", "en": "Bold"},
    "toolbar.italic": {"hu": "Dőlt", "en": "Italic"},
    "toolbar.underline": {"hu": "Aláhúzott", "en": "Underline"},
    "toolbar.highlight": {"hu": "Kiemelés", "en": "Highlight"},
    "toolbar.text_color": {"hu": "Betűszín", "en": "Text color"},
    "toolbar.font_size": {"hu": "Betűméret", "en": "Font size"},
    # --- Tálcaikon ---
    "main.tray.open": {"hu": "Megnyitás", "en": "Open"},
    "main.tray.in_progress": {
        "hu": "Folyamatban lévő feladatok",
        "en": "Tasks in progress",
    },
    "main.tray.next": {"hu": "Következő feladatok", "en": "Next Tasks"},
    "main.tray.empty": {"hu": "Nincs ilyen feladat", "en": "There is no such Task"},
    "main.tray.minimized_message": {"hu": "Kicsinyítve", "en": "Minimized"},
    "general.close_to_tray": {
        "hu": "Bezáráskor tálcára kicsinyítés (kilépés helyett)",
        "en": "Minimize to tray on close (instead of quitting)",
    },
    # --- Status bar ---
    "main.status_bar.popup_empty": {
        "hu": "Nincs hátralévő feladat.",
        "en": "No remaining tasks.",
    },
    "main.status_bar.popup_title": {
        "hu": "Következő feladatok",
        "en": "Upcoming tasks",
    },
    "main.status_bar.in_progress": {"hu": "Folyamatban:", "en": "In progress"},
    "main.status_bar.in_progress_popup_title": {
        "hu": "Folyamatban lévő feladatok",
        "en": "Tasks in progress",
    },
    # --- Profilok ---
    "project.profile.add_tooltip": {
        "hu": "Új profil hozzáadása",
        "en": "Add new profile",
    },
    "project.profile.add_title": {"hu": "Új profil", "en": "New profile"},
    "project.profile.add_name_prompt": {
        "hu": "Add meg az új profil nevét:",
        "en": "Enter the name of the new profile:",
    },
    "project.profile.invalid_name": {
        "hu": "Érvénytelen név. Csak betűk, számok, szóköz és kötőjel engedélyezett.",
        "en": "Invalid name. Only letters, numbers, spaces and hyphens are allowed.",
    },
    "project.profile.name_taken": {
        "hu": "Már létezik „{name}” nevű profil (aktív, inaktív, vagy a kukában).",
        "en": "A profile named “{name}” already exists (active, inactive, or in trash).",
    },
    "project.profile.remove_action": {"hu": "Törlés (Kuka)", "en": "Delete (Trash)"},
    "project.profile.remove_title": {"hu": "Profil törlése", "en": "Delete profile"},
    "project.profile.remove_confirm_text": {
        "hu": "Biztosan a Kukába dobod a(z) „{name}” profilt? A megőrzési időn belül visszaállítható.",
        "en": "Move profile “{name}” to Trash? It can be restored within the retention period.",
    },
    "project.profile.remove_last_warning": {
        "hu": "Ez az utolsó aktív profil - ez így nem törölhető. Ha nem akarsz több profilt használni, kapcsold ki a „Több profil” beállítást.",
        "en": "This is the last active profile - it can't be deleted this way. If you no longer want multiple profiles, turn off the \"Multiple profiles\" setting.",
    },
    # --- Kuka (trash) ---
    "kuka.window_title": {"hu": "Kuka", "en": "Trash"},
    "kuka.tab.projects": {"hu": "Projektek", "en": "Projects"},
    "kuka.tab.profiles": {"hu": "Profilok", "en": "Profiles"},
    "kuka.tab.tasks": {"hu": "Feladatok", "en": "Tasks"},
    "kuka.empty": {"hu": "A kuka üres.", "en": "Trash is empty."},
    "kuka.deleted_at_label": {"hu": "Törölve: {date}", "en": "Deleted: {date}"},
    "kuka.restore_btn": {"hu": "Visszaállítás", "en": "Restore"},
    "kuka.restore_name_prompt": {
        "hu": "Add meg a visszaállított név(t):",
        "en": "Enter the name to restore as:",
    },
    "kuka.restore_name_taken": {
        "hu": "Már létezik „{name}” nevű elem - válassz másik nevet.",
        "en": "An item named “{name}” already exists - choose another name.",
    },
    "kuka.task_row_label": {
        "hu": "{project} - {title}",
        "en": "{project} - {title}",
    },
    "kuka.task_row_label_profile": {
        "hu": "{project} / {profile} - {title}",
        "en": "{project} / {profile} - {title}",
    },
    "kuka.status_total": {
        "hu": "Összes elem: {count}",
        "en": "Total items: {count}",
    },
    "kuka.menu.empty": {"hu": "Kuka ürítése", "en": "Empty trash"},
    "kuka.menu.empty_tip": {
        "hu": "Mindhárom lap (projektek, profilok, feladatok) végleges törlése",
        "en": "Permanently delete all three tabs (projects, profiles, tasks)",
    },
    "kuka.toolbar": {"hu": "Kuka eszköztár", "en": "Trash toolbar"},
    "kuka.empty_confirm_title": {"hu": "Kuka ürítése", "en": "Empty trash"},
    "kuka.empty_confirm_text": {
        "hu": "Biztosan véglegesen törlöd az ÖSSZES kukában lévő elemet (projektek, profilok, feladatok)? Ez nem vonható vissza.",
        "en": "Permanently delete ALL items in the trash (projects, profiles, tasks)? This cannot be undone.",
    },
    "kuka.empty_tab_btn": {"hu": "Lap ürítése", "en": "Empty tab"},
    "kuka.empty_tab_tip": {
        "hu": "Az aktuális lapon lévő összes elem végleges törlése (a többi lapot nem érinti)",
        "en": "Permanently delete every item on the current tab (other tabs are not affected)",
    },
    "kuka.empty_tab_confirm_title": {"hu": "Kuka – {what} ürítése", "en": "Trash – empty {what}"},
    "kuka.empty_tab_confirm_text": {
        "hu": "Biztosan véglegesen törlöd a kukából mind a(z) {count} elemet ({what})?",
        "en": "Permanently delete all {count} items ({what}) from the trash?",
    },
    "kuka.empty_tab_confirm_info": {
        "hu": "Ez nem vonható vissza. A többi lap tartalma megmarad.",
        "en": "This cannot be undone. The other tabs are kept.",
    },
    "kuka.empty_tab_confirm_yes": {"hu": "Végleges törlés", "en": "Delete permanently"},
    "main.action.show_kuka": {"hu": "Kuka", "en": "Trash"},
    "main.menu.tools.kuka": {"hu": "Kuka…", "en": "Trash…"},
    # --- Beállítások: Kuka ---
    "settings.category.trash": {"hu": "Kuka", "en": "Trash"},
    "settings.trash.auto_purge_label": {
        "hu": "Automatikus végleges törlés",
        "en": "Automatic permanent deletion",
    },
    "settings.trash.retention_days_label": {
        "hu": "Megőrzési idő (nap)",
        "en": "Retention period (days)",
    },
}


def set_language(lang_code: str) -> None:
    """Beállítja az aktuális nyelvet ('hu' vagy 'en').

    Ha ez ténylegesen megváltoztatja a nyelvet, kibocsátja a
    `language_signal.changed` szignált, hogy az élő ablakok
    frissíthessék a szövegeiket (retranslate_ui).
    """
    global _current_language
    if lang_code not in ("hu", "en"):
        raise ValueError(f"Ismeretlen nyelvkód: {lang_code}")
    if lang_code != _current_language:
        _current_language = lang_code
        language_signal.changed.emit(lang_code)


def get_language() -> str:
    """Visszaadja az aktuálisan beállított nyelvkódot."""
    return _current_language


def tr(key: str, **kwargs: str) -> str:
    """Visszaadja a kulcshoz tartozó szöveget az aktuális nyelven.

    Ha a kulcs nem található, magát a kulcsot adja vissza (így azonnal
    látszik a hiányzó fordítás, nem áll le a program).

    `kwargs`-al egyszerű `{placeholder}` behelyettesítés is végezhető,
    pl. tr("project.details_title", name="Valami") -> "Részletek – Valami".
    """

    entry = _TRANSLATIONS.get(key)
    if entry is None:
        return key
    text = entry.get(_current_language, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text
