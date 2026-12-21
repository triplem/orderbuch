---
schema: synapse/v1
type: adr
id: '0001'
title: 'Language and toolchain'
description: 'Das Orderbuch wird in Python 3.14 mit uv gebaut; ein Befehl, uv run poe check, führt alle Prüfungen der Baseline aus.'
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-08T17:56:37+01:00'
sources: []
---

## Context

Das persönliche Orderbuch läuft lokal, wird im Browser bedient und braucht
Bibliotheken für PDF-Text, Finanzmathematik und Diagramme. Der
Technologievorschlag vom 08.12.2026 hat Python, TypeScript und Java
verglichen; synapse braucht vor dem ersten Agent-Lauf eine Sprache, eine
Toolchain und einen Build-Befehl.

## Decision

We will build the project in Python 3.14 and manage it with uv.

- Die Version steht in `.python-version` (`3.14`) und in
  `pyproject.toml` (`requires-python = ">=3.14,<3.15"`).
- Mitwirkende installieren nur uv (ab 0.9). uv holt Python und alle
  Abhängigkeiten aus dem eingecheckten `uv.lock`.
- Der eine Build-Befehl ist `uv run poe check` (`checks.build` in
  `synapse.toml`). poethepoet ist eine Dev-Abhängigkeit; der Task
  `check` in `pyproject.toml` führt der Reihe nach aus: `uv lock --check`,
  die Prüfungen aus ADR-0002 und ADR-0003, den strengen Build der Doku
  mit Zensical (Task `docs`) und die Tests aus ADR-0004.
- Laufzeit-Stack: FastAPI mit uvicorn, Jinja2-Templates, HTMX, Apache
  ECharts, SQLite über die Standardbibliothek, pypdf, pyxirr. HTMX und
  ECharts liegen als statische Dateien im Repository, damit die Oberfläche
  offline funktioniert.

## Consequences

- Ein Start ist `uv sync && uv run orderbuch`; außer uv ist nichts zu
  installieren.
- `uv lock --check` lässt den Build scheitern, wenn `uv.lock` nicht zu
  `pyproject.toml` passt.
- Die Sandbox von synapse braucht `pypi.org` und
  `files.pythonhosted.org`.
- Eine neue Laufzeitbibliothek ist eine Abhängigkeit (Trigger
  `dependency`) und wird im Item begründet, das sie braucht.

## Alternatives considered

- **TypeScript auf Node:** gute Diagramm- und PDF-Bibliotheken, aber zwei
  Welten mit Build-Schritt für das Frontend.
- **Java mit Spring Boot:** PDFBox wie Portfolio Performance, aber JVM
  nötig und mehr Aufwand.
- **Python 3.15:** neuer, aber native Pakete wie pyxirr könnten noch keine
  Wheels haben. **Python 3.13:** endet früher, ohne Vorteil.
- **Kette direkt in synapse.toml oder nox:** die Kette ist lang und nicht
  einzeln aufrufbar; nox legt eigene Umgebungen an und doppelt sich mit uv.

## History

- 2026-12-16, ext-0012: pypdf statt pdfplumber für den Text der PDFs;
  pypdf ist reines Python ohne weitere Abhängigkeiten, pdfplumber brächte
  pdfminer.six, cryptography, Pillow und pypdfium2.
- 2026-12-21, ext-0025: Der Task `check` baut auch die Doku aus README
  und `docs/` mit Zensical im strengen Modus (Task `docs`), damit ein
  kaputter Link den Build scheitern lässt; die Seite geht auf GitHub
  Pages.
