---
schema: synapse/v1
type: intent
id: 'ext-0013'
title: 'Vorschau des Imports prüft wie das Formular, pypdf bleibt leise'
description: 'Die Vorschau des PDF-Imports weist Zeilen, die die Prüfungen der Formulare nicht bestehen, mit „nicht übernehmbar“ und dem Grund ab, statt dass „Übernehmen“ mit 422 scheitert; Warnungen von pypdf erreichen das Log nicht mehr.'
profile: small
created: '2026-12-17T19:53:05+01:00'
blast_radius: {files: 6, directories: 5, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-17T19:53:05+01:00'
sources:
- id: review-ext-0012-inc-2
  resource: Review von ext-0012 INC-2 mit den echten Abrechnungen, 2026-12-16
  title: Zwei Schwächen nach dem Merge als Fix-Item
paths:
- src/orderbuch/adapters/pdf/comdirect.py
- src/orderbuch/application/orderbook.py
- src/orderbuch/domain/imports.py
- src/orderbuch/domain/model.py
- vulture_allowlist.py
- tests/**
---

## Goal

Ich als Anleger sehe schon in der Vorschau des Imports, wenn eine
gelesene Order nicht gespeichert werden kann, mit demselben Grund wie im
Formular; „Übernehmen“ speichert dann die übrigen. Beim Einlesen echter
Abrechnungen bleibt die Konsole frei von Warnungen der PDF-Bibliothek.

## Value

Im Review von ext-0012 INC-2 mit den echten Abrechnungen am 2026-12-16
zeigten sich zwei Schwächen. Die Vorschau prüft die gelesenen Felder
nicht wie ein Formular: Eine Zeile mit Datum in der Zukunft oder Kurs 0
hieße „wird übernommen“, und „Übernehmen“ scheiterte dann mit 422, das
htmx nicht anzeigt; nichts würde gespeichert, ohne Meldung. Außerdem
schreibt pypdf bei jeder echten Abrechnung lange Warnungen mit dem
ganzen Font-Verzeichnis ins Log. Der Produktinhaber wollte beides als
eigenes Fix-Item vor dem CSV-Import (Produktinhaber, 2026-12-16).

## Acceptance criteria

**AC-1** Given eine gelesene Abrechnung mit Geschäftstag nach dem
heutigen Tag, when ich die Vorschau wähle, then trägt ihre Zeile „nicht
übernehmbar: Das Datum darf nicht in der Zukunft liegen.“, sie hat keine
versteckten Felder, und „Übernehmen“ speichert die übrigen Zeilen mit
„wird übernommen“ (Produktinhaber, 2026-12-17).

**AC-2** Given gelesene Abrechnungen mit Kurs 0, Stückzahl 0 oder einer
ISIN, die die Prüfung des Formulars nicht besteht, when ich die Vorschau
wähle, then trägt jede die Marke „nicht übernehmbar:“ mit dem Text, den
das Formular für dieses Feld zeigt; mehrere Gründe einer Zeile stehen
durch ein Leerzeichen getrennt hintereinander.

**AC-3** Given eine Zeile ist „nicht übernehmbar“, when die Vorschau die
Zahl der abgewiesenen Orders nennt und ich übernehme, then zählt die
Zeile zu den abgewiesenen, und sie wird weder als Dublette noch für die
Deckung eines Verkaufs berücksichtigt.

**AC-4** Given eine PDF, bei der pypdf eine Warnung loggt, when der
Leser sie liest, then erreicht kein Eintrag des Loggers `pypdf` unter der
Stufe ERROR das Log; das Ergebnis des Lesens ist dasselbe wie vorher.

## Out of scope

- Andere Meldungen oder Prüfungen als die der bestehenden Formulare.
- Die Anzeige von 422-Antworten durch htmx; nach diesem Item entsteht
  422 nur noch, wenn jemand die versteckten Felder ändert.
- Fehler von pypdf (Stufe ERROR und darüber) und andere Logger.

## Blast radius

- **Dateien** (6 in 5 Verzeichnissen): `domain/imports.py` (Prüfung
  einer gelesenen Abrechnung), `domain/model.py` (Marke „nicht
  übernehmbar“), `application/orderbook.py` (`preview_import` prüft vor
  dem Einordnen), `adapters/pdf/comdirect.py` (Logger von pypdf),
  `vulture_allowlist.py` falls nötig, Tests unter `tests/unit/`,
  `tests/integration/` und `tests/web/`.
- **Schnittstellen und Schemata:** keine; die Routen und versteckten
  Felder bleiben, das Template zeigt Marke und Grund schon heute.
- **Komplexität:** low. Das Item ändert nicht, welche Angaben einer
  Abrechnung gelesen werden; es hält nur Text von pypdf aus dem Log.

## Approach

Fehlerklasse: Die Vorschau ordnet gelesene Abrechnungen ein, ohne sie zu
prüfen, wie `settlement_from_fields` sie bei „Übernehmen“ prüft. Die
einzige Stelle ist `Orderbook.preview_import` (`git grep -n
"_classify(uow, settlements)" src`); `import_orders` prüft schon.

`domain/imports.py` bekommt `check_settlement(s, today) ->
list[FieldError]` mit denselben Prüfhelfern, die `settlement_from_fields`
nutzt (Datum, Stückzahl, Kurs, Kosten, ISIN). `preview_import` prüft
jede gelesene Abrechnung damit; Zeilen mit Fehlern bekommen den neuen
`ImportStatus.INVALID = "nicht übernehmbar"` mit den Texten der Fehler
als `detail` und gehen nicht in `classify`. Das Template zeigt
`status: detail` bereits und trägt versteckte Felder nur für `TAKEN`.

`adapters/pdf/comdirect.py` setzt beim Laden den Logger `pypdf` auf die
Stufe ERROR; der Leser ist die einzige Stelle, die pypdf nutzt (`git grep
-n "from pypdf" src`).

## Steps

1. Test-Commit (nur `tests/**`): Unit-Tests für AC-1 bis AC-3 mit dem
   Fake-Leser und fester Uhr, ein Web-Test, dass „Übernehmen“ danach die
   übrigen Zeilen speichert, und ein Integrationstest für AC-4 mit
   `caplog` und einer PDF aus `write_pdf`, bei der pypdf warnt. Der Build
   scheitert, weil die Marke und die Stufe des Loggers fehlen.
2. Code-Commit mit `Fixes: ext-0012 INC-2`: `check_settlement`,
   `ImportStatus.INVALID`, die Prüfung in `preview_import`, die Stufe des
   Loggers in `comdirect.py`.
