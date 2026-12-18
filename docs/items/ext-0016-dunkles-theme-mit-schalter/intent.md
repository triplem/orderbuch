---
schema: synapse/v1
type: intent
id: 'ext-0016'
title: 'Dunkles Theme mit Schalter'
description: 'Das Orderbuch folgt der hellen oder dunklen Systemeinstellung; ein Knopf in der Navigation schaltet Hell, Dunkel und System durch, merkt sich die Wahl im Browser, und die Diagramme wechseln mit.'
profile: full
created: '2026-12-18T16:39:33+01:00'
blast_radius: {files: 6, directories: 3, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T16:39:33+01:00'
sources:
- id: request-2026-12-17
  resource: Wunsch des Produktinhabers am 2026-12-17 nach einem dunklen Theme
  title: Dunkles Theme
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

- **Dateien** (6 in 3 Verzeichnissen): `templates/base.html` (Farben
  als CSS-Variablen für Hell und Dunkel, Knopf, kleines Skript im Kopf),
  neu `static/theme.js` (Wahl, Speichern, Wechsel), `static/charts.js`
  (Theme für ECharts, neu zeichnen), `static/README.md` (nennt
  `theme.js` als eigenen Code), Tests unter `tests/web/`.
- **Schnittstellen und Schemata:** keine; die Wahl liegt nur im
  `localStorage` des Browsers.
- **Komplexität:** low. Personenbezogene Daten behandelt das Item nicht.
- **Profil:** voll. Das Increment fügt mit seinen Tests 754 Zeilen hinzu,
  mehr als die 300 des kleinen Profils (`synapse check` am 2026-12-18);
  Ansatz und Schritte stehen jetzt in Spec und Plan (Produktinhaber,
  2026-12-18).
