# Orderbuch

Ein persönliches Orderbuch für ETFs und Aktien. Es läuft lokal im
Browser, speichert alles in einer SQLite-Datei auf dem eigenen Rechner
und rechnet Gewinne nach FIFO, Rendite pro Jahr (XIRR) und
Gesamtrendite mit Dividenden.

## Voraussetzungen

Nur [uv](https://docs.astral.sh/uv/) ab Version 0.9. uv holt Python 3.14
und alle Abhängigkeiten aus `uv.lock`.

## Starten

```sh
uv sync
uv run orderbuch
```

Danach im Browser <http://127.0.0.1:8000> öffnen. Der Server lauscht
nur auf 127.0.0.1, ist also von anderen Rechnern aus nicht erreichbar.
Beenden mit Strg+C.

### Optionen

| Option | Bedeutung | Ohne Option |
| --- | --- | --- |
| `--data PFAD` | Datendatei | `$XDG_DATA_HOME/orderbuch/orderbuch.db`, sonst `~/.local/share/orderbuch/orderbuch.db` |
| `--port PORT` | Port auf 127.0.0.1 | `8000` |
| `--eodhd-key PFAD` | Datei mit dem Schlüssel für EODHD | `$XDG_CONFIG_HOME/orderbuch/eodhd.key`, sonst `~/.config/orderbuch/eodhd.key` |

Beispiel mit einer zweiten Datendatei zum Ausprobieren:

```sh
uv run orderbuch --data /tmp/test.db --port 8001
```

### Datendatei

Die Datendatei entsteht beim ersten Start. Sichern heißt: die Datei
kopieren, während das Orderbuch nicht läuft. Ändert eine neue Version
das Format der Datei, lehnt das Orderbuch eine ältere Datei mit
„Datendatei … hat ein älteres Format; bitte neu anlegen.“ ab; eine
Umwandlung gibt es nicht (ADR-0006).

## Bedienen

- **Depot** (`/`): alle Positionen mit Stück, Kurs, Marktwert, Gewinn
  und Rendite; sortierbar, Spalten lassen sich ausblenden, geschlossene
  Positionen ein- und ausblenden. Ein Klick auf ein Wertpapier öffnet
  seine Seite.
- **Kauf erfassen** (`/purchases/new`): ein Kauf eines bekannten oder
  neuen Wertpapiers (ISIN, Name, Typ).
- **Positionsseite:** Kursverlauf, Orders, Dividenden; dort werden
  Verkäufe, Dividenden und manuelle Kurse erfasst und Orders korrigiert
  oder gelöscht. Verkäufe nehmen die ältesten Stücke zuerst (FIFO).
- **Auswertung** (`/analysis`): Verlauf des Depots, Aufteilung nach
  Wertpapier und Typ, Gewinne je Position.
- **Kurse abrufen** (Schaltfläche im Depot): holt bei EODHD den letzten
  Schlusskurs jeder offenen Position, beim ersten Mal dazu die Kurse
  eines Jahres. Am selben Tag gilt ein manueller Kurs vor einem
  abgerufenen, dieser vor dem Kurs einer Order.
- **Import** (Link im Depot): Wertpapierabrechnungen der comdirect als
  PDF, Kauf und Verkauf, mehrere auf einmal. Die Vorschau zeigt, was
  übernommen wird, was schon vorhanden, doppelt, nicht gedeckt oder
  nicht übernehmbar ist; gespeichert wird erst nach „Übernehmen“. Die
  PDFs selbst werden nicht gespeichert.

### Schlüssel für EODHD

Der Kursabruf braucht einen kostenlosen Schlüssel von
[EODHD](https://eodhd.com) (20 Abrufe am Tag). Der Schlüssel gehört in
eine Datei außerhalb des Repositorys, lesbar nur für dich:

```sh
mkdir -p ~/.config/orderbuch
install -m 600 /dev/null ~/.config/orderbuch/eodhd.key
$EDITOR ~/.config/orderbuch/eodhd.key   # nur den Schlüssel eintragen
```

Ohne Datei ist „Kurse abrufen“ gesperrt, und das Depot nennt den Pfad,
den das Orderbuch liest. Der erste Abruf braucht zwei Abrufe je offener
Position, jeder weitere einen; reicht das Tageslimit nicht, bricht der
Abruf ab und nennt die Wertpapiere ohne Kurs. Der Schlüssel steht nie in
der Datendatei, einer Meldung oder einer Seite (ADR-0008).

## Entwickeln

```sh
uv run poe check   # alle Prüfungen: Lock, Format, Lint, Typen, Architektur, Duplikate, toter Code, Tests
uv run pytest tests/unit   # nur einen Teil der Tests
```

- Aufbau in Schichten `domain`, `application`, `adapters` und `main`
  (ADR-0002); die Entscheidungen stehen unter `docs/adr/`.
- Jede Änderung ist ein Item unter `docs/items/` mit Intent, Spec und
  Plan. synapse prüft jeden Branch mit `synapse check`, gemergt wird
  mit `synapse merge`; die Regeln für Agenten stehen
  in `CLAUDE.md`.
- Tests liegen unter `tests/` und greifen nie ins Netz; Abrechnungen in
  Tests sind erfunden (ADR-0004).
