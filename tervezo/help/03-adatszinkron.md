# Adatok szinkronizálása (GitHub)

Két (vagy több) gép között a projektjeidet egy **saját, privát GitHub-tárolón**
keresztül tarthatod egyformán. Amit az egyik gépen módosítasz, kis idő
múlva a másikon is megjelenik.

## Két külön tároló

- **Szoftver-Tervezo** – a program *kódja*, nyilvános.
- **szoftvertervezo-adat** – a *te adataid*, **privát**: csak te látod,
  bejelentkezve. Ezt neked kell létrehoznod (Beállítások → Szinkronizálás →
  Fiók → *Tároló létrehozása a GitHubon*), README nélkül.

## Beállítás

1. Kell egy **SSH-kulcs**, ami hozzá van adva a GitHub-fiókodhoz
   (Fiók lap → *SSH-kulcsok*).
2. Fájl → **Adatok szinkronizálása (GitHub)** – a Beállítások Fiók lapja nyílik.
3. Ellenőrizd a címet, **Kapcsolat ellenőrzése**, majd **OK**.
4. A program letölti a meglévő adataidat, és innentől magától szinkronizál.

## Miért van előre kitöltve a cím?

A cím **nincs beleírva a programba**. Amikor megnyitod a Fiók lapot, a
program megkérdezi a GitHubot, *kié az ezen a gépen lévő SSH-kulcs* – a
GitHub ilyenkor a kulcs tulajdonosának felhasználónevével válaszol. Ebből
rakja össze a javasolt címet:

```
git@github.com:<a te felhasználóneved>/szoftvertervezo-adat.git
```

Ezért:

- **A saját gépeden** – ahol a kulcsod megvan – a *te* címed jelenik meg.
- **Más gépén** a *saját* felhasználóneve jelenik meg (ha neki van kulcsa a
  GitHubon), a tiéd soha.
- **Kulcs nélkül** (új gép, frissen telepített rendszer, vagy a kulcs nincs
  a GitHubhoz adva) a mező **üres** marad, csak egy halvány minta látszik
  benne – ilyenkor a címet kézzel kell beírni, vagy előbb a kulcsot beállítani.

A cím csak javaslat: az OK előtt bármikor átírhatod.

## Az állapotjelző (az állapotsor bal oldalán)

- **● Online** – minden fent van; *„· n nincs fent”*, ha van még feltöltetlen
  változás.
- **○ Offline** – nincs kapcsolat; a változások megmaradnak, és amint újra
  van net, felmennek.
- **⟳ Szinkronizálás…** – éppen dolgozik.
- **⚠ Szinkron-hiba** – kattints rá a részletekért.
- **⏸ Szünetel** – a szinkron fel van függesztve (l. lent).

Kattintásra megnyílik az **Adatszinkron** ablak: melyik gép, melyik ág,
mikor volt az utolsó szinkron, mi jött le legutóbb, és az események listája.

## Szinkron felfüggesztése

Ha egy ideig nem szeretnéd, hogy a program a háttérben szinkronizáljon (például
hosszabb írás közben, vagy egy próbához), az eszköztár **Szinkron
felfüggesztése** gombjával szüneteltetheted.

- Csak **erre a munkamenetre** szól: a Beállításokban az *Automatikus
  szinkron* bekapcsolva marad, és a következő indításkor minden a megszokott
  módon megy.
- Felfüggesztve nincs feltöltés módosítás után, nincs időzített letöltés, és
  nincs felugró értesítés. A jelző ilyenkor **⏸ Szünetel** (és ha van:
  *„· n nincs fent”*).
- A **Szinkronizálás most** gomb (az Adatszinkron ablakban) ilyenkor is
  működik, ha egyszer mégis kell.
- **Szinkron folytatása**: ugyanazzal a gombbal; a közben kimaradtat rögtön
  pótolja.
- **Kilépéskor**, ha felfüggesztve van és van fel nem töltött változás,
  megkérdezi, feltöltse-e. Ha nem, a változások ezen a gépen maradnak, és a
  következő indításkor mennek fel – addig a másik gép nem látja őket.

A gomb csak bekapcsolt automatikus szinkronnál használható.

## Ha mindkét gépen ugyanazt módosítottad (ütközés)

A program először megpróbálja magától összefésülni a két változatot. Ami nem
ütközik, az mindkét gépről megmarad. Ha ugyanazt a tételt módosítottad
mindkét helyen (például ugyanannak a projektnek a feladatait), megnyílik az
**Ütközés** ablak:

- **Ütköző tételek** – emberi nyelven, melyik projekt melyik része ütközik
  (például *„Build” projekt feladatai*).
- **Két oszlop: ezen a gépen / a másik gépen** – mindkét oldalon a gép neve,
  mikor módosították utoljára, és hogy mi változott:
  - **⚠ Ütköző változások** – a választás ezekre vonatkozik;
  - **• Magától összefésülődik** – ezek mindenképp megmaradnak.
- **Részletek (fájlok)** – a pontos fájllista, ha kell.

A gombok:

- **Az itteni marad** / **A másik gépé marad** – az ütköző tételeknél ez a
  változat marad meg.
- **Később döntök** (ez az alapértelmezett, így egy véletlen Enter nem dönt) –
  a helyi adatok változatlanok maradnak, a következő szinkronnál újra
  megkérdezi.

A nem választott változat sem vész el: a privát adat-tároló történetében
megmarad.

## Mit nem szinkronizál?

- A **beállításokat** (téma, nyelv, ablakméretek, kuka-megőrzés) – ezek
  gépenként külön vannak.
- Magát a **programot** – azt minden gépre külön kell telepíteni.

Lásd még: [Az adatok helye és mentése](help:adatok-helye).
