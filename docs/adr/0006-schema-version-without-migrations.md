---
schema: synapse/v1
type: adr
id: '0006'
title: 'Schema version without migrations before the first release'
description: 'Die Datendatei trägt ihre Schema-Version in user_version; bis zum ersten Release ändert ein Item das Schema ohne Migration, hebt die Version und lässt die Anwendung ältere Dateien mit einer Meldung ablehnen.'
depends_on: ['0002']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-10T21:40:00+01:00'
sources:
- id: spec-ext-0004
  resource: docs/items/ext-0004-verkauf-mit-fifo-und-realisiertem-gewinn/spec.md
  title: Spec ext-0004
---

## Context

ext-0004 ändert zum ersten Mal ein bestehendes Schema: neue Werte in
CHECK-Bedingungen, die SQLite nicht ändern kann, ohne die Tabelle neu
aufzubauen. Spätere Items (Dividenden, Kursabruf, Import) ändern das
Schema wieder. Es gibt noch kein Release; die einzigen Datendateien sind
Test- und Entwicklungsdateien.

## Decision

We will treat the schema of the data file as follows until the first
release:

- `PRAGMA user_version` trägt die Schema-Version; `SCHEMA_VERSION` in
  `adapters/sqlite/database.py` ist die einzige Stelle, die sie nennt.
- Ein Item, das das Schema ändert, schreibt das neue Schema, hebt
  `SCHEMA_VERSION` um 1 und schreibt keine Migration.
- `open_database` legt in einer leeren Datei (`user_version` 0) das
  Schema an und lehnt jede andere Version als `SCHEMA_VERSION` ab;
  `orderbuch` beendet sich dann mit Exit 2 und sagt, dass die Datei ein
  älteres Format hat und neu anzulegen ist.
- Mit dem ersten Release ersetzt ein neues ADR diese Regel durch
  Migrationen ab der dann gültigen Version.

(architect, 2026-12-10)

## Consequences

- Jede Schemaänderung macht bestehende Dateien unbrauchbar; wer das
  Orderbuch schon nutzt, legt die Datei neu an.
- Eine falsche Datei geht nicht still kaputt, sondern wird beim Start
  abgelehnt.
- Ein Item mit Trigger `schema` nennt die neue Version in seiner Spec.

## Alternatives considered

- **Migrationen ab sofort:** sauber für Nutzer, aber Aufwand für Dateien,
  die es nur zum Testen gibt.
- **Keine Prüfung der Version:** weniger Code; eine alte Datei scheitert
  erst bei der ersten Schreiboperation mit einer Meldung von SQLite.
