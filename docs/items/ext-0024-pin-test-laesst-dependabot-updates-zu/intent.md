---
schema: synapse/v1
type: intent
id: 'ext-0024'
title: 'Pin-Test lässt Dependabot-Updates zu'
description: 'Der Test der CI-Konfiguration prüft bei den Actions nur noch Form und Namen des Pins statt fester SHAs und Versionen, damit Pull Requests von Dependabot nicht an ihm scheitern.'
profile: small
created: '2026-12-20T16:19:42+01:00'
blast_radius: {files: 1, directories: 1, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-20T16:19:42+01:00'
sources:
- id: dependabot-pr-1
  resource: https://github.com/triplem/orderbuch/pull/1
  title: Bump github/codeql-action/upload-sarif from 4.39.5 to 4.39.7
test_first: 'exempt (nur ein Test der CI-Konfiguration ändert sich; das Programm und der Workflow bleiben gleich)'
paths:
- tests/unit/test_ci_workflow.py
---

## Goal

Ein Pull Request von Dependabot, der eine Action auf einen neuen SHA mit
neuer Version hebt, besteht den Build, solange der Pin die vorgeschriebene
Form hat. Der Test hält weiter fest, welche Actions der Workflow nutzt
und dass jede auf einen vollen SHA mit Version gepinnt ist.

## Value

Der erste Pull Request von Dependabot nach dem Push, #1 mit
`github/codeql-action/upload-sarif` 4.39.5 → 4.39.7, scheiterte am Job
`check`. Ursache ist
`test_every_action_is_pinned_to_a_full_commit_sha_with_its_version_as_comment`
in `tests/unit/test_ci_workflow.py`: Er vergleicht die Pins mit festen
SHAs und Versionen (`PINS`). So scheitert jedes Update, das AC-6 von
ext-0021 gerade vorschlagen soll. Der Produktinhaber will nur die Form
prüfen, ohne Wartezeit für Dependabot (Produktinhaber, 2026-12-20).

## Acceptance criteria

**AC-1** Given der Workflow, wie er auf `main` steht, when der Build
läuft, then besteht der Test der Pins: Jede Zeile `uses:` hat einen
40-stelligen SHA und den Kommentar `# vX.Y.Z`, und die Menge der Actions
ist genau `actions/checkout`, `astral-sh/setup-uv`,
`aquasecurity/trivy-action` und `github/codeql-action/upload-sarif`.

**AC-2** Given der Text des Workflows, in dem eine Action auf einen
anderen 40-stelligen SHA und eine andere Version gehoben ist, so wie
Dependabot es tut, when der Test die Pins prüft, then besteht er.

**AC-3** Given der Text des Workflows, in dem eine Action auf einen Tag
wie `@v4` statt auf einen SHA zeigt, ein SHA kürzer als 40 Zeichen ist,
der Versionskommentar fehlt oder eine weitere Action hinzukommt, when der
Test die Pins prüft, then scheitert er.

## Out of scope

- Eine Wartezeit (`cooldown`) für Dependabot.
- Die festen Werte von gitleaks (Version, Adresse, SHA-256) und Trivy
  (`version: v0.77.0`) im Test; beide ändert der Produktinhaber von Hand,
  und der Test bleibt dafür streng.
- Der Workflow selbst und `dependabot.yml`.

## Blast radius

- **Dateien** (1 in 1 Verzeichnis): `tests/unit/test_ci_workflow.py`.
- **Schnittstellen und Schemata:** keine.
- **Komplexität:** low, etwa 40 Zeilen.

## Approach

**Fehlerklasse:** Ein Test der CI-Konfiguration hält einen Wert fest,
den Dependabot ändern soll. Die Suche
`git grep -nE "[0-9a-f]{40}" -- tests/` findet alle Stellen. Das sind
die vier SHAs in `PINS` von `tests/unit/test_ci_workflow.py`; die
SHA-256 von gitleaks ist 64 Zeichen lang und bleibt absichtlich fest.

**Änderung:**
- `PINS` wird zu `ACTIONS`, einer Menge der vier Namen.
- Die Prüfung der Zeilen `uses:` wandert in eine Funktion
  `_pinned_actions(text) -> set[str]`. Sie verlangt für jede Zeile die
  vorhandene Form `@<40 hex> # vX.Y.Z` und gibt die Namen zurück.
- Der vorhandene Test vergleicht `_pinned_actions(...)` mit `ACTIONS`
  (AC-1).
- Ein neuer Test hebt im Text des Workflows einen Pin auf einen anderen
  SHA und eine andere Version und erwartet denselben Befund (AC-2).
- Parametrisierte Fälle prüfen Tag statt SHA, kurzen SHA, fehlenden
  Kommentar und eine zusätzliche Action; jeder scheitert (AC-3).

**Test-first:** Diese Änderung trägt keinen neuen Code des Programms,
der Build ist auf `main` schon grün. Darum gilt `test_first: exempt`
für genau diese Datei. Die Commits nennen `Fixes: ext-0021 INC-1`.

## Steps

1. `tests/unit/test_ci_workflow.py` wie unter Approach umbauen; die
   Commits tragen `Fixes: ext-0021 INC-1`.
2. `uv run poe check` ist am Tip grün.
3. Nach dem Merge und dem Push: in PR #1 mit dem Kommentar
   `@dependabot rebase` den Lauf neu starten; der Job `check` ist grün.
