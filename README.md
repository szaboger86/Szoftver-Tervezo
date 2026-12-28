# Szoftver-Tervező

**Verzió:** 0.14.2 · **Státusz:** aktívan fejlesztett, `.deb`-ből telepíthető

A Szoftver-Tervező egy PySide6 alapú, KDE Plasma környezethez készült asztali alkalmazás saját szoftverfejlesztési projektek átlátható kezelésére: projekt-státuszok, napi napló, feladatlisták és dokumentumok egy helyen, de vizuálisan és szerkezetileg elkülönítve egymástól.

![A főnézet: projektkártyák státuszjelzéssel](docs/screenshots/fonezet.png)

![Egy projekt „Következő feladatok” lapja](docs/screenshots/feladatok.png)

> **Megjegyzés az AI-közreműködésről:** A kód nagy része AI (Claude) segítségével
> készült, emberi tervezés, irányítás és folyamatos ellenőrzés mellett. A
> funkcionalitásért és a projekt irányáért a szerző felel.

## Miért készült

A kiindulópont egy ODT-alapú "Fejlesztési-ütemterv" dokumentum volt, amiben négyféle tartalom keveredett egyetlen lineáris szövegben: projekt-státusz/ütemterv, napi napló, technikai mélyfúrás-jegyzetek és ötletek/backlog. Ez megnehezítette a visszakeresést. A Szoftver-Tervező célja, hogy ezt a rétegeket szétválassza, miközben egy helyen, kényelmesen kezelhető marad.

## Fő funkciók

- **Kártyarács főnézet** (vagy oldalsávos nézet) — minden projekt egy kártya borítóképpel, névvel, rövid leírással és színes státuszjelzéssel (🔴 el sincs kezdve / 🟡 folyamatban / 🟢 kész). A felső sáv mutatja az éppen folyamatban lévő feladatot.
- **Projekt-részletnézet** fülekkel:
  - Áttekintés — cél, kezdés/befejezés dátuma, mérföldkövek
  - Napló — dátumozott, gazdagon formázott bejegyzések
  - Következő / Folyamatban lévő / Elkészült feladatok — háromállapotú workflow; sorrend módosítása nyilakkal, a felvétel dátuma tooltipben, a hosszú cím két sorban, „…"-tal vágva (teljes szöveg tooltipben), elkészüléskor automatikus időbélyeg
  - Dokumentumok — a projekthez tartozó fájlok kezelése
- **Profilok** — egy projekten belül külön feladat- és naplókészlet
- **Sablon feladatok** — gyakori feladatok listája, amiből egy kattintással felvehetők
- **Új projekt varázslóval**
- **Kuka** — a törölt projektek, profilok és feladatok 30 napig visszaállíthatók (laponkénti és teljes ürítéssel)
- **Adatszinkron két gép között** — a `Projektek/` mappa saját, privát Git-tárolón át automatikusan szinkronizálódik (háttérben, Online/Offline jelzővel, ütközés-ablakkal, felfüggeszthetően); kilépéskor a feltöltésről KDE-értesítés tájékoztat
- **Rendszertálca-integráció**: megnyitás, kilépés, bezáráskor tálcára kicsinyítés (kapcsolható), gyorsmenü projektenként csoportosított feladatokkal
- **Beállítások**: sötét/világos/automatikus téma (a KDE Breeze-hez igazítva), magyar/angol nyelv, naplózás, szinkron, kuka
- **Beépített súgó** (Súgó → Témakörök, Shift+F1) és élő log-ablak szintenkénti színkódolással

## Adatmodell

Projektenként egy mappa, JSON + HTML vegyes tárolással:

```text
Projektek/projects/<ProjektNév>/
├── project.json      # leírás, cél, státusz, dátumok, mérföldkövek, borítókép
├── naplo.html        # dátumozott, gazdagon formázott napló
├── feladatok.json    # feladatok: cím, állapot, felvétel/befejezés dátuma
├── docs/             # a projekt dokumentumai
├── profiles/         # (ha vannak profilok) profilonként külön feladat és napló
└── assets/           # borítókép, naplóba szúrt képek
```

A felhasználói adatok (`settings.json`, `Projektek/`, `logs/`) telepített programnál a `~/.config/szoftvertervezo/` alatt tárolódnak, nem a programfájlok mellett — ezért az újratelepítés nem viszi el az adatokat. A `dev` csatornán (fejlesztéskor) a repó gyökerében élnek, hogy ne keveredjenek az éles adatokkal.

## Telepítés

A projekt Debian-alapú rendszeren `.deb` csomagból telepíthető (a csomagot a `packaging/deb/build_deb.sh` építi helyben):

```bash
sudo dpkg -i tervezo_*.deb
```

A rendszer-értesítésekhez ajánlott a `libnotify-bin` csomag.

## Fejlesztői futtatás

```bash
./build_venv.sh        # venv + függőségek (vagy: a build_venv.desktop indítóval)
source .venv/bin/activate
python main.py
```

Kézzel: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Ágak és csatornák

Három ág van: `dev` (fejlesztés), `preview` (előzetes, tesztelés), `main` (stabil). A csatornát a `version_info.py` `BUILD_CHANNEL` értéke adja (`dev` / `preview` / `stable`), ez határozza meg az ablakcímet és az adatok helyét is.

## Tervezett

- Windows build
- Későbbi fázis: egyszerű vektoros rajzoló-jegyzet (`QGraphicsView`-alapú mini-canvas)

## Licenc

GPL-3.0-or-later

## Fejlesztőknek

Hol mit érdemes módosítani: [`docs/mi-hol-van.md`](docs/mi-hol-van.md).
