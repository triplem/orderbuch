---
schema: synapse/v1
type: adr
id: '0002'
title: 'Architecture'
description: 'Ports und Adapter in vier Schichten domain, application, adapters und main; import-linter lässt den Build bei einer Abhängigkeit gegen die Richtung scheitern.'
depends_on: ['0001']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-08T17:56:37+01:00'
sources: []
---

## Context

Die Rechenregeln des Orderbuchs (FIFO, Gewinne, Verlauf, XIRR) müssen
korrekt und ohne Datenbank testbar sein. Kursquelle und PDF-Layout der
comdirect können sich ändern und sollen austauschbar bleiben.

## Decision

We will structure the package `src/orderbuch/` as ports and adapters in
four layers:

| Schicht | Inhalt | Darf importieren |
| --- | --- | --- |
| `orderbuch.domain` | Entitäten, FIFO, Gewinne, Verlauf, XIRR; deklariert die Ports (z. B. Repositories, Kursquelle, Dokumentleser, Uhr) | Standardbibliothek, `pyxirr` |
| `orderbuch.application` | Anwendungsfälle wie Kauf erfassen, Kurs abrufen, Import bestätigen | `domain`, Standardbibliothek |
| `orderbuch.adapters.web`, `.sqlite`, `.prices`, `.pdf` | je eine Technik hinter einem Port | `application`, `domain`, ihre Technik |
| `orderbuch.main` | verdrahtet Adapter und Ports, startet den Server | alles |

- Die Adapter importieren einander nicht.
- `lint-imports` (import-linter, Task `arch`) prüft diese Regeln mit
  Verträgen in `pyproject.toml`: einen Schichtenvertrag, einen
  Unabhängigkeitsvertrag für die Adapter und einen Verbotsvertrag, der
  `domain` und `application` Technik wie `fastapi`, `sqlite3`,
  `pypdf` und HTTP-Clients verbietet.
- Abgeleitete Werte (FIFO-Zuordnung, Gewinne, Verlauf) werden nie
  gespeichert, sondern bei jeder Anzeige aus den Rohdaten berechnet.
- Der Server lauscht nur auf 127.0.0.1.

## Consequences

- Die Domäne wird mit Fakes der Ports getestet (ADR-0004).
- Eine neue Technik bekommt einen eigenen Adapter und einen Port in
  `domain`.
- Eine Korrektur einer alten Order hält alle Kennzahlen konsistent, weil
  nichts Abgeleitetes gespeichert ist.

## Alternatives considered

- **XIRR selbst schreiben:** hielte `domain` frei von Fremdbibliotheken;
  pyxirr ist reine Mathematik ohne I/O und erspart eigenen Numerik-Code.
- **Ohne application-Schicht:** schlanker, aber `domain` hielte dann auch
  Ablaufsteuerung.
- **Klassische Schichten mit Datenbankzugriff im Kern:** die Rechenregeln
  wären nur mit Datenbank testbar.

## History

- 2026-12-16, ext-0012: Beispiel im Verbotsvertrag nennt pypdf statt
  pdfplumber (ADR-0001).
