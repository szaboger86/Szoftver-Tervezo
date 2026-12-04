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

Kattintásra megnyílik az **Adatszinkron** ablak: melyik gép, melyik ág,
mikor volt az utolsó szinkron, mi jött le legutóbb, és az események listája.

## Ha mindkét gépen ugyanazt módosítottad

A program először megpróbálja magától összefésülni a két változatot. Ha ez
nem megy (ugyanazt a részt módosítottad mindkét helyen), megkérdezi, melyik
változat maradjon meg – az itteni vagy a másik gépé –, vagy elhalaszthatod a
döntést későbbre.

## Mit nem szinkronizál?

- A **beállításokat** (téma, nyelv, ablakméretek, kuka-megőrzés) – ezek
  gépenként külön vannak.
- Magát a **programot** – azt minden gépre külön kell telepíteni.

Lásd még: [Az adatok helye és mentése](help:adatok-helye).
