---
schema: synapse/v1
type: spec
id: '0001'
title: 'Project baseline'
description: 'Die Baseline des Orderbuchs: Python 3.14 mit uv, Ports und Adapter, ruff, mypy und Code-Health-Prüfungen, Tests unter tests/ mit 80 % Coverage von Zeilen und Zweigen, alles durchgesetzt von uv run poe check.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-08T17:56:37+01:00'
sources:
- id: intent
  resource: docs/items/0001-project-baseline/intent.md
  title: Intent 0001
- id: tech-proposal
  resource: https://claude.ai/artifact/4FSbRBkXdAk69TFyENuZXq
  title: 'Technologievorschlag: Persönliches Orderbuch'
- id: product-intent
  resource: https://claude.ai/artifact/SDxX6ARvns1ipodZ2cSxx2
  title: 'Intent: Persönliches Orderbuch für ETFs und Aktien'
adrs: ['0001', '0002', '0003', '0004']
triggers: [dependency]
---

<!-- A spec describes its item as it was approved and is not kept current;
behaviour changed later lives in later items and in the ADRs
(docs/adr/README.md). -->

## Overview

Ein Befehl, `uv run poe check`, prüft Lockfile, Format, Lint, Typen,
Architekturregeln, Duplikate, toten Code und die Tests mit 80 % Coverage
von Zeilen und Zweigen. Auf einem frischen Klon mit uv endet er mit 0
(AC-1); jeder Verstoß lässt ihn mit einem Code ungleich 0 scheitern und
nennt die Stelle (AC-2). Die Regeln stehen in ADR-0001 bis ADR-0004.

## Design

Der Task `check` in `pyproject.toml` (poethepoet) ruft diese Tasks der
Reihe nach auf und bricht beim ersten Fehler ab:

| Task | Befehl | Setzt durch |
| --- | --- | --- |
| `lock` | `uv lock --check` | `uv.lock` passt zu `pyproject.toml` (ADR-0001) |
| `fmt` | `ruff format --check .` | Format (ADR-0003) |
| `lint` | `ruff check .` | Lint-Regeln und Komplexitätsgrenzen (ADR-0003) |
| `types` | `mypy --strict src tests` | Typen (ADR-0003) |
| `arch` | `lint-imports` | Schichten und Adapter-Unabhängigkeit (ADR-0002) |
| `dup` | `pylint --disable=all --enable=duplicate-code src` | keine Duplikate ab 8 Zeilen (ADR-0003) |
| `dead` | `vulture src vulture_allowlist.py --min-confidence 80` | kein toter Code (ADR-0003) |
| `test` | `pytest` mit `--cov=orderbuch --cov-branch --cov-fail-under=80` | Tests und Coverage (ADR-0004) |

Das Paket `src/orderbuch/` erhält die Schichten aus ADR-0002 als leere
Unterpakete mit je einem Modul, damit `lint-imports` seine Verträge prüfen
kann. Ein erster Test unter `tests/unit/` hält die Coverage-Prüfung über
der Schwelle.

## Interfaces

- `checks.build` in `synapse.toml`: `uv run poe check` (vorher die
  ruff-mypy-pytest-Kette von `synapse init`).
- `[tests] paths` in `synapse.toml`: `["tests/**"]`.
- `[sandbox] hosts` in `synapse.toml`: `pypi.org`,
  `files.pythonhosted.org`.
- Neue Konfigurationsdateien: `pyproject.toml` (Projekt,
  Dev-Abhängigkeiten, `[tool.poe.tasks]`, `[tool.ruff]`, `[tool.mypy]`,
  `[tool.importlinter]`, `[tool.pytest.ini_options]`, `[tool.coverage]`,
  `[tool.pylint]`), `uv.lock`, `.python-version`, `vulture_allowlist.py`.

## Program design

Kein fachlicher Code. Das Skelett:

```
src/orderbuch/__init__.py
src/orderbuch/domain/__init__.py
src/orderbuch/application/__init__.py
src/orderbuch/adapters/__init__.py
src/orderbuch/adapters/{web,sqlite,prices,pdf}/__init__.py
src/orderbuch/main.py          def main() -> None  (Einstieg "orderbuch")
tests/unit/test_skeleton.py
```

AC-1: `uv run poe check` → poe `check` → die acht Tasks oben → Exit 0.
AC-2: ein Verstoß, etwa ein Import von `orderbuch.adapters` in
`orderbuch.domain` → `lint-imports` meldet den gebrochenen Vertrag → Exit
ungleich 0.

## Risks and triggers

- **dependency:** neue Dev-Abhängigkeiten poethepoet, ruff, mypy,
  import-linter, pylint, vulture, pytest, pytest-cov; nötig für die
  Prüfungen der ADRs. Die Laufzeit-Abhängigkeiten aus ADR-0001 kommen erst
  mit den Items, die sie brauchen.
- **Laufzeit des Builds:** pylint ist langsam; bei wachsender Codebasis
  wird der Task `dup` auf `src` beschränkt, wie oben.
- **Python 3.14 und native Pakete:** fehlt einem Paket ein Wheel, schlägt
  `uv sync` fehl; dann wird die Version in einem neuen ADR geändert.
- **Make-or-buy offen:** der Technologievorschlag empfiehlt, vorher
  Portfolio Performance mit eigenen comdirect-Abrechnungen zu testen. Die
  Baseline gilt nur, wenn der Eigenbau feststeht.
- **Kursquelle offen:** EODHD oder yfinance entscheidet ein Spike im Item
  zum Kursabruf, nicht die Baseline.

## Decisions

- Sprache und Toolchain: Python 3.14 über uv, Build `uv run poe check`
  (ADR-0001). (architect, 2026-12-08)
- Architektur: Ports und Adapter, import-linter, pyxirr in `domain`
  erlaubt (ADR-0002). (architect, 2026-12-08)
- Code-Konventionen: ruff, mypy --strict, Grenzen für Komplexität,
  pylint-Duplikate, vulture (ADR-0003). (architect, 2026-12-08)
- Teststrategie: Unit, Integration, Web unter `tests/`, 80 % Coverage von
  Zeilen und Zweigen (ADR-0004). (architect, 2026-12-08)
- `uv lock --check` als erster Task des Builds. (architect, 2026-12-08)
- `pylint` und `vulture` prüfen nur `src`, nicht `tests`.
  (agent's choice, to confirm)
