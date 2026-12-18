---
schema: synapse/v1
type: spec
id: 'ext-0015'
title: 'Orders und Dividenden aus comdirect-CSV einlesen'
description: 'Der Port SettlementReader wird zu ImportReader, der Orders und Dividenden liefert oder eine Datei ablehnt; ein Adapter adapters/csv liest Abrechnungen- und Umsätze-CSV, das Wertpapier bekommt eine WKN (SCHEMA_VERSION 5), über die Dividenden ihr Wertpapier finden.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T08:20:52+01:00'
sources:
- id: intent
  resource: docs/items/ext-0015-orders-und-dividenden-aus-comdirect-csv-einlesen/intent.md
  title: Intent ext-0015
- id: spec-ext-0012
  resource: docs/items/ext-0012-orders-aus-comdirect-abrechnungen-pdf-einlesen/spec.md
  title: Spec ext-0012 (Vorschau und Übernehmen)
- id: probe-2026-12-18
  resource: Aufbau der zwei CSV-Exporte des Produktinhabers, lokal gesichtet am 2026-12-15 und 2026-12-18, nichts kopiert
  title: Spalten, Kodierung und Zahlenformat
adrs: ['0002', '0004', '0005', '0006']
triggers: [interface, schema, personal-data, security-path]
---

## Overview

Das Wertpapier bekommt eine optionale WKN (Spalte `wkn`, eindeutig,
`SCHEMA_VERSION` 5; AC-6, AC-8). Der Port `SettlementReader` wird zu
`ImportReader`: `read(data)` liefert eine Liste von Einträgen (`Settlement`
für Orders, neu `DividendCredit` für Dividenden), einen Grund oder `None`
für „nicht meine Dateiart“. Das Orderbuch bekommt eine Liste von Lesern
und nimmt den ersten, der eine Datei annimmt (AC-5). Neu ist
`adapters/csv/comdirect.py` mit den Lesern der Abrechnungen-CSV (AC-1)
und der Umsätze-CSV (AC-2, AC-7). `classify` ordnet Dividenden über die
WKN ihrem Wertpapier zu, auch einem, das eine Order derselben Auswahl
anlegt (AC-3), und erkennt Dubletten (AC-4). Die Seite „Import“ aus
ext-0012 zeigt beides; „Übernehmen“ speichert Orders und Dividenden in
einer Transaktion.

## Design

**Leser als Liste** (Produktinhaber, 2026-12-18). Optionen waren eine
Liste von Lesern, die je Datei „nicht meine“ sagen dürfen, oder ein
Verteiler in `main.py`. Die Liste hält die Wahl im Orderbuch, erlaubt
weitere Leser ohne Änderung der Verdrahtung und braucht keine Kenntnis
von Dateiformaten außerhalb der Adapter. Nimmt kein Leser eine Datei an,
heißt sie „keine bekannte CSV der comdirect“, wenn sie nicht mit `%PDF`
beginnt; der PDF-Leser nimmt jede Datei mit `%PDF` am Anfang an und
lehnt eine kaputte mit „keine lesbare PDF“ ab. Den Text „keine bekannte
CSV der comdirect“ liefert der CSV-Leser selbst für jede Datei ohne
`%PDF`, die er nicht erkennt, so bleibt das Orderbuch frei von
Dateiformaten.

**Abrechnungen-CSV.** UTF-8 (mit oder ohne BOM), Komma, Zahlen im
US-Format (`"9,780.54"`, Stücke `87.000`). Erkannt an der Kopfzeile, die
mit `Abrechnungstag,Datum Ausführung,WKN,ISIN,Bezeichnung,Geschäftsart`
beginnt. Je Zeile: Art aus `Geschäftsart` (`Kauf`, `Verkauf`), Tag aus
`Datum Ausführung`, Stücke, Kurs, Kosten = Betrag von `Entgelt (Summe
eigen und fremd) EUR`, Bezeichnung, ISIN, WKN, Ordernummer; Börse leer.
Eine Zeile mit Währung außer EUR oder Stücken mit Nachkommastellen
ungleich 0 wird nicht gelesen; die Datei liefert dann „Zeile N: Kurs
nicht in EUR“ bzw. „Zeile N: Bruchstücke werden nicht unterstützt“ als
`Unread` je Zeile, die übrigen Zeilen kommen in die Vorschau.

**Umsätze-CSV.** Latin-1, Semikolon, CRLF, mehrere Abschnitte. Erkannt
an der ersten Zeile `"Umsätze Verrechnungskonto"` (oder einer anderen
Zeile `"Umsätze …"`) und der Kopfzeile `"Buchungstag";"Wertstellung
(Valuta)";"Vorgang";"Buchungstext";"Umsatz in EUR"`. Gelesen werden nur
Zeilen mit `Vorgang` = `Kupon`; alle anderen Zeilen und Abschnitte
übergeht der Leser, ohne ihren Inhalt weiterzugeben (AC-5, AC-7). Aus
einer Kupon-Zeile: WKN = das Wort aus sechs Zeichen `[A-Z0-9]` mit einer
Ziffer direkt vor der Währung des Ertrags im Buchungstext, Datum aus
`ERTRAEGNISGUTSCHRIFT VOM TT.MM.JJ` (zweistellige Jahre als 20JJ), sonst
der Buchungstag; Betrag = `Umsatz in EUR` im deutschen Format.

**Dateiformate, Zeichen für Zeichen.** Die Kopfzeilen stammen aus den
echten Exporten (nur Spaltennamen, keine Daten); die Datenzeilen sind
erfunden, mit Aufbau und Zahlenformat der echten. Die Leser nennen jede
Spalte genau mit diesem Namen, und die Tests nutzen genau diese
Kopfzeilen (ext-0015 INC-2, erster Lauf: geratener Spaltenname
`Stücke` statt `Stücke/Nom.`).

Abrechnungen-CSV (UTF-8, ohne BOM, LF; Kopfzeile in einer Zeile):

```text
Abrechnungstag,Datum Ausführung,WKN,ISIN,Bezeichnung,Geschäftsart,Stücke/Nom.,Kurs,Währung,Kurswert EUR,Kundenendbetrag EUR,Entgelt (Summe eigen und fremd) EUR,Orderprovision EUR,Börsenplatzabhängiges Entgelt EUR,Kanalzuschlag EUR,Umschreibeentgelt EUR,"Abwicklungsentgelt ""Clearstream"" / ""Streifband"" EUR",Ausgabeaufschlag gesamt EUR,Fremde Spesen EUR,Maklercourtage EUR,Lieferspesen EUR,Börsenspesen EUR,Transaktionssteuer(n) EUR,Versandpauschale EUR,Rücknahmeabschlag EUR,Bonifikation Kunde EUR,Ordernummer,Devisenkurs
09.06.2021,09.06.2021,A0RPWH,IE00B4L5Y983,WELT-ETF DLA,Kauf,87.000,112.420,EUR,"-9,780.54","-9,824.03",-43.49,-29.35,-2.50,,,,,,,,-11.64,,,,,0000226782881,
```

- Gelesen werden `Datum Ausführung`, `WKN`, `ISIN`, `Bezeichnung`,
  `Geschäftsart`, `Stücke/Nom.`, `Kurs`, `Währung`, `Entgelt (Summe
  eigen und fremd) EUR` und `Ordernummer`; die übrigen Spalten nicht.
- Beträge sind negativ bei Kauf und positiv bei Verkauf; Kosten sind
  der Betrag des Entgelts ohne Vorzeichen. Ein leeres Entgelt ist 0.

Umsätze-CSV (Latin-1, CRLF). Ein Export hat einen oder zwei Abschnitte:
„Umsätze Verrechnungskonto“ und „Umsätze Depot“; ein Export kann auch
nur den Abschnitt „Umsätze Depot“ haben. Die erste Zeile ist leer oder
`;`. Aufbau mit erfundenen Werten:

```text
;
"Umsätze Verrechnungskonto";"Zeitraum: 180 Tage";
"Neuer Kontostand";"65,97 EUR";

"Buchungstag";"Wertstellung (Valuta)";"Vorgang";"Buchungstext";"Umsatz in EUR";
"14.12.2026";"15.12.2026";"Kupon";" Buchungstext: ERTRAEGNISGUTSCHRIFT VOM 11.12.26 DEPOTBESTAND: 100,000 WELT-ETF DLA A0RPWH USD 0,018 Abr.Betrag Brutto 2,15 EUR Steuerabzug 0,40- EUR Ref. 7Q2X41AB9K0LMN3P/4";"1,75";
"01.12.2026";"01.12.2026";"Depotentgelt";" Buchungstext: Depotentgelt";"-1,00";

"Alter Kontostand";"64,22 EUR";

"Umsätze Depot";"Zeitraum: 180 Tage";

"Buchungstag";"Geschäftstag";"Stück / Nom.";"Bezeichnung";"WKN";"Währung";"Ausführungskurs";"Umsatz in EUR";
"10.11.2026";"07.11.2026";"10";"WELT-ETF DLA";"A0RPWH";"EUR";"98,10";"-981,00";
```

- Erkannt ist die Datei an einer Zeile, die mit `"Umsätze ` beginnt.
  Ein Export ohne Abschnitt „Umsätze Verrechnungskonto“ ist erkannt und
  liefert keine Einträge (leere Liste), keinen Grund.
- Gelesen werden nur die Zeilen nach der Kopfzeile `"Buchungstag";
  "Wertstellung (Valuta)";…` mit `Vorgang` `Kupon`, bis zur nächsten
  leeren Zeile. Der Buchungstext beginnt mit einem Leerzeichen; die WKN
  steht direkt vor der Währung des Ertrags (`A0RPWH USD`), die Referenz
  nach `Ref. ` bis zum Ende des Texts.

**WKN.** Optional, sechs Zeichen `[A-Z0-9]`, in Großbuchstaben; leer ist
erlaubt. Eindeutig über alle Wertpapiere (Spalte `UNIQUE`, `NULL` für
keine). Das Formular „Wertpapier ändern“ zeigt das Feld; eine WKN eines
anderen Wertpapiers gibt „Diese WKN gehört schon zu „Name“.“ (AC-6). Der
PDF-Leser liest die WKN aus der Zeile der Bezeichnung, die er heute schon
findet. „Übernehmen“ legt ein neues Wertpapier mit WKN an und trägt die
WKN bei einem bekannten Wertpapier ohne WKN nach (Produktinhaber,
2026-12-18); eine abweichende vorhandene WKN bleibt, und eine WKN, die
einem anderen Wertpapier gehört, wird nicht nachgetragen.

**Einordnen von Dividenden.** Eine `DividendCredit` sucht ihr Wertpapier
über die WKN: erst unter den gespeicherten, dann unter den Orders der
Auswahl, die ein neues Wertpapier anlegen. Ohne Treffer: „Wertpapier mit
WKN X unbekannt“ (neuer `ImportStatus.UNKNOWN`). Dubletten nach
(ISIN, Datum, Betrag) gegen gespeicherte Dividenden („schon vorhanden“)
und gegen frühere Zeilen der Auswahl („doppelt in der Auswahl“). Die
Prüfungen der Formulare (Datum nicht in der Zukunft, Betrag > 0) laufen
wie in ext-0013 vorher und geben „nicht übernehmbar“.

**Versteckte Felder.** Jede Zeile „wird übernommen“ trägt wie bisher
`kind`, `isin`, `name`, `date`, `quantity`, `price`, `costs`, `venue`,
`order_number`, dazu `wkn` und `amount`. Eine Dividende hat `kind` =
`DIVIDEND`, `isin` des gefundenen Wertpapiers, `date`, `amount`, `wkn`;
die Felder einer Order bleiben leer. `import_orders` prüft jede Zeile je
nach `kind` und ordnet erneut ein.

(architect, 2026-12-18: Q1)

**Notiz der Dividende:** „Kupon Ref. 3N5C29NF4C3QCFU6/4“ mit der
Referenz der Bank aus dem Buchungstext (`Ref. ` bis zum Ende des Texts),
damit sich die Dividende im Kontoauszug wiederfinden lässt; ohne
Referenz bleibt die Notiz leer. In den versteckten Feldern trägt
`order_number` bei einer Dividende diese Referenz.

(architect, 2026-12-18: Q2)

**Seite.** Das Layout zeigt `wireframe.html`. Die Dateiauswahl nimmt
`.pdf` und `.csv`; die Spalte „Kosten / Betrag“ zeigt bei Dividenden den
Betrag, Stück und Kurs bleiben leer, eine Dividende ohne Wertpapier zeigt
„WKN X“ als Name. Die Meldung nach „Übernehmen“ heißt „N übernommen, M
abgewiesen.“, weil es nicht mehr nur Orders sind.

**Persönliche Daten (AC-7).** Der CSV-Leser gibt aus der Umsätze-CSV nur
`DividendCredit(wkn, date, amount, reference)` weiter; Kontostand, Überweisungen,
Namen und IBAN verlassen den Adapter nie, auch nicht in einem Grund.
Gründe nennen Zeilennummern, keine Inhalte.

## Interfaces

- `POST /import`: zusätzliche Listenfelder `wkn` und `amount`; `kind`
  nimmt auch `DIVIDEND`.
- `POST /import/preview`: nimmt neben PDFs CSV-Dateien (`accept`
  `.pdf,.csv`); Grenzen wie in ext-0012 (50 Dateien, 5 MB).
- `GET/POST /securities/{id}/edit`: Feld `wkn`.
- Schema: `security.wkn TEXT UNIQUE` (NULL erlaubt); `SCHEMA_VERSION` 5;
  ältere Dateien lehnt `open_database` nach ADR-0006 ab (AC-8).
- `pyproject.toml`: `orderbuch.adapters.csv` im Unabhängigkeitsvertrag der
  Adapter; `csv` (Standardbibliothek) im Verbotsvertrag für `domain` und
  `application`.

## Program design

```python
# domain/model.py
@dataclass(frozen=True)
class Security:
    ...
    wkn: str | None = None  # neu, am Ende, damit alle Aufrufe bleiben


@dataclass(frozen=True)
class Settlement:
    ...
    wkn: str = ""  # neu; PDF und Abrechnungen-CSV nennen sie


@dataclass(frozen=True)
class DividendCredit:
    wkn: str
    date: date
    amount: Decimal
    reference: str  # „Ref. …“ der Bank, sonst leer


type ImportItem = Settlement | DividendCredit
# ImportStatus bekommt UNKNOWN = "unbekannt" (Text: „Wertpapier mit WKN X unbekannt“)
# ImportRow.settlement wird ImportRow.item: ImportItem; dazu security_name: str


# domain/ports.py: SettlementReader -> ImportReader
class ImportReader(Protocol):
    def read(self, data: bytes) -> list[ImportItem] | str | None: ...


# domain/validation.py
def check_wkn(text: str, out: Collector) -> str | None: ...


# validate_security(name, type_text, isin, security_id, wkn: str = "")


# domain/imports.py
def classify(
    items: Sequence[ImportItem],
    known: Mapping[str, Security],
    by_wkn: Mapping[str, Security],
    trades: Mapping[int, list[Trade]],
    dividends: Mapping[int, list[Dividend]],
) -> list[ImportRow]: ...
def item_from_fields(fields: Mapping[str, str], today: date) -> ImportItem | list[FieldError]: ...


# application/orderbook.py
Orderbook(uow_factory, clock, price_source=None, import_readers=())
# preview_import, import_orders wie bisher, mit ImportItem


# adapters/csv/comdirect.py
class ComdirectCsvReader:  # implementiert ImportReader
    def read(self, data: bytes) -> list[ImportItem] | str | None: ...


def parse_settlements(text: str) -> list[Settlement | str]: ...
def parse_credits(text: str) -> list[DividendCredit]: ...
```

- **AC-1, AC-5:** `POST /import/preview` → `preview_import` → je Datei
  die Leser der Reihe nach, der erste mit Ergebnis ungleich `None` →
  `check_settlement` → `classify` → Vorschau.
- **AC-2, AC-3, AC-4:** wie oben; `classify` sucht Dividenden über
  `by_wkn` und über die Settlements der Auswahl mit neuem Wertpapier.
- **AC-6:** `security_edit_post` → `correct_security(..., wkn)` →
  `validate_security` mit `check_wkn` und Prüfung gegen
  `securities.by_wkn`; `_store` legt mit WKN an oder trägt nach.
- **AC-7:** nur `DividendCredit` verlässt den Leser der Umsätze.
- **AC-8:** `SCHEMA_VERSION = 5`, Spalte `wkn`; `SecurityRepository`
  bekommt `by_wkn(wkn) -> Security | None`.

## Risks and triggers

- **Schema (Trigger `schema`):** `SCHEMA_VERSION` 5; nach ADR-0006 muss
  der Produktinhaber eine neue Datendatei anlegen und neu einlesen. Das
  ist der Weg, den das Item ohnehin eröffnet.
- **Interface:** `POST /import` und das Formular des Wertpapiers.
- **Personal data:** die Umsätze-CSV nennt Kontostand, Überweisungen,
  Namen und IBAN; siehe Design. Tests nutzen nur erfundene CSV-Zeilen
  (ADR-0004).
- **Security path:** `pyproject.toml` (Verträge von import-linter).
- **WKN im Buchungstext:** nur am Aufbau von elf echten Kupon-Zeilen
  geprüft; findet der Leser keine WKN, ist die Zeile „Zeile N: keine
  Dividende erkennbar“ unter „Nicht gelesen“.
- **Umbenennung des Ports:** berührt den PDF-Leser, `main.py` und die
  Tests aus ext-0012; das erste Increment macht sie ohne neues Verhalten.

## Decisions

- Leser als Liste mit `None` für „nicht meine Dateiart“
  (Produktinhaber, 2026-12-18).
- WKN am Wertpapier; Dividenden finden ihr Wertpapier über sie
  (Produktinhaber, 2026-12-18).
- Datum einer Dividende aus „ERTRAEGNISGUTSCHRIFT VOM“, sonst Buchungstag
  (Produktinhaber, 2026-12-18).
- Fehlende WKN eines bekannten Wertpapiers trägt „Übernehmen“ nach
  (Produktinhaber, 2026-12-18).
- Gleiche Seite „Import“ für PDF und CSV (Produktinhaber, 2026-12-18).
