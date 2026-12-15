---
schema: synapse/v1
type: adr
id: '0008'
title: 'Outbound calls and secrets'
description: 'Verbindungen nach außen baut nur ein Adapter unter adapters/prices/ auf, und nur auf eine Aktion der Person hin; Geheimnisse liegen in Dateien außerhalb des Repositorys und erscheinen nie in Datendatei, Log, Meldung oder Seite; Tests machen keine echten Netzaufrufe.'
depends_on: ['0002', '0004']
generated:
  by: agent/claude-code:claude-opus-5-5
  at: '2026-12-15T21:15:00+01:00'
sources:
- id: intent-ext-0011
  resource: docs/items/ext-0011-kurse-bei-eodhd-abrufen/intent.md
  title: Intent ext-0011
---

## Context

Bis ext-0010 spricht das Orderbuch nur mit 127.0.0.1 und seiner
Datendatei (ADR-0007). ext-0011 ruft zum ersten Mal einen Dienst im
Internet auf, EODHD, und braucht dafür einen Schlüssel. Weitere Quellen
können folgen. Der Schlüssel ist ein Geheimnis des Anlegers; die
synapse-Läufe laden `.env` in ihre Sandbox, und das Repository ist
öffentlich teilbar.

## Decision

We will handle outbound calls and secrets as follows:

- Nur ein Adapter unter `src/orderbuch/adapters/prices/` baut
  Verbindungen nach außen auf; Domäne und Anwendung sehen nur einen
  Port (ADR-0002), und die Weboberfläche lädt weiter nichts von außen
  (ADR-0007).
- Eine Verbindung nach außen entsteht nur auf eine Aktion der Person
  hin, etwa eine Schaltfläche; nie beim Start, nie zeitgesteuert.
- Ein Geheimnis liegt in einer eigenen Datei außerhalb des
  Repositorys, standardmäßig unter `~/.config/orderbuch/`; eine Option
  der Kommandozeile ändert den Pfad. Nie in `.env`, das die Läufe laden.
- Ein Geheimnis erscheint nie in der Datendatei, im Log, in einer
  Meldung, einer Ausnahme oder einer Seite; eine Adresse mit dem
  Schlüssel wird nie ausgegeben.
- Tests machen keine echten Netzaufrufe: Domäne und Anwendung testen
  mit einem Fake des Ports, der Adapter mit einem HTTP-Server auf
  127.0.0.1. Deshalb braucht `[sandbox] hosts` keinen Eintrag für eine
  Kursquelle.
- Der Adapter nutzt `urllib.request` der Standardbibliothek, mit einem
  Timeout je Anfrage; eine HTTP-Bibliothek als Laufzeit-Abhängigkeit
  braucht eine eigene Entscheidung.

(Produktinhaber, 2026-12-15)

## Consequences

- Ohne Schlüsseldatei funktioniert das Orderbuch wie bisher; nur der
  Abruf ist gesperrt.
- Ein Fehler des Dienstes erreicht die Person als Meldung ohne
  Schlüssel; der Adapter übersetzt ihn in eine Ausnahme des Ports.
- Ob die echte API so antwortet wie der Fake, zeigt nur ein Abruf von
  Hand; der Build prüft es nicht.

## Alternatives considered

- **Umgebungsvariable:** kein Dateipfad nötig, aber bei jedem Start zu
  setzen und für andere Prozesse leichter sichtbar.
- **Schlüssel in der Datendatei:** eine Datei weniger, aber jede Kopie
  der Datendatei trüge das Geheimnis mit.
- **httpx als Laufzeit-Abhängigkeit:** bequemere API, aber eine neue
  Abhängigkeit für zwei GET-Anfragen.
