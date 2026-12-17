---
schema: synapse/v1
type: intent
id: 'ext-0014'
title: 'README: Orderbuch starten und bedienen'
description: 'Eine README.md im Wurzelverzeichnis sagt, wie man das Orderbuch startet, welche Optionen es hat, wo Datendatei und EODHD-Schlüssel liegen, was die Seiten können und wie man entwickelt.'
profile: small
created: '2026-12-17T22:35:40+01:00'
blast_radius: {files: 1, directories: 1, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-17T22:35:40+01:00'
sources:
- id: request-2026-12-17
  resource: Bitte des Produktinhabers am 2026-12-17, das Orderbuch zu dokumentieren und zu sagen, wie man es startet
  title: Dokumentation
test_first: 'exempt (nur Dokumentation, kein Verhalten)'
paths:
- README.md
---

## Goal

Wer das Repository öffnet, liest in `README.md`, wie man das Orderbuch
startet und beendet, welche Optionen es hat, wo die Datendatei und der
Schlüssel für EODHD liegen, was Depot, Positionsseite, Auswertung,
Kursabruf und Import können und wie man die Prüfungen ausführt.

## Value

Bisher gibt es keine README; wie man startet, steht nur im Code von
`main.py` und in ADR-0001. Der Produktinhaber fragte am 2026-12-17, wie
man das Orderbuch startet, und wünschte eine Dokumentation
(Produktinhaber, 2026-12-17).

## Acceptance criteria

**AC-1** Given ein frischer Klon, when ich `README.md` lese, then finde
ich die Befehle `uv sync` und `uv run orderbuch`, die Adresse
`http://127.0.0.1:8000` und wie ich den Server beende.

**AC-2** Given `README.md`, when ich die Optionen suche, then nennt sie
`--data`, `--port` und `--eodhd-key` mit ihren Vorgaben, so wie
`main.py` sie setzt, und wie man den Schlüssel mit Rechten 600 anlegt.

**AC-3** Given `README.md`, when ich wissen will, was das Orderbuch kann,
then beschreibt sie Depot, Kauf erfassen, Positionsseite, Auswertung,
Kursabruf und PDF-Import in je wenigen Sätzen, und den Umgang mit einer
Datendatei älteren Formats.

**AC-4** Given `README.md`, when ich entwickeln will, then nennt sie
`uv run poe check`, den Aufbau nach ADR-0002, `docs/items/`,
`docs/adr/`, `CLAUDE.md` und dass Tests nie ins Netz greifen.

## Out of scope

- Englische Fassung, Screenshots, Installationspaket.
- Eine Beschreibung des CSV-Imports; sie kommt mit Item G.

## Blast radius

- **Dateien:** nur `README.md` im Wurzelverzeichnis, neu.
- **Schnittstellen und Schemata:** keine.
- **Komplexität:** low.

`README.md` ist Markdown im Wurzelverzeichnis und kommt deshalb mit
diesem Planungsbranch; das Increment ist von test-first ausgenommen,
weil es kein Verhalten hat.

## Approach

Die Angaben stammen aus dem Code am Stand von `main` nach ext-0013:
`main.py` (Optionen, Vorgaben, Meldung zur älteren Datendatei),
`templates/base.html` (Navigation), ADR-0001, ADR-0002, ADR-0004,
ADR-0006 und ADR-0008. Die README nennt keinen Schlüssel und keine
persönlichen Angaben.

## Steps

1. `README.md` schreiben und gegen `main.py` und die Seiten prüfen.
