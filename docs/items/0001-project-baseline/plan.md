---
schema: synapse/v1
type: plan
id: '0001'
title: 'Project baseline'
description: 'Ein Increment legt das Python-Skelett nach ADR-0002 an und macht uv run poe check zum vollständigen Build mit allen Prüfungen der ADRs 0001 bis 0004.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-08T18:12:00+01:00'
sources:
- id: spec
  resource: docs/items/0001-project-baseline/spec.md
  title: Spec 0001
increments:
- id: INC-1
  title: Skelett mit vollständigem Build
  covers: [AC-1, AC-2]
  lines: 1200
  paths:
  - tests/unit/test_skeleton.py
  - pyproject.toml
  - uv.lock
  - .python-version
  - vulture_allowlist.py
  - .gitignore
  - src/orderbuch/**
---

## Increments

### INC-1

**Skelett mit vollständigem Build** (AC-1, AC-2). Ein Verhalten: Der
Build setzt die Regeln der ADRs durch. Deshalb ist es ein einziges
Increment (architect, 2026-12-08).

**Test zuerst.** Das erste Commit enthält nur `tests/unit/test_skeleton.py`.
Der Test importiert `orderbuch.main` und ruft `main()` auf; er erwartet,
dass `main()` ohne Fehler zurückkehrt. Der Build `uv run poe check`
scheitert an diesem Commit, weil es weder `pyproject.toml` noch poethepoet
noch das Paket `orderbuch` gibt.

**Code.**

- `.python-version` mit `3.14`.
- `pyproject.toml`:
  - Projekt `orderbuch`, `requires-python = ">=3.14,<3.15"`, Einstieg
    `orderbuch = "orderbuch.main:main"`, Paket unter `src/`; noch keine
    Laufzeit-Abhängigkeiten.
  - Dev-Abhängigkeiten: poethepoet, ruff, mypy, import-linter, pylint,
    vulture, pytest, pytest-cov.
  - `[tool.poe.tasks]`: `lock`, `fmt`, `lint`, `types`, `arch`, `dup`,
    `dead`, `test` und `check` als Folge dieser acht, wie in der Design-Tabelle
    der Spec; `dup` und `dead` prüfen `src` und `tests`, wie unter Decisions
    der Spec entschieden.
  - `[tool.ruff]`: Zeilenlänge 100, `target-version = "py314"`, Regelsätze
    und Grenzen aus ADR-0003, `per-file-ignores` für `tests/**` (S101,
    PLR2004).
  - `[tool.mypy]`: `strict = true`, `files = ["src", "tests"]`.
  - `[tool.importlinter]`: Schichtenvertrag `main` → `adapters` →
    `application` → `domain`; Unabhängigkeitsvertrag für
    `adapters.web`, `.sqlite`, `.prices`, `.pdf`; Verbotsvertrag für
    `domain` und `application` gegen `fastapi`, `starlette`, `sqlite3`,
    `pdfplumber`, `httpx`, `requests`, `urllib`.
  - `[tool.pytest.ini_options]` mit `--cov=orderbuch --cov-branch
    --cov-fail-under=80`; `[tool.pylint]` mit `min-similarity-lines = 8`.
- `uv.lock`, erzeugt mit `uv lock`.
- `src/orderbuch/` mit `__init__.py`, `main.py` (`def main() -> None`,
  noch ohne Server), `domain/`, `application/`, `adapters/` und
  `adapters/{web,sqlite,prices,pdf}/`, je mit `__init__.py`.
- `vulture_allowlist.py` für Einstiegspunkte wie `main`.
- `.gitignore` für `.venv/`, `__pycache__/`, `.mypy_cache/`,
  `.ruff_cache/`, `.pytest_cache/`, `.coverage`.

**Verifikation.**

- `uv run poe check` scheitert am Test-Commit und endet an der Spitze mit 0
  (AC-1).
- Von Hand (AC-2): `import orderbuch.adapters` in
  `src/orderbuch/domain/__init__.py` einfügen, `uv run poe check` ausführen:
  `lint-imports` scheitert und nennt den Vertrag; danach die Zeile
  wieder entfernen. Ebenso eine unformatierte Zeile für `fmt`.
- `synapse check` auf `synapse/0001-inc-1`.

## Risks

1. **Python 3.14 in der Sandbox:** fehlt uv oder lässt sich Python 3.14
   nicht laden, scheitert der Build schon am Start. Vorher
   `synapse doctor` ausführen; die Hosts `pypi.org` und
   `files.pythonhosted.org` stehen in `synapse.toml`. uv lädt Python selbst
   von `github.com` herunter, wenn es fehlt; dieser Host steht nicht in der
   Liste.
2. **import-linter auf leeren Paketen:** Verträge über Pakete ohne Importe
   sind erfüllt, beweisen aber wenig. AC-2 wird deshalb von Hand mit einem
   verbotenen Import belegt.
3. **Größe:** `uv.lock` ist generiert und macht den Großteil der 1200
   Zeilen aus; zieht ein Werkzeug viele Pakete, meldet `plan-drift` einen
   Befund, der dann zu begründen ist, nicht zu teilen.
