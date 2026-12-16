---
schema: synapse/v1
type: adr
id: '0004'
title: 'Test strategy'
description: 'Unit-, Integrations- und Web-Tests unter tests/, ohne Netzzugriff; der Build scheitert unter 80 % Coverage von Zeilen und Zweigen.'
depends_on: ['0001', '0002']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-08T17:56:37+01:00'
sources: []
---

## Context

Rechenfehler bei FIFO oder XIRR sind das größte fachliche Risiko des
Orderbuchs; das PDF-Layout der comdirect kann sich ändern. synapse
verlangt test-first und braucht dafür die Pfade der Tests (ADR-0005 von
synapSDLC).

## Decision

We will keep all tests under `tests/` in three kinds:

| Art | Ort | Prüft |
| --- | --- | --- |
| Unit | `tests/unit/` | `domain` und `application` mit Fakes der Ports; erster Fall ist das Rechenbeispiel des Intents (zwei Käufe, FIFO-Verkauf) |
| Integration | `tests/integration/` | Adapter gegen echte Technik: SQLite in einer temporären Datei, der PDF-Parser mit erfundenen Belegen im Aufbau der Bank, die ein PDF-Schreiber unter `tests/` erzeugt, Kursquellen mit aufgezeichneten Antworten |
| Web | `tests/web/` | Seiten und Formulare über den TestClient von FastAPI |

- Tests greifen nie ins Netz.
- `[tests] paths` in `synapse.toml` ist `["tests/**"]`.
- pytest mit pytest-cov misst Zeilen und Zweige (`--cov-branch`) über
  `src/orderbuch`; der Task `test` scheitert unter 80 %
  (`--cov-fail-under=80`).

## Consequences

- Das erste Commit eines Increments ändert nur `tests/**` und lässt den
  Build scheitern.
- Echte Belege kommen nicht ins Repository, auch nicht anonymisiert:
  Schwärzen übersieht leicht Metadaten oder eine Stelle mit Name, IBAN
  oder Depotnummer.
- Ein Adapter für eine externe API braucht aufgezeichnete Antworten.

## Alternatives considered

- **80 % nur Zeilen:** einfacher, übersieht aber nicht genommene Zweige in
  der FIFO- und Grenzfall-Logik.
- **Zusätzlich 95 % für domain:** gezielter, braucht aber einen zweiten
  Lauf oder ein Prüfskript im Build.

## History

- 2026-12-16, ext-0012: erfundene statt anonymisierter Belege für den
  PDF-Parser; echte Belege bleiben außerhalb des Repositorys.
