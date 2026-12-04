# Az adatok helye és mentése

## Hol vannak?

Telepített programnál minden adat a saját felhasználói mappádban van:

```
~/.config/szoftvertervezo/
├── Projektek/              ← a projektjeid (feladatok, napló, dokumentumok)
│   ├── projects/
│   ├── trash/              ← a kukába tett projektek
│   └── inbox/
├── settings.json           ← a beállításaid (téma, nyelv, kuka, szinkron)
├── sablon_feladatok.json   ← a „Sablon feladatok” listája
└── logs/                   ← naplók (Eszközök → Napló)
```

A program maga (a `/usr/share/…` alatt) **nem tartalmaz adatot** – a
telepítőcsomagban csak a program van.

## Eltávolítás és újratelepítés

- A csomag eltávolítása – még a teljes (`apt purge`) eltávolítás is – **nem
  törli** a fenti mappát. Ez szándékos: egy újratelepítés nem viheti el az
  adataidat. Újratelepítés után a program ott folytatja, ahol abbahagytad –
  a szinkron-beállítással együtt.
- Ha valóban tiszta lappal szeretnél indulni, a program bezárása után a
  mappát is el kell távolítani (előtte érdemes elmenteni):

```
mv ~/.config/szoftvertervezo ~/szoftvertervezo-mentes
```

Ilyenkor a következő indításnál csak az üres **Alap_projekt** lesz meg.

## Mentés

- A legegyszerűbb mentés a fenti mappa átmásolása.
- Ha be van kapcsolva az [Adatok szinkronizálása](help:adatszinkron), a
  projektjeid a GitHubon, egy privát tárolóban is megvannak – a
  beállítások (`settings.json`) viszont gépenként külön vannak, azokat a
  szinkron nem viszi át.
