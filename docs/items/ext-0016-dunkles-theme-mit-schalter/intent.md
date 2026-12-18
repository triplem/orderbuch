---
schema: synapse/v1
type: intent
id: 'ext-0016'
title: 'Dunkles Theme mit Schalter'
description: 'Das Orderbuch folgt der hellen oder dunklen Systemeinstellung; ein Knopf in der Navigation schaltet Hell, Dunkel und System durch, merkt sich die Wahl im Browser, und die Diagramme wechseln mit.'
profile: small
created: '2026-12-18T16:39:33+01:00'
blast_radius: {files: 5, directories: 3, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T16:39:33+01:00'
sources:
- id: request-2026-12-17
  resource: Wunsch des Produktinhabers am 2026-12-17 nach einem dunklen Theme
  title: Dunkles Theme
paths:
- src/orderbuch/adapters/web/templates/base.html
- src/orderbuch/adapters/web/static/theme.js
- src/orderbuch/adapters/web/static/charts.js
- tests/web/**
---

## Goal

Ich als Anleger sehe das Orderbuch dunkel, wenn mein System dunkel
eingestellt ist, und kann mit einem Knopf in der Navigation zwischen
Hell, Dunkel und der Systemeinstellung wechseln. Die Wahl gilt auf allen
Seiten und nach einem Neustart des Browsers, und die Diagramme passen
sich an.

## Value

Abends und auf dunkel eingestellten Systemen blendet die helle Seite.
Der Produktinhaber wünschte am 2026-12-17 ein dunkles Theme, das der
Systemeinstellung folgt und sich per Schalter überschreiben lässt
(Produktinhaber, 2026-12-18).

## Acceptance criteria

**AC-1** Given im Browser ist keine Wahl gespeichert und das System ist
dunkel eingestellt, when ich eine Seite öffne, then zeigt sie dunkle
Farben für Hintergrund, Text, Tabellen, Formulare, Hinweise und Fehler;
ist das System hell, sieht sie aus wie heute.

**AC-2** Given eine Seite, when ich den Knopf rechts in der Navigation
wähle, then schaltet er von Hell zu Dunkel, von Dunkel zu System und von
System zu Hell; sein Symbol ist ☀, ☾ oder ◐, sein Titel und seine
Beschriftung für Screenreader „Darstellung: Hell“, „Darstellung:
Dunkel“ oder „Darstellung: System“, und die Seite wechselt sofort, ohne
neu zu laden (Produktinhaber, 2026-12-18).

**AC-3** Given ich habe Dunkel gewählt, when ich eine andere Seite öffne
oder den Browser neu starte, then gilt Dunkel weiter, und die Farbe steht
fest, bevor die Seite zum ersten Mal gezeichnet wird, sodass nichts hell
aufblitzt.

**AC-4** Given die Positionsseite oder die Auswertung mit Diagrammen,
when das Theme wechselt, then zeichnen die Diagramme neu in den Farben
des Themes mit lesbaren Achsen und Beschriftungen; Kauf- und
Verkaufsmarken sowie Gewinn und Verlust bleiben unterscheidbar.

**AC-5** Given die Wahl ist System, when das System von hell auf dunkel
wechselt oder zurück, then folgt die Seite, ohne neu zu laden.

**AC-6** Given das dunkle Theme, when man die Farben von Text, Links,
Gewinn, Verlust und gedämpftem Text gegen den Hintergrund misst, then
hat jede einen Kontrast von mindestens 4,5:1 (WCAG AA); ein Test prüft
das an den Farbwerten in `base.html`.

## Out of scope

- Die Wahl im Server oder in der Datendatei speichern.
- Weitere Themes oder frei wählbare Farben.
- Eine eigene Druckansicht.

(Produktinhaber, 2026-12-18)

## Blast radius

- **Dateien** (5 in 3 Verzeichnissen): `templates/base.html` (Farben
  als CSS-Variablen für Hell und Dunkel, Knopf, kleines Skript im Kopf),
  neu `static/theme.js` (Wahl, Speichern, Wechsel), `static/charts.js`
  (Theme für ECharts, neu zeichnen), Tests unter `tests/web/`.
- **Schnittstellen und Schemata:** keine; die Wahl liegt nur im
  `localStorage` des Browsers.
- **Komplexität:** low. Personenbezogene Daten behandelt das Item nicht.

## Approach

Alle Farben in `base.html` werden CSS-Variablen auf `:root`; die dunklen
Werte gelten unter `@media (prefers-color-scheme: dark)` für
`:root:not([data-theme="light"])` und für `:root[data-theme="dark"]`.
Vorschlag für Dunkel (Produktinhaber, 2026-12-18): Hintergrund
`#15171a`, Text `#e4e6eb`, gedämpft `#9aa0a6`, Linien `#3a3f45`, Akzent
und Links `#7aa7ff`, Gewinn `#5cc46b`, Verlust `#ff7b6e`, Fehlerfläche
`#3a1f1d`; gemessen 14,4 / 6,8 / 7,5 / 8,2 / 7,1 : 1 gegen den
Hintergrund. `color-scheme: light dark` lässt Formularfelder und
Scrollbalken mitziehen.

Ein kurzes Skript im `<head>`, vor dem Stylesheet, liest die Wahl aus
`localStorage` (in `try`/`catch`) und setzt `data-theme` auf `<html>`,
bevor gezeichnet wird (AC-3). `static/theme.js` baut den Knopf, schaltet
die Wahl durch, speichert sie, setzt `data-theme` (bei System entfernt)
und meldet einen Wechsel als Ereignis `orderbuch:theme`; es hört auf
`matchMedia("(prefers-color-scheme: dark)")` (AC-2, AC-5).
`static/charts.js` liest die Farben aus den CSS-Variablen, gibt Text-,
Achsen- und Linienfarben an ECharts und zeichnet bei `orderbuch:theme`
jedes Diagramm mit `dispose` und neuem `init` neu (AC-4). Wie
`test_charts_script.py` laufen die Tests der Skripte mit Node und
nachgebauten Objekten; ein Python-Test liest die Variablen aus
`base.html` und rechnet den Kontrast (AC-6). Im Browser prüft der
Produktinhaber von Hand.

## Steps

1. Test-Commit (nur `tests/web/**`): Node-Tests für `theme.js`
   (Reihenfolge Hell → Dunkel → System, Symbol und Titel, Speichern,
   Wechsel ohne Wahl bei System) und für `charts.js` (neu zeichnen bei
   `orderbuch:theme`, Farben aus den Variablen), ein Test auf das
   Skript im Kopf vor dem Stylesheet und den Knopf in der Navigation,
   ein Kontrasttest. Der Build scheitert, weil `theme.js` und die
   Variablen fehlen.
2. Code-Commit: Variablen und dunkle Werte in `base.html`, Skript im
   Kopf, Knopf, `theme.js`, Theme in `charts.js`.
