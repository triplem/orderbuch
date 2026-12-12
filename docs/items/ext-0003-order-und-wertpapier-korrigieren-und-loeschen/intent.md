---
schema: synapse/v1
type: intent
id: 'ext-0003'
title: 'Order und Wertpapier korrigieren und löschen'
description: 'Kauforders korrigieren, einem anderen Wertpapier zuordnen und löschen sowie Name, Typ und ISIN eines Wertpapiers korrigieren; alle abgeleiteten Werte folgen sofort.'
profile: full
created: '2026-12-09T07:39:44+01:00'
blast_radius: {files: 24, directories: 8, interfaces: ['HTTP-Routen der Oberfläche zum Bearbeiten und Löschen (nur 127.0.0.1)', 'Englische Pfade für die Routen aus ext-0002'], schemas: [], complexity: medium}
generated:
  by: 'human/triplem'
  at: '2026-12-09T07:39:44+01:00'
sources: []
---

## Goal

Ich als Anleger korrigiere eine falsch erfasste Kauforder im Browser:
Datum, Stück, Kaufkurs, Kosten, Handelsplatz und Notiz, und ich ordne sie
bei Bedarf einem anderen Wertpapier zu. Ich korrigiere Name, Typ und ISIN
eines Wertpapiers. Ich lösche eine Kauforder nach einer Rückfrage.
Einstand, Marktwert und Gewinn je Order, je Position und im Depot zeigen
danach sofort die neuen Werte. Das Item setzt US-03 des Produkt-Intents
„Persönliches Orderbuch für ETFs und Aktien“ für Kauforders um. Dabei
bekommen alle Routen der Oberfläche englische Pfade, auch die aus
ext-0002 (architect, 2026-12-10).

## Value

Tippfehler beim Erfassen lassen sich in der Oberfläche beheben, ohne die
Datendatei von Hand zu ändern. Das Item kommt vor dem Verkauf (US-02),
weil die FIFO-Rechnung auf korrekten Käufen aufbaut; eine spätere
Korrektur eines Kaufs träfe dann auch die Verkäufe
(Produktinhaber, 2026-12-09).

## Acceptance criteria

Die Beispiele rechnen mit den beiden Orders aus ext-0002: Order 1 am
01.02.2025, 10 Stück zu 100,00 € und 1,00 € Kosten; Order 2 am 01.08.2025,
5 Stück zu 120,00 € und 1,00 € Kosten; dazu ein manueller Kurs von
130,00 €. Angezeigt wird mit 2 Nachkommastellen im deutschen Format
(ADR-0005).

**AC-1** Given die beiden Beispielorders und der Kurs 130,00 €, when ich
bei Order 2 die Stückzahl auf 6 korrigiere und speichere, then zeigt
Order 2 Einstand 721,00 €, und die Position zeigt 16 Stück,
Ø-Einstandskurs 107,63 €, Einstand 1.722,00 €, Marktwert 2.080,00 €,
Gewinn 358,00 € und 20,79 %.

**AC-2** Given das Korrekturformular einer Order, when ich ein Datum in
der Zukunft, eine Stückzahl mit Nachkommastellen oder kleiner oder gleich
0, einen Kaufkurs kleiner oder gleich 0 oder Kosten unter 0 eingebe, then
wird nichts gespeichert, das Formular nennt das Feld und den Grund, und
die Order bleibt unverändert.

**AC-3** Given eine Order eines Wertpapiers und ein zweites Wertpapier,
when ich die Order dem zweiten Wertpapier zuordne, then verschwindet sie
aus der Position des ersten und erscheint in der Position des zweiten,
und beide Positionen und das Depot zeigen die neu gerechneten Werte.

**AC-4** Given ein Wertpapier mit Orders, when ich seinen Namen, Typ oder
seine ISIN korrigiere, then zeigen Position, Depotübersicht und
Kaufformular die neuen Werte, und alle Orders bleiben an diesem
Wertpapier.

**AC-5** Given zwei Wertpapiere, when ich die ISIN des einen auf die ISIN
des anderen ändere, eine ungültige ISIN oder einen leeren Namen eingebe,
then wird nichts gespeichert, und das Formular nennt das Feld und den
Grund.

**AC-6** Given die beiden Beispielorders und der Kurs 130,00 €, when ich
Order 2 lösche und die Rückfrage bestätige, then zeigt die Position
10 Stück, Einstand 1.001,00 €, Marktwert 1.300,00 €, Gewinn 299,00 € und
29,87 %; breche ich die Rückfrage ab, ändert sich nichts.

**AC-7** Given eine Position mit nur einer Order, when ich diese Order
lösche, then verschwindet die Position aus der Depotübersicht, und das
Wertpapier bleibt mit seinen Kursen erhalten und ist beim nächsten Kauf
auswählbar.

**AC-8** Given korrigierte und gelöschte Orders und Wertpapiere, when ich
die Anwendung beende und neu starte, then sind alle Änderungen erhalten.

**AC-9** Given die Anwendung, when ich Kauf erfassen, eine Position, das
Eintragen eines Kurses oder eine der neuen Seiten aufrufe, then liegen
sie unter den englischen Pfaden der Spec, und die alten deutschen Pfade
aus ext-0002 (`/kauf`, `/positionen/…`) antworten mit 404.

## Out of scope

- Verkaufsorders korrigieren oder löschen: die gibt es erst mit dem
  Verkauf (US-02), der sie selbst abdeckt.
- Manuelle Kurse löschen oder ändern, über das Ersetzen eines Kurses am
  selben Tag aus ext-0002 hinaus.
- Ein Wertpapier löschen.
- Rückgängig machen und ein Verlauf der Änderungen.

(Produktinhaber, 2026-12-09)

## Blast radius

Das Item ergänzt die Schichten, die ext-0002 angelegt hat, um Ändern und
Löschen; es folgt deren Mustern.

- **Dateien und Verzeichnisse** (etwa 24 Dateien in 8 Verzeichnissen,
  davon etwa 8 nur umbenannt):
  `src/orderbuch/domain/` (Ports für Ändern und Löschen, Validierung der
  Stammdaten, Modell), `src/orderbuch/application/orderbook.py`
  (Anwendungsfälle), `src/orderbuch/adapters/sqlite/repositories.py`
  (UPDATE und DELETE), `src/orderbuch/adapters/web/app.py` und Templates
  der Position und neuer Formulare für Order und Wertpapier, die
  umbenannten Templates des Kaufformulars, Tests unter `tests/unit/`,
  `tests/integration/` und `tests/web/` (die Web-Tests aus ext-0002
  ziehen auf die neuen Pfade um), `vulture_allowlist.py` für die neuen
  Routen.
- **Schnittstellen:** neue HTTP-Routen der Oberfläche zum Bearbeiten und
  Löschen von Orders und zum Bearbeiten von Wertpapieren; die Routen aus
  ext-0002 ziehen auf englische Pfade um. Nur auf 127.0.0.1, kein
  öffentliches API.
- **Schemata:** keine Änderung. Die eindeutige ISIN steht schon im Schema
  von ext-0002; das Item ändert und löscht nur Zeilen in `security` und
  `trade`.
- **Abhängige Module:** Bewertung und Depotübersicht lesen die geänderten
  Daten; sie rechnen weiter aus Orders und Kursen, nichts Abgeleitetes
  wird gespeichert (ADR-0002).
- **Komplexität:** medium (Produktinhaber, 2026-12-09).
- **Andere Repositories:** keine. Personenbezogene Daten behandelt das
  Item nicht.
- **Profil:** voll, weil neue Schnittstellen dazukommen
  (Produktinhaber, 2026-12-09).

Die Formulare sind im Wireframe `wireframe.html` neben diesem Intent
skizziert. Dort stehen Bearbeiten und Löschen als Aktion je Zeile der
Orders, Order und Wertpapier werden auf eigenen Seiten bearbeitet, und
nach dem Löschen der einzigen Order einer Position führt die Seite zum
Depot.
(Produktinhaber, 2026-12-10)
