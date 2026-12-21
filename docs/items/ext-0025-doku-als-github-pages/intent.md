---
schema: synapse/v1
type: intent
id: 'ext-0025'
title: 'Doku als GitHub Pages'
description: 'README und docs/ werden mit Zensical zu einer Website mit Navigation und Suche gebaut; der lokale Build prüft sie streng, und ein eigener Workflow veröffentlicht sie bei jedem Push auf main auf GitHub Pages.'
profile: full
created: '2026-12-21T11:44:17+01:00'
blast_radius: {files: 7, directories: 4, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-21T11:44:17+01:00'
sources:
- id: request-2026-12-20
  resource: Wunsch des Produktinhabers am 2026-12-20, den CI-Job zu erweitern, um aus den Docs GitHub Pages zu erzeugen
  title: Doku als GitHub Pages
---

## Goal

README und alles unter `docs/` (ADRs und Items mit Intent, Spec und
Plan) sind als Website auf GitHub Pages lesbar, mit Navigation und
Suche. Die Seite wird bei jedem Push auf `main` neu gebaut und
veröffentlicht, und ein kaputter Link fällt schon im lokalen Build auf.

## Value

Der Produktinhaber und jeder Leser des öffentlichen Repositorys lesen
die Entscheidungen und Items als zusammenhängende Seite, statt sich im
Repository durch Verzeichnisse zu klicken (Produktinhaber, 2026-12-20).
Weil der Build die Doku streng prüft, bleiben Links zwischen ADRs und
Items heil.

Entschieden mit dem Produktinhaber am 2026-12-20/21:

- Werkzeug ist Zensical, der Nachfolger von Material for MkDocs. Das
  meldet selbst sein Lebensende am 5. Mai 2027; Zensical liest dieselbe
  Konfiguration und braucht in `uv.lock` 89 statt 298 Zeilen.
- Jekyll, der eingebaute Weg von GitHub Pages, scheidet aus: Jekyll 3.10
  wertet `{{ }}` und `{% %}` als Liquid aus, und drei Specs (ext-0009,
  ext-0017, ext-0020) zitieren Jinja-Vorlagen; der Build bräche ab oder
  ließe Text weg.
- Der Doku-Build ist Teil von `uv run poe check`.
- Die Veröffentlichung steht in einem eigenen Workflow, damit die
  Rechte `pages: write` und `id-token: write` nicht im Workflow der
  Pull Requests stehen.

## Acceptance criteria

**AC-1** Given das Repository auf einem Stand mit README und `docs/`,
when `uv run poe check` läuft, then baut es die Doku mit Zensical im
strengen Modus ohne Fehler; die gebaute Seite hat das README als
Startseite und je Markdown-Datei unter `docs/` eine Seite.

**AC-2** Given eine Markdown-Datei unter `docs/` verlinkt eine Seite,
die es nicht gibt, when `uv run poe check` läuft, then scheitert es und
nennt den kaputten Link.

**AC-3** Given ein Push auf `main`, when der Workflow
`.github/workflows/pages.yml` läuft, then baut er die Seite mit den in
`uv.lock` gesperrten Abhängigkeiten und veröffentlicht sie auf GitHub
Pages; ein Push auf einen anderen Branch und ein Pull Request
veröffentlichen nichts.

**AC-4** Given der Workflow `pages.yml`, when der Test der
CI-Konfiguration läuft, then ist jede Action darin per 40-stelligem SHA
mit Kommentar `# vX.Y.Z` gepinnt, die oberste Ebene gibt nur
`contents: read`, und nur der Job, der veröffentlicht, hat
`pages: write` und `id-token: write`.

## Out of scope

- Eine eigene Domain.
- Anpassungen am Aussehen über Sprache und Titel hinaus.
- Eine eigene Übersichtsseite der Items oder ADRs; die Navigation kommt
  aus den Verzeichnissen.
- Mehrere Versionen der Doku.
- Dependabot für die Python-Abhängigkeiten; Zensical wird von Hand
  aktualisiert.
- GitHub Pages in den Einstellungen des Repositorys einschalten (Quelle
  „GitHub Actions“): Das macht der Produktinhaber einmal von Hand.

## Blast radius

Das Item berührt etwa sieben Dateien in vier Verzeichnissen:

- im Wurzelverzeichnis `pyproject.toml` (Gruppe `docs`, poe-Task
  `docs`), `uv.lock`, die Konfiguration von Zensical und `.gitignore`
  für das gebaute Verzeichnis;
- `docs/index.md`, die Startseite aus dem README;
- `.github/workflows/pages.yml`;
- einen Test unter `tests/unit/`.

`pyproject.toml`, `uv.lock` und `.github/workflows/**` sind
Security-Pfade. Keine Schnittstelle und kein Schema ändern sich, und
kein Modul unter `src/` hängt davon ab; die Komplexität ist niedrig.

Gemessen am 2026-12-21: `uv add --group docs zensical` fügt `uv.lock`
89 Zeilen hinzu (zensical 0.1.7). Mit vier Verzeichnissen liegt das Item
über der Grenze des kleinen Profils von drei, darum das volle Profil
(Produktinhaber, 2026-12-21).
