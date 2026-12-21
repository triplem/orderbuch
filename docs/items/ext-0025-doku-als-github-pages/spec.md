---
schema: synapse/v1
type: spec
id: 'ext-0025'
title: 'Doku als GitHub Pages'
description: 'Zensical kommt in die Gruppe dev, zensical.toml und der Symlink docs/index.md → ../README.md machen README und docs/ zur Seite, der poe-Task docs baut sie streng als Teil von check, und .github/workflows/pages.yml veröffentlicht sie bei Push auf main.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-21T11:48:54+01:00'
sources:
- id: intent
  resource: docs/items/ext-0025-doku-als-github-pages/intent.md
  title: Intent ext-0025
- id: zensical
  resource: https://zensical.org/docs/
  title: Dokumentation von Zensical
- id: pages-actions
  resource: https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages
  title: GitHub Pages mit eigenem Workflow
adrs: ['0001']
triggers: [dependency, security-path]
---

## Overview

Zensical 0.1.7 kommt als Dev-Abhängigkeit in `pyproject.toml` und
`uv.lock`. `zensical.toml` im Wurzelverzeichnis nennt Titel und Sprache;
Quelle ist `docs/` (Vorgabe von Zensical), Ziel `site/`. Die Startseite
`docs/index.md` ist ein Symlink auf `../README.md`. Der neue poe-Task
`docs` führt `zensical build --strict` aus und steht im Task `check`
(AC-1); der strenge Modus bricht bei einem Link auf eine fehlende Seite
ab und nennt ihn (AC-2). Der neue Workflow `.github/workflows/pages.yml`
baut bei Push auf `main` und auf Knopfdruck mit `uv sync --locked` und
`uv run poe docs`, lädt `site/` als Pages-Artefakt hoch und
veröffentlicht es in einem zweiten Job, der allein `pages: write` und
`id-token: write` hat (AC-3, AC-4). ADR-0001 nimmt den Task `docs` in
die Liste der Prüfungen von `check` auf.

## Design

**Werkzeug.** Verglichen am 2026-12-21 an einer Kopie von README und
`docs/` (69 Markdown-Dateien):

| Weg | `uv.lock` | Ergebnis |
|---|---|---|
| Material for MkDocs 9.8.3 | +298 Zeilen, 29 Pakete | baut streng ohne Befund; meldet Lebensende am 5. Mai 2027 |
| Zensical 0.1.7 | +89 Zeilen, 11 Pakete | baut streng ohne Befund, 69 Seiten, `lang="de"` |
| Jekyll 3.10 (GitHub) | keine | `{% if %}` ohne `endif` in der Spec von ext-0009 bricht den Build ab |

Gewählt ist Zensical (Produktinhaber, 2026-12-21).

**Abhängigkeitsgruppe.** Zensical kommt in die Gruppe `dev`, die
`uv sync --locked` im Job `check` von `ci.yml` schon installiert; so
bleibt `ci.yml` unverändert (Produktinhaber, 2026-12-21). `pages.yml`
installiert damit auch die übrigen Dev-Werkzeuge.

**Konfiguration.** `zensical.toml`, das eigene Format von Zensical
(Produktinhaber, 2026-12-21). Getestet mit genau diesem Inhalt:

```toml
[project]
site_name = "Orderbuch"

[project.theme]
language = "de"
font = false
```

`language` direkt unter `[project]` lehnt der strenge Modus als
unbekannten Schlüssel ab. `docs_dir` (`docs`) und `site_dir` (`site`)
bleiben auf der Vorgabe.

`font = false` lässt die Schriften von Google Fonts weg, die das Theme
sonst von `fonts.googleapis.com` und `fonts.gstatic.com` lädt; jeder
Besucher der Seite schickte dorthin seine Adresse. Ohne den Schlüssel
lädt die gebaute Seite nichts von außen, sie verlinkt nur nach außen.

(agent's choice, to confirm: Q3)

**Startseite.** `docs/index.md` ist ein relativer Symlink auf
`../README.md` (Produktinhaber, 2026-12-21). Zensical folgt ihm; der
Inhalt des README steht in `site/index.html`. Das README hat heute nur
Links nach außen; ein späterer relativer Link muss auch von `docs/` aus
stimmen, was der strenge Build prüft.

**Front Matter.** Intents, Specs und Pläne beginnen mit dem YAML-Kopf
von synapse. Zensical liest ihn als Metadaten und zeigt ihn nicht; der
Schlüssel `title` gibt der Seite ihren Titel.

**Gebaute Dateien.** `zensical build` schreibt `site/` und einen Cache
`.cache/` ins Wurzelverzeichnis; beide kommen in `.gitignore`.

**Ausführung.** `pages.yml` läuft bei `push` auf `main` und bei
`workflow_dispatch`, ohne Pfadfilter; der Build dauert etwa 2 s
(Produktinhaber, 2026-12-21). Der Job `deploy` läuft nur bei
`github.ref == 'refs/heads/main'`, damit ein manueller Lauf auf einem
anderen Branch nichts veröffentlicht. `concurrency` mit der Gruppe
`pages` und `cancel-in-progress: false` lässt einen begonnenen Deploy
zu Ende laufen.

`actions/configure-pages` fehlt: Die Seite braucht keine Basis-URL aus
den Einstellungen, weil Zensical relative Links schreibt.

(agent's choice, to confirm: Q1)

## Interfaces

- **poe-Task** `docs = "zensical build --strict"`; `check` wird
  `["lock", "fmt", "lint", "types", "arch", "dup", "dead", "docs", "test"]`.
- **Datei** `zensical.toml` wie oben.
- **Workflow** `.github/workflows/pages.yml` wie unter Program design.
- Keine Schnittstelle unter `src/` und kein Schema ändert sich.

## Program design

**AC-1, AC-2: `tests/unit/test_docs_site.py`.** Ein Helfer kopiert
`README.md`, `zensical.toml` und `docs/` nach `tmp_path` (`copytree`
mit `symlinks=True`) und führt dort
`[sys.executable, "-m", "zensical", "build", "--strict"]` mit
`cwd=tmp_path` aus.

- AC-1: Exitcode 0; `site/index.html` enthält die erste Zeile Text des
  README; zu jeder Datei `docs/<pfad>.md` gibt es
  `site/<pfad>/index.html`, zu `docs/index.md` die `site/index.html`.
- AC-2: Eine Datei unter `docs/` in der Kopie bekommt den Link
  `[kaputt](gibt-es-nicht.md)`; Exitcode ungleich 0, und die Ausgabe
  nennt `gibt-es-nicht.md`.
- `docs/index.md` ist ein Symlink mit Ziel `../README.md`.
- Der Task `check` in `pyproject.toml` (mit `tomllib` gelesen) enthält
  `docs`, und `docs` ist `zensical build --strict`.

(agent's choice, to confirm: Q2)

**AC-3, AC-4: `.github/workflows/pages.yml`**, in der flachen Form von
`ci.yml` (ein Schlüssel je Zeile, keine Anker, kein Flow-Stil):

```yaml
name: Pages

on:
  push:
    branches:
      - main
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
      - run: uv sync --locked
      - run: uv run poe docs
      - uses: actions/upload-pages-artifact@184611a949513b20f61dfa428290541c8711cfdf # v5.0.1
        with:
          path: site

  deploy:
    needs: build
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    permissions:
      pages: write
      id-token: write
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@368f82528645a54fb793d4d04e342629a3f51346 # v5.0.1
```

Die SHAs sind am 2026-12-21 über die GitHub-API zu den Tags
nachgeschlagen; die Sandbox eines Laufs erreicht GitHub nicht.

**Test: `tests/unit/test_ci_workflow.py`.** Die Helfer `_workflow`,
`_job`, `_steps`, `_step` und `_runs` nehmen die Datei als Argument,
Vorgabe bleibt `ci.yml`. Neue Tests für `pages.yml`:

- `_pinned_actions` der Datei ist `{"actions/checkout",
  "astral-sh/setup-uv", "actions/upload-pages-artifact",
  "actions/deploy-pages"}`.
- Oben steht nur `contents: read`. `deploy` hat genau `pages: write` und
  `id-token: write`, `build` keine `permissions`, und die Datei enthält
  genau zwei `: write`.
- `on` ist `push` mit `branches: - main` und `workflow_dispatch`.
- `deploy` hat `needs: build` und
  `if: github.ref == 'refs/heads/main'`.
- `build` führt `uv sync --locked` und danach `uv run poe docs` aus, und
  `upload-pages-artifact` hat genau `path: site`.

Dependabot für `github-actions` liest das ganze Verzeichnis
`.github/workflows` und erfasst `pages.yml` ohne Änderung an
`dependabot.yml`.

## Risks and triggers

- **Neue Abhängigkeit** (Trigger `dependency`): `zensical` mit zehn
  Paketen darunter, als Dev-Abhängigkeit mit Hashes in `uv.lock`. Sie
  wird gebraucht, weil kein Werkzeug im Repository Markdown zu einer
  Seite baut.
- **Junge Version:** Zensical steht bei 0.1.7, Optionen und Schlüssel
  können sich ändern. Der strenge Build im Task `check` zeigt einen
  Bruch sofort; Updates kommen von Hand (Out of scope des Intents).
- **Security-Pfade** (Trigger `security-path`): `pyproject.toml`,
  `uv.lock` und `.github/workflows/pages.yml`. Der Workflow erhält
  Schreibrechte für Pages und ein OIDC-Token nur im Job `deploy`, der
  keinen Code des Repositorys ausführt.
- **Öffentlicher Inhalt:** Alles unter `docs/` und das README stehen
  schon im öffentlichen Repository; die Seite veröffentlicht nichts
  Neues. Die Beispieldaten in `../orderbuch-samples` liegen außerhalb.
- **Pages ausgeschaltet:** Bis der Produktinhaber Pages mit der Quelle
  „GitHub Actions“ einschaltet, scheitert der Job `deploy`. Der Job
  `check` von `ci.yml` ist davon nicht betroffen.
- **Laufzeit von check:** Der Task `docs` und der Test bauen die Seite
  je einmal, zusammen etwa 3 s.

## Decisions

- Zensical statt Material for MkDocs oder Jekyll, Gruppe `dev`,
  `zensical.toml`, Startseite als Symlink, Auslöser Push auf `main` und
  manuell (Produktinhaber, 2026-12-21).
- Der Build der Doku gehört zu `uv run poe check` (Produktinhaber,
  2026-12-21); ADR-0001 nimmt den Task `docs` in seine Liste auf.
- Ein eigener Workflow `pages.yml` statt eines Jobs in `ci.yml`
  (Produktinhaber, 2026-12-20).
