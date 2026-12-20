---
schema: synapse/v1
type: intent
id: 'ext-0021'
title: 'CI mit Build, gitleaks und Trivy'
description: 'Ein GitHub-Actions-Workflow führt bei Push und Pull Request den Build aus, sucht mit gitleaks Geheimnisse in der ganzen Historie und mit Trivy Lücken, Geheimnisse und Fehlkonfiguration, lädt die Funde von Trivy als SARIF hoch und läuft wöchentlich; alle Actions sind auf SHAs gepinnt, und Dependabot hält sie aktuell.'
profile: small
created: '2026-12-20T11:43:54+01:00'
blast_radius: {files: 3, directories: 3, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-20T11:43:54+01:00'
sources:
- id: request-2026-12-19
  resource: Wunsch des Produktinhabers am 2026-12-19 nach GitHub Actions mit Trivy und gitleaks
  title: CI mit Sicherheitsprüfungen
paths:
- .github/workflows/ci.yml
- .github/dependabot.yml
- tests/unit/test_ci_workflow.py
---

## Goal

Sobald das Repository auf GitHub liegt, prüft jeder Push und jeder Pull
Request den Build mit allen Checks, sucht Geheimnisse in der ganzen
Historie und Lücken in den Abhängigkeiten. Die Funde von Trivy stehen im
Reiter „Security → Code scanning“. Ein wöchentlicher Lauf meldet neue
Lücken auch ohne Änderung, und Dependabot schlägt neue Versionen der
Actions vor; die Versionen der Programme gitleaks und Trivy bleiben
fest, bis sie jemand von Hand ändert.

## Value

Das Repository soll öffentlich auf GitHub liegen, in einem persönlichen
Konto (Produktinhaber, 2026-12-19). Vorher soll es eine
Sicherheitsgrundlage haben: kein Geheimnis in der Historie, keine
bekannte schwere Lücke in `uv.lock`, und ein Build, der nicht nur lokal
über synapse läuft. Ein einmaliger Lauf von gitleaks am 2026-12-19 fand
nichts; die CI hält das fest.

## Acceptance criteria

Die Kriterien AC-1 bis AC-4 und AC-6 zeigen sich erst auf GitHub. Vor dem
Push prüft sie der Test aus AC-5 an der Konfiguration.

**AC-1** Given ein Push auf einen beliebigen Branch oder ein Pull
Request, when der Workflow läuft, then führt der Job `check` mit dem
Python aus `.python-version` `uv run poe check` aus, und der Lauf
scheitert, wenn der Build scheitert.

**AC-2** Given ein Commit irgendwo in der Historie enthält ein
Geheimnis, when der Job `gitleaks` läuft, then durchsucht er die ganze
Historie, scheitert und nennt im Log Datei und Commit, ohne das
Geheimnis zu zeigen.

**AC-3** Given `uv.lock` nennt ein Paket mit einer bekannten Lücke HIGH
oder CRITICAL, für die es einen Fix gibt, oder das Repository enthält ein
Geheimnis oder eine Fehlkonfiguration dieser Schwere, when der Job
`trivy` läuft, then scheitert er, und die Funde erscheinen als SARIF in
„Security → Code scanning“, auch wenn er scheitert.

**AC-4** Given es ist Montag, 06:00 UTC, when der Zeitplan auslöst, then
laufen `gitleaks` und `trivy` auf `main`; `check` läuft dabei nicht.

**AC-5** Given die Dateien unter `.github/`, when der Build läuft, then
prüft `tests/unit/test_ci_workflow.py`:

- jede Action ist auf einen vollen Commit-SHA mit der Version als
  Kommentar gepinnt;
- der Workflow hat oben nur `contents: read`, und allein der Job `trivy`
  bekommt zusätzlich `security-events: write`;
- die Auslöser, Befehle und Einstellungen aus AC-1 bis AC-4 und AC-6
  stehen in der Konfiguration.

**AC-6** Given `.github/dependabot.yml`, when Dependabot wöchentlich
läuft, then schlägt es neue Versionen der Actions des Workflows als Pull
Request vor.

## Out of scope

- Der Push und der erste Lauf auf GitHub; beide prüft der Produktinhaber
  nach dem Push.
- Dependabot für `uv.lock`; Lücken dort meldet Trivy.
- Branch-Schutz und Regeln des Repositorys auf GitHub.
- SARIF von gitleaks und weitere Scanner wie CodeQL.

## Blast radius

- **Dateien** (3 in 3 Verzeichnissen): `.github/workflows/ci.yml`,
  `.github/dependabot.yml` und `tests/unit/test_ci_workflow.py`.
- **Schnittstellen und Schemata:** keine. Der Code der Anwendung
  bleibt unverändert.
- **Sicherheitspfad:** `.github/**` ist CI-Konfiguration, die außerhalb
  der Sandbox läuft; der Merge braucht dafür die Rolle `security`.
- **Komplexität:** low, etwa 200 Zeilen mit Test.

## Approach

Ein Workflow `ci.yml` mit drei Jobs auf `ubuntu-24.04`; oben steht
`permissions: contents: read`. Auslöser sind `push`, `pull_request` und
`schedule` mit `cron: '0 6 * * 1'`.

- **`check`:** Er läuft nicht beim Zeitplan
  (`if: github.event_name != 'schedule'`). Schritte: `actions/checkout`,
  `astral-sh/setup-uv` mit `enable-cache: true`, dann `uv sync --locked`
  und `uv run poe check`. uv liest die Python-Version aus
  `.python-version`.
- **`gitleaks`:** Checkout mit `fetch-depth: 0`. Dann lädt `curl -fsSL`
  `gitleaks_8.30.1_linux_x64.tar.gz` aus den Releases von
  `gitleaks/gitleaks` herunter, `sha256sum -c` prüft die Datei gegen die
  feste Prüfsumme der Tabelle, und
  `gitleaks git --redact --verbose --exit-code 1 .` durchsucht bei jedem
  Lauf die ganze Historie. So braucht der Job keine fremde Action und
  kein Token.

  Zuerst war `gitleaks/gitleaks-action` v3.0.0 vorgesehen. Ihr Code
  zeigt aber: Bei Push und Pull Request prüft sie nur die neuen Commits,
  bei einem Push ohne Commit-Liste gar nichts. Sie lädt ohne Prüfsumme
  gitleaks 8.24.3 und steht unter einer eigenen Lizenz. Darum läuft
  gitleaks wieder als Binärdatei. Die Version von gitleaks aktualisiert
  der Produktinhaber von Hand, wie die Version von Trivy
  (Produktinhaber, 2026-12-20).
- **`trivy`:** Er bekommt `permissions: contents: read, security-events:
  write`.
  - `aquasecurity/trivy-action` läuft mit `scan-type: fs`,
    `scanners: vuln,secret,misconfig`, `severity: HIGH,CRITICAL`,
    `ignore-unfixed: true`, `exit-code: '1'`, `format: sarif`,
    `output: trivy.sarif`, `limit-severities-for-sarif: true` und
    `version: v0.77.0`.
  - Danach lädt `github/codeql-action/upload-sarif` die Datei mit
    `if: always()` hoch.
- **`dependabot.yml`:** `version: 2`, ein Eintrag mit
  `package-ecosystem: github-actions`, `directory: /` und
  `schedule.interval: weekly`.

Die Sandbox der Läufe erreicht GitHub nicht, darum stehen Pins und
Prüfsumme hier. Jede Version ist mindestens zwei Wochen alt und wurde am
2026-12-20 mit `git ls-remote` und der Release-Seite nachgeschlagen:

| Action oder Programm | Version | Commit-SHA oder SHA-256 |
|---|---|---|
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `astral-sh/setup-uv` | v10.4.2 | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| `aquasecurity/trivy-action` | v0.36.0 | `ed142fd0673e97e23eac54620cfb913e5ce36c25` |
| `github/codeql-action/upload-sarif` | v4.39.5 | `915412ff23e8b7659517e607487dbeae018f2934` |
| `gitleaks_8.30.1_linux_x64.tar.gz` | 8.30.1 | SHA-256 `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` |

Der Test liest beide Dateien als Text und prüft sie mit regulären
Ausdrücken. Ein YAML-Parser wäre eine neue Abhängigkeit, mit Stubs für
mypy, und damit eine Änderung an `pyproject.toml` und `uv.lock`. Darum
hält der Workflow eine einfache Form ein: ein Schlüssel pro Zeile, keine
Anker und keine Flussschreibweise.

(architect, 2026-12-20: Q1)

Bekannte Fallen beim ersten Lauf auf GitHub:

- Trivy kann die erfundenen Schlüssel der Tests melden, die
  `synapse:allow-secret` tragen. Dann folgt eine `.trivyignore` als
  eigene Änderung.
- Hat `uv.lock` schon eine schwere Lücke, scheitert der erste Lauf.
  Das ist gewollt.

## Steps

1. **Test zuerst:** `tests/unit/test_ci_workflow.py` prüft die Punkte aus
   AC-5 und die Einstellungen von AC-1 bis AC-4 und AC-6 gegen
   `.github/workflows/ci.yml` und `.github/dependabot.yml`. Er scheitert,
   weil beide Dateien fehlen.
2. `.github/workflows/ci.yml` mit den drei Jobs, den Pins und der
   Prüfsumme aus der Tabelle.
3. `.github/dependabot.yml` für `github-actions`.
4. `uv run poe check` ist am Tip grün. Nach dem Push sieht der
   Produktinhaber den ersten Lauf auf GitHub und den Reiter Code
   scanning an.
