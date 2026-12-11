---
schema: synapse/v1
type: adr
id: '0003'
title: 'Code conventions'
description: 'ruff formatiert und lintet, mypy prüft strikt, Grenzen für Komplexität, Duplikate und toten Code lassen den Build scheitern.'
depends_on: ['0001']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-08T17:56:37+01:00'
sources: []
---

## Context

Agenten schreiben einen Großteil des Codes. Der Build soll den schlimmsten
Verfall abfangen: uneinheitliches Format, fehlende Typen, zu komplexe
Funktionen, kopierten und toten Code.

## Decision

We will run these checks as tasks of `uv run poe check`; any finding
fails the build:

| Task | Werkzeug | Einstellung |
| --- | --- | --- |
| `fmt` | `ruff format --check .` | Zeilenlänge 100 |
| `lint` | `ruff check .` | Regelsätze E, W, F, I, B, UP, SIM, N, RUF, PT, S, DTZ, PL, C90 |
| `types` | `mypy --strict` | über `src` und `tests` |
| (in `lint`) | ruff C901, PLR0912, PLR0915, PLR0913 | zyklomatische Komplexität ≤ 10, Verzweigungen ≤ 12, Anweisungen ≤ 50, Argumente ≤ 6 je Funktion |
| `dup` | `pylint --disable=all --enable=duplicate-code` | ab 8 gleichen Zeilen |
| `dead` | `vulture` | min-confidence 80, Allowlist für Einstiegspunkte wie FastAPI-Routen |

Unter `tests/` sind `assert` (S101) und Magic Numbers (PLR2004) erlaubt.

**Sprache der Namen:** Bezeichner im Code, Namen und Werte von Enums,
in der Datendatei gespeicherte Werte, Pfade und Parameter der
HTTP-Routen, Dateinamen (auch von Templates und Tests), ids im HTML und
Spaltennamen sind englisch; Texte, die Nutzer lesen (Beschriftungen, Meldungen), sind
deutsch.

## Consequences

- Die Einstellungen stehen in `pyproject.toml`; eine Lockerung ist eine
  Änderung dieses ADR.
- Ein `# noqa` oder `# type: ignore` nennt die Regel und braucht eine
  Begründung in der Zeile.

## Alternatives considered

- **Ohne pylint:** eine Abhängigkeit weniger, aber kopierter Code bliebe
  unerkannt.
- **Strengere Grenzen** (Komplexität ≤ 8, 30 Anweisungen, 5 Argumente,
  Duplikate ab 6 Zeilen): mehr Reibung ohne erkennbaren Gewinn für ein
  kleines Projekt.
- **black, isort, flake8:** ruff deckt sie in einem Werkzeug ab.

## History

- 2026-12-10, ext-0003: Regel „Sprache der Namen“ ergänzt; Routen und
  Templates aus ext-0002 werden in ext-0003 umbenannt.
- 2026-12-10, ext-0004: Regel nennt auch Werte von Enums, gespeicherte
  Werte und Parameter der Routen.
