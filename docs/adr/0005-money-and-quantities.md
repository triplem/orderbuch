---
schema: synapse/v1
type: adr
id: '0005'
title: 'Money and quantities'
description: 'Beträge und Kurse sind Decimal und liegen in SQLite als TEXT; Stückzahlen sind ganze Zahlen; intern wird nie gerundet, angezeigt kaufmännisch auf 2 Stellen im deutschen Format.'
depends_on: ['0001', '0002']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-08T19:45:14+01:00'
sources:
- id: intent-ext-0002
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/intent.md
  title: Intent ext-0002
---

## Context

Das Orderbuch rechnet mit Geld: Einstand, Marktwert, Gewinn und später
FIFO, Dividenden und XIRR. Gleitkommazahlen erzeugen Rundungsfehler, die
in Summen und Prozentwerten sichtbar werden. Jedes Item, das Beträge
speichert, rechnet oder anzeigt, braucht dieselben Regeln.

## Decision

We will treat money and quantities as follows in the whole project:

- **Beträge und Kurse** sind `decimal.Decimal`, nie `float`. In SQLite
  liegen sie als TEXT in der kanonischen Form von `str(Decimal)`, damit
  sie exakt zurückgelesen werden.
- **Stückzahlen** sind ganze Zahlen: `int` im Code, INTEGER in SQLite.
  Bruchstücke gibt es im Orderbuch nicht (Produktinhaber, 2026-12-08).
- **Intern wird nie gerundet.** Prozentwerte sind Gewinn geteilt durch
  eingesetztes Kapital, kapitalgewichtet, nie der Mittelwert einzelner
  Prozentwerte.
- **Anzeige:** kaufmännisch gerundet (`ROUND_HALF_UP`) auf 2
  Nachkommastellen, im deutschen Format mit Punkt als Tausender- und Komma
  als Dezimaltrennzeichen (1.234,56); Prozentwerte ebenso (29,87).
- **Eingabe:** Komma und Punkt werden als Dezimaltrennzeichen angenommen;
  eine Eingabe mit beiden Zeichen liest das letzte als Dezimaltrennzeichen.
  (architect, 2026-12-08)

## Consequences

- Rechnungen in `orderbuch.domain` arbeiten nur mit `Decimal` und `int`;
  ein `float` in einer Signatur der Domäne ist ein Fehler im Review.
- Die Formatierung für die Anzeige liegt an einer Stelle im Web-Adapter.
- Ein Import aus PDF oder CSV wandelt Zahlen beim Einlesen in `Decimal`.

## Alternatives considered

- **ROUND_HALF_EVEN** (Standard von Python): weicht bei ,xx5 von Banken
  und Tabellenkalkulationen ab.
- **Beträge als ganze Cent (INTEGER):** exakt, aber Kurse haben oft mehr
  als zwei Nachkommastellen.
- **Regeln nur in der Spec von ext-0002:** spätere Items müssten sie dort
  suchen; eine Abweichung fiele nicht als ADR-Änderung auf.
