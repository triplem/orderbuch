---
schema: synapse/v1
type: intent
id: 'ext-0026'
title: 'Gebühren-Hinweis in den Orderformularen'
description: 'Die Formulare Kauf, Verkauf und Order bearbeiten zeigen beim Tippen unter dem Feld Kosten einen Hinweis, sobald die Kosten 2 % des Ordervolumens oder mehr ausmachen; der Hinweis hält das Speichern nicht auf.'
profile: full
created: '2026-12-22T09:12:53+01:00'
blast_radius: {files: 9, directories: 5, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-22T09:12:53+01:00'
sources:
- id: request-2026-12-22
  resource: Wunsch des Produktinhabers am 2026-12-22 nach Funktionen aus der Auswertung des Depots, zuerst ein Hinweis auf teure Orders
  title: Gebühren-Hinweis
- id: wireframe
  resource: docs/items/ext-0026-gebuehren-hinweis-in-den-orderformularen/wireframe.html
  title: Wireframe ext-0026
---

## Goal

Ich als Anleger sehe schon beim Erfassen einer Order, wenn die
Ordergebühr einen großen Teil des Ordervolumens ausmacht, und kann
die Order noch vergrößern oder ganz lassen, bevor ich speichere.

## Value

Die Auswertung des Depots am 2026-12-22 zeigte: Die Kosten aller 29
Käufe sind zusammen 0,84 % des Kaufvolumens, aber elf Käufe unter
600 € kosteten 2 % und mehr, der teuerste 12,40 € auf 16,40 €. Eine
Position lag so trotz 18 % Kursgewinn 33 % im Minus. Ein Hinweis im
Formular macht das sichtbar, solange die Order noch nicht gespeichert
ist (Produktinhaber, 2026-12-22).

## Acceptance criteria

Das Ordervolumen ist Stück × Kurs. Der Hinweis erscheint, wenn die
Kosten 2 % des Ordervolumens oder mehr sind; der Anteil steht in
Prozent mit zwei Nachkommastellen, gerundet wie die übrigen Prozentwerte
(ADR-0005). Das Wireframe `wireframe.html` zeigt das Formular.

**AC-1** Given das Formular „Kauf erfassen“ mit Stück 1, Kaufkurs 16,40
und Kosten 12,40, when ich den letzten dieser Werte eintippe, then
erscheint ohne Neuladen der Seite unter dem Feld Kosten in der Farbe für
Verlust: „Die Kosten sind 75,61 % des Ordervolumens (16,40 €). Ab 2 %
lohnt sich eine größere Order oder ein Sparplan.“

**AC-2** Given das Formular „Kauf erfassen“, when ich 100 Stück zu 18,00
mit Kosten 12,40 eintippe (0,69 %), then erscheint kein Hinweis; when
ich 10 Stück zu 62,00 mit Kosten 12,40 eintippe (genau 2,00 %), then
erscheint der Hinweis mit 2,00 % und 620,00 €.

**AC-3** Given eines der Felder Stück, Kurs oder Kosten ist leer oder
ungültig, etwa Stück „abc“ oder Kurs 0, when ich tippe, then erscheint
kein Hinweis und keine Fehlermeldung; Fehler meldet das Formular wie
bisher erst beim Speichern.

**AC-4** Given das Formular „Verkauf erfassen“ oder „Order bearbeiten“,
when ich dieselben Werte eintippe, then verhält es sich wie in AC-1 bis
AC-3; when ich „Order bearbeiten“ für eine gespeicherte Order öffne,
deren Kosten 2 % oder mehr sind, then steht der Hinweis schon beim
Öffnen da, ebenso wenn ein Formular nach einem Fehler beim Speichern
wieder erscheint.

**AC-5** Given der Hinweis steht im Formular, when ich speichere, then
wird die Order gespeichert wie bisher; der Hinweis hält nichts auf.

## Out of scope

- Der Hinweis in der Vorschau des Imports.
- Eine einstellbare Schwelle; sie bräuchte Einstellungen und damit ein
  Schema.
- Die Kostenquote je Position und im Depot; das ist ein eigenes Item.
- Ein Hinweis bei Dividenden.

## Blast radius

Etwa neun Dateien in fünf Verzeichnissen:

- `src/orderbuch/domain/validation.py`: eine Funktion, die aus den drei
  getippten Feldern den Hinweis rechnet oder keinen;
- `src/orderbuch/adapters/web/app.py`: ein Endpunkt, der den Hinweis als
  Fragment liefert, und dessen Wert beim ersten Zeichnen eines
  Formulars;
- unter `src/orderbuch/adapters/web/templates/` ein neues Fragment und
  die drei Formulare `_purchase_form.html`, `_sale_form.html` und
  `_order_form.html`;
- Tests unter `tests/unit/` und `tests/web/`.

Der neue Endpunkt dient nur den eigenen Seiten; keine Schnittstelle nach
außen und kein Schema ändern sich. Die Komplexität ist niedrig. Mit
fünf Verzeichnissen liegt das Item über der Grenze des kleinen Profils.
