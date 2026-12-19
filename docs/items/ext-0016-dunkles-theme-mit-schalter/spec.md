---
schema: synapse/v1
type: spec
id: 'ext-0016'
title: 'Dunkles Theme mit Schalter'
description: 'Alle Farben von base.html werden CSS-Variablen mit dunklen Werten für System und Wahl; ein Skript im Kopf setzt die gespeicherte Wahl vor dem Zeichnen, theme.js schaltet sie durch, und charts.js zeichnet die Diagramme in den Farben der Variablen neu.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T23:55:52+01:00'
sources:
- id: intent
  resource: docs/items/ext-0016-dunkles-theme-mit-schalter/intent.md
  title: Intent ext-0016
- id: wireframe
  resource: docs/items/ext-0016-dunkles-theme-mit-schalter/wireframe.html
  title: Wireframe ext-0016
adrs: []
triggers: []
---

## Overview

`base.html` legt jede Farbe als CSS-Variable auf `:root` ab. Die dunklen
Werte gelten unter `@media (prefers-color-scheme: dark)` für
`:root:not([data-theme="light"])` und für `:root[data-theme="dark"]`
(AC-1, AC-5). Ein Skript im `<head>`, vor dem Stylesheet, setzt
`data-theme` aus `localStorage`, bevor die Seite gezeichnet wird (AC-3).
Das neue `static/theme.js` schaltet die Wahl mit einem Knopf rechts in
der Navigation durch, speichert sie und meldet jeden Wechsel als
Ereignis `orderbuch:theme` (AC-2, AC-5). `static/charts.js` liest die
Farben aus den Variablen und zeichnet bei diesem Ereignis neu (AC-4). Ein
Test rechnet den Kontrast der dunklen Farben nach (AC-6). Wie die Seite
aussieht, zeigt `wireframe.html`.

## Design

**Farben:** Jede feste Farbe in `base.html` wird zu einer Variable mit
ihrem heutigen Wert als hellem Wert. Dazu gehören Text, Hintergrund,
gedämpfter Text, Linien, Rahmen, Kastenflächen, Akzent, Gewinn, Verlust
und Fehlerfläche. Die dunklen Werte stehen im Intent. Für die übrigen
Rollen gelten Linien und Rahmen `#3a3f45`, starke und gestrichelte
Rahmen `#6b7178`, Kastenflächen `#1d2024` und Text auf dem Akzent
`#15171a` (Q1). Links behalten im hellen Theme `LinkText` und
`VisitedText` und sind im dunklen `#7aa7ff`. `color-scheme` steht im
hellen Theme auf `light`, im dunklen auf `dark`, damit Formularfelder
und Scrollbalken mitziehen.

Die dunklen Werte stehen zweimal: einmal unter der Media-Query, einmal
unter `[data-theme="dark"]`. CSS kann einen Block nicht für beide
Selektoren teilen, ohne dass die Media-Query auch die Wahl „Hell“
überdeckt. Ein Test prüft, dass beide Blöcke gleich sind.

**Wahl:** Der Schlüssel `orderbuch-theme` hat in `localStorage` die
Werte `light` oder `dark`. Bei System gibt es ihn nicht, und
`data-theme` fehlt dann auf `<html>`. Das Lesen und Schreiben steht in
`try`/`catch`; ein Browser, der nichts speichert, schaltet trotzdem um,
merkt sich aber nichts.

**Knopf:** `<button id="theme-toggle" class="theme">` mit dem Symbol ☀,
☾ oder ◐ steht rechts in der Navigation, die dafür eine Flex-Zeile wird.
`title` und `aria-label` des Knopfs nennen „Darstellung: …“. Daneben
steht dieselbe Beschriftung sichtbar, mit `aria-hidden`, damit ein
Screenreader sie nicht doppelt liest (Wireframe). Ohne gespeicherte Wahl
beginnt der Knopf bei System. Ein Klick geht Hell → Dunkel → System →
Hell, setzt `data-theme`, speichert und meldet `orderbuch:theme` (Q1).

**System folgen:** Die Variablen folgen dem System schon über die
Media-Query. `theme.js` hört zusätzlich auf
`matchMedia("(prefers-color-scheme: dark)")` und meldet einen Wechsel
nur bei der Wahl System, damit die Diagramme neu zeichnen.

**Diagramme:** `palette()` liest `--fg`, `--muted`, `--line`,
`--accent`, `--pos` und `--neg` über `getComputedStyle`. Daraus kommen:

- Achsenbeschriftung und Achsenlinie in `--muted`, Gitterlinien in
  `--line`;
- Legende und Ringbeschriftungen in `--fg`;
- der Kurs in `--accent`, Kauf und Gewinn in `--pos`, Verkauf und
  Verlust in `--neg`.

Bei `orderbuch:theme` ruft `redraw` `echarts.dispose` für jedes
Diagramm und zeichnet mit neuem `init`. Ein frisches Exemplar trägt
nichts vom alten Theme. Die Reihenfarben von Verlauf und Ringen und der
helle Tooltip bleiben wie in ECharts vorgegeben (Q1).

## Interfaces

Keine. Neu ist nur die statische Datei `/static/theme.js`, die derselbe
Mount ausliefert wie `charts.js`; `static/README.md` nennt sie als
eigenen Code des Orderbuchs.

## Program design

```text
base.html <head>
  script: theme = localStorage["orderbuch-theme"]
          if theme in {light, dark}: <html data-theme=theme>
  style:  :root { --bg ... }  @media dark { :root:not([data-theme=light]) {...} }
          :root[data-theme=dark] {...}
base.html <nav>
  button#theme-toggle.theme, span#theme-label.note[aria-hidden]
  script src=/static/theme.js  (Ende von body)

theme.js
  stored() -> "light" | "dark" | "system"
  keep(choice)            # system entfernt den Schlüssel
  apply(choice)           # setzt oder entfernt data-theme
  show(button, label, choice)
  click: choice = NEXT[choice]; keep; apply; show; dispatch "orderbuch:theme"
  matchMedia change: if choice == "system": dispatch "orderbuch:theme"

charts.js
  palette() -> {fg, muted, line, accent, pos, neg}
  render(): colours = palette(); historyChart(h, colours) ...
  on "orderbuch:theme": redraw() = dispose jedes .chart; render()
```

- **AC-1, AC-6:** Variablen und dunkle Blöcke in `base.html`;
  `tests/web/test_theme.py` liest sie und rechnet den Kontrast nach
  WCAG.
- **AC-2:** Klick in `theme.js`; Node-Test mit nachgebautem `document`.
- **AC-3:** Skript im Kopf vor `<style>`; Test auf Reihenfolge und auf
  das Setzen von `data-theme`.
- **AC-4:** `orderbuch:theme` → `redraw` → `render` mit `palette()`;
  Tests in `tests/web/test_charts_script.py`.
- **AC-5:** `matchMedia`-Ereignis in `theme.js`.

## Risks and triggers

- **Doppelte dunkle Werte:** Werden sie nur an einer Stelle geändert,
  weichen System und Wahl voneinander ab. Ein Test vergleicht beide
  Blöcke.
- **Browser von Hand:** Node-Tests mit nachgebauten Objekten prüfen
  nicht, wie ECharts 6.1.0 wirklich zeichnet, und auch nicht, ob die
  Seite hell aufblitzt. Das prüft der Produktinhaber im Browser.
- **Helle Seite:** Durch die Flex-Zeile kann sich die Navigation im
  hellen Theme leicht verschieben.
- Keine Trigger: keine Abhängigkeit, Schnittstelle, kein Schema und
  kein Sicherheitspfad; personenbezogene Daten behandelt das Item nicht.

## Decisions

- Dunkle Werte der weiteren Rollen wie unter Design, sichtbare
  Beschriftung neben dem Knopf mit `aria-hidden`, Beginn bei System ohne
  gespeicherte Wahl, Navigation als Flex-Zeile, Reihenfarben und Tooltip
  wie in ECharts vorgegeben.

(architect, 2026-12-18: Q1)

- Volles Profil auf demselben Branch des Increments, nachdem `synapse
  check` die Größe abgelehnt hat (Produktinhaber, 2026-12-18).
