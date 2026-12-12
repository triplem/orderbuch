---
schema: synapse/v1
type: adr
id: '0007'
title: 'Browser libraries as files under static'
description: 'Bibliotheken für den Browser liegen als unveränderte, minifizierte Datei einer festen Version unter adapters/web/static/, mit Version, Lizenz und Quelle in static/README.md; kein CDN und kein Build mit npm.'
depends_on: ['0001', '0002']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-12T12:00:00+01:00'
sources:
- id: spec-ext-0002
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/spec.md
  title: Spec ext-0002
- id: spec-ext-0008
  resource: docs/items/ext-0008-auswertung-mit-verlauf-und-grafiken/spec.md
  title: Spec ext-0008
---

## Context

ext-0002 hat `htmx.min.js` als Datei unter `adapters/web/static/`
übernommen; das stand nur in seiner Spec. ext-0008 bringt mit Apache
ECharts eine zweite Bibliothek für den Browser. Das Orderbuch läuft nur
auf 127.0.0.1 und soll ohne Internet funktionieren; das Projekt hat
keinen Build mit Node.

## Decision

We will bundle libraries for the browser as follows:

- Eine Bibliothek liegt als unveränderte, minifizierte Datei einer festen
  Version unter `src/orderbuch/adapters/web/static/`, so wie sie das
  Projekt veröffentlicht.
- `static/README.md` nennt je Datei Bibliothek, Version, Lizenz, Quelle
  und die SHA-256-Prüfsumme.
- Keine Seite lädt Skripte, Stile oder Schriften von außerhalb von
  127.0.0.1; kein CDN, kein npm, kein Bundler.
- Eine neue Bibliothek oder eine neue Version ist eine Änderung mit dem
  Trigger `dependency`.
- Eigenes JavaScript bleibt klein und liegt als eigene Datei unter
  `static/`, nicht inline.

(architect, 2026-12-12)

## Consequences

- Die Anwendung funktioniert ohne Internet; der Test prüft, dass keine
  Seite eine Adresse außerhalb von 127.0.0.1 einbindet.
- Ein Update ist ein Austausch der Datei und der Zeile in
  `static/README.md`; die Prüfsumme zeigt, dass die Datei unverändert
  ist.
- Das Repository wächst um die Größe der Dateien, bei ECharts um etwa
  1 MB.

## Alternatives considered

- **CDN:** keine Datei im Repository, aber die Seiten brauchen Internet
  und laden fremden Code bei jedem Aufruf.
- **npm mit Bundler:** kleinere Dateien und eigene Builds, aber eine
  zweite Werkzeugkette neben Python.
