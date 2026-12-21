---
schema: synapse/v1
type: plan
id: 'ext-0025'
title: 'Doku als GitHub Pages'
description: 'Zwei Increments: erst baut uv run poe check die Doku streng mit Zensical, dann veröffentlicht pages.yml sie bei Push auf main auf GitHub Pages.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-21T22:36:12+01:00'
sources:
- id: spec
  resource: docs/items/ext-0025-doku-als-github-pages/spec.md
  title: Spec ext-0025
increments:
- id: INC-1
  title: Doku baut streng im lokalen Build
  covers: [AC-1, AC-2]
  lines: 220
  paths:
  - pyproject.toml
  - uv.lock
  - zensical.toml
  - .gitignore
  - docs/index.md
  - tests/unit/test_docs_site.py
- id: INC-2
  title: pages.yml veröffentlicht die Doku bei Push auf main
  covers: [AC-3, AC-4]
  lines: 180
  paths:
  - .github/workflows/pages.yml
  - tests/unit/test_ci_workflow.py
---

Zwei Increments nach Verhalten (architect, 2026-12-21): Der strenge
Build der Doku steht für sich und ist lokal prüfbar; die Veröffentlichung
braucht den Task `docs` aus INC-1 und kommt danach.

## Increments

### INC-1

**Tests zuerst** in `tests/unit/test_docs_site.py` (sie scheitern, weil
das Modul `zensical` nicht installiert ist, `zensical.toml` und
`docs/index.md` fehlen und `check` keinen Task `docs` hat):

- Eine Kopie von `README.md`, `zensical.toml` und `docs/` in
  `tmp_path` (`copytree` mit `symlinks=True`) baut mit
  `[sys.executable, "-m", "zensical", "build", "--strict"]` und Exitcode
  0; `site/index.html` enthält die erste Zeile Text des README, und zu
  jeder Datei `docs/<pfad>.md` gibt es `site/<pfad>/index.html`, zu
  `docs/index.md` die `site/index.html` (AC-1).
- Dieselbe Kopie mit dem Link `[kaputt](gibt-es-nicht.md)` in einer
  Datei unter `docs/` scheitert, und die Ausgabe nennt
  `gibt-es-nicht.md` (AC-2).
- `docs/index.md` ist ein Symlink mit Ziel `../README.md`.
- `pyproject.toml`, mit `tomllib` gelesen: Der Task `docs` ist
  `zensical build --strict`, und `check` enthält `docs` vor `test`.

**Code** nach der Spec:

- `uv add --dev zensical` (0.1.7, mit `uv.lock`); die Sandbox erreicht
  pypi.org.
- `zensical.toml` mit `site_name`, `[project.theme]` mit
  `language = "de"` und `font = false`.
- `docs/index.md` als relativer Symlink: `ln -s ../README.md docs/index.md`.
- In `pyproject.toml` der Task `docs` und `check` als
  `["lock", "fmt", "lint", "types", "arch", "dup", "dead", "docs", "test"]`.
- `site/` und `.cache/` in `.gitignore`.

**Prüfung:** `uv run poe check` scheitert am Commit der Tests und ist am
Tip grün. Von Hand: `uv run poe docs` und `site/index.html` im Browser,
Navigation und Suche; im Quelltext kein Verweis auf `fonts.googleapis.com`.

### INC-2

**Tests zuerst** in `tests/unit/test_ci_workflow.py` (sie scheitern,
weil `.github/workflows/pages.yml` fehlt). Die Helfer `_workflow`,
`_job`, `_steps`, `_step` und `_runs` nehmen die Datei als Argument, die
Vorgabe bleibt `ci.yml`; die vorhandenen Tests bleiben unverändert grün.

- Die Actions in `pages.yml` sind per 40-stelligem SHA mit
  `# vX.Y.Z` gepinnt und genau `actions/checkout`,
  `astral-sh/setup-uv`, `actions/upload-pages-artifact` und
  `actions/deploy-pages` (AC-4).
- Oben steht nur `contents: read`; `deploy` hat genau `pages: write`
  und `id-token: write`, `build` keine `permissions`, und die Datei
  enthält genau zwei `: write` (AC-4).
- `on` ist `push` mit `branches:` / `- main` und `workflow_dispatch`
  (AC-3).
- `deploy` hat `needs: build` und
  `if: github.ref == 'refs/heads/main'` (AC-3).
- `build` führt `uv sync --locked` und danach `uv run poe docs` aus, und
  `actions/upload-pages-artifact` hat genau `path: site` (AC-3).

**Code:** `.github/workflows/pages.yml` wörtlich wie im Program design
der Spec, mit den dort genannten SHAs; die Sandbox erreicht GitHub
nicht, die Pins werden nicht nachgeschlagen.

**Prüfung:** `uv run poe check` scheitert am Commit der Tests und ist am
Tip grün. Nach dem Merge, außerhalb der Sandbox: Der Produktinhaber
schaltet Pages mit der Quelle „GitHub Actions“ ein, pusht `main`, und
der Lauf von `pages.yml` veröffentlicht die Seite; ein Pull Request
startet `pages.yml` nicht.

## Risks

- **INC-1, Abhängigkeit:** `uv add` holt Zensical aus dem Netz der
  Sandbox; ist eine neuere Version als 0.1.7 erschienen, nimmt der Lauf
  sie, und `zensical.toml` muss im strengen Modus weiter bauen. Die
  Tests zeigen einen Bruch.
- **INC-1, Laufzeit:** Die beiden Builds im Test und der Task `docs`
  verlängern `check` um etwa 4 s.
- **INC-1, Symlink:** Ein Werkzeug, das Symlinks nicht folgt, sähe
  `docs/index.md` als Pfad; `ruff`, `mypy`, `vulture` und `pylint` lesen
  nur `src` und `tests` oder Python-Dateien.
- **INC-2, Pages ausgeschaltet:** Bis Pages eingeschaltet ist, scheitert
  der Job `deploy` nach dem Merge; `ci.yml` ist nicht betroffen.
- **INC-2, Security-Pfad:** `.github/workflows/pages.yml` fügt die
  Rolle security hinzu; die Rechte stehen nur am Job `deploy`.
