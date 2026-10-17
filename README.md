# Application Assistant

Der Application Assistant ist eine lokal betriebene Webanwendung zur
Verwaltung von Profilen, Stellenanzeigen, Matchings und Bewerbungsverläufen.
Die Kernanwendung läuft unabhängig von Dify und MinerU: Dify übernimmt
ausgewählte LLM-Workflows, MinerU dient als OCR- und Layout-Fallback für
schwierige PDFs.

## Hybrid Search

Das Requirement–Evidence-Matching kann zusätzlich semantische Kandidaten über
ChromaDB finden. PostgreSQL bleibt für Profildaten und Matching-Ergebnisse
zuständig; die Embeddings liegen separat im persistenten Volume `chroma-data`.

Details zu Konfiguration, Betrieb und Datenfluss stehen in
[`docs/chroma-hybrid-search.md`](docs/chroma-hybrid-search.md).

Für lokale Embeddings über Ollama werden im `.env` mindestens folgende Werte
benötigt:

```env
EMBEDDING_PROVIDER=openai_compatible
EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1
EMBEDDING_API_KEY=ollama
EMBEDDING_MODEL=bge-m3:latest
EMBEDDING_DIMENSION=1024
CHROMA_COLLECTION=profile-evidence
```

`host.docker.internal` ist erforderlich, wenn das Backend in Docker läuft und
Ollama auf dem Host ausgeführt wird. Ohne aktivierten Provider bleibt das
lexikalische Matching aktiv.

`CHROMA_COLLECTION` ist der Name der ChromaDB-Collection für Profilevidence.
Bei einem Wechsel des Embedding-Modells oder der Dimension sollte eine neue
Collection verwendet werden, zum Beispiel `profile-evidence-bge-m3`, damit
keine Embeddings mit inkompatiblen Dimensionen vermischt werden.

## Warum dieses Projekt entstanden ist

Ich habe diese Anwendung entwickelt, weil ich mich selbst auf zahlreiche Stellen bewerbe. Sie wird täglich im realen Bewerbungsprozess eingesetzt und kontinuierlich anhand praktischer Erfahrungen erweitert. Neue Funktionen entstehen aus konkreten Anforderungen während der Nutzung – beispielsweise die Browser-Bridge für den direkten Import von Stellenanzeigen oder die Verwaltung des Bewerbungsverlaufs inklusive Archivierung der tatsächlich versendeten Unterlagen.

## Funktionsumfang

- vollständiger Profil-Export und -Import als Markdown-Sicherung mit
  transaktionaler Wiederherstellung persönlicher Ressourcen

- zentrale, kompakte Profilverwaltung in der Verwaltungsoberfläche
- strukturiertes berufliches Zielprofil mit davon getrenntem Ziel-Fit
- Portfolio-Projekte als eigene, prüfbare Evidenzquelle inklusive Import aus
  `projects.js`
- kontrollierter CV-Import mit Konflikt- und Duplikatprüfung
- Jobimport per URL, PDF oder HTML/SingleFile
- Ein-Klick-Jobimport über ein Browser-Lesezeichen für komplexe Jobportale wie Indeed
- PDF-Reimport unter Beibehaltung von Job-ID und Bewerbungsdaten
- editierbare Job-Metadaten, persistente Jobliste und Jobarchivierung
- Änderungsverlauf einer Stellenanzeige über mehrere Importe hinweg
- regelbasierte und optional semantische Metadatenextraktion mit Fundstellen
- evidenzbasiertes, profilspezifisches Matching inklusive Senioritätsabgleich
- Bewerbungsstatus und bearbeitbarer Ereignisverlauf
- Archivierung tatsächlich versendeter Bewerbungs-PDFs
- getrennte Erfassung von Quellportal und Bewerbungsweg
- Dashboard mit Statusfiltern, Stichwortsuche und kontextbezogenen
  Aktionshinweisen (anstehende Gespräche sowie überfällige Bewerbungen)

## Ziel-Fit und Beschäftigungsarten

Der Ziel-Fit ist vom Qualifikations-Fit getrennt und bewertet nur die im
Profil gepflegten Zielpräferenzen. Beschäftigungsarten können mehrfach gewählt
werden. Wird `Befristete Anstellung` gewählt, ist zusätzlich eine
Mindestlaufzeit in Monaten erforderlich. Eine Stelle erfüllt dieses Kriterium,
wenn sie unbefristet ausgewiesen ist oder – bei erlaubter Befristung – die
Mindestlaufzeit erreicht.

Die Teilkriterien werden gewichtet: Tätigkeits-Fit 35, Beschäftigungsarten 30,
Seniorität 20, Zielort 15, Zielbranche 10, Arbeitsmodell 10 und Zielrolle 2
bis 10 (abhängig von ihrer Priorität). Nicht auswertbare Kriterien werden nicht
in den Nenner der Ziel-Fit-Berechnung aufgenommen.

Der aktuelle Arbeitsplan steht in der [Roadmap](docs/roadmap.md).

## CV-Recommender

Auf der Job-/Bewerbungsdetailseite steht unter „Lebenslauf-Vorlage generieren“
eine stellenbezogene CV-Erzeugung zur Verfügung. DE-/EN-Master-Profile werden
versioniert verwaltet und dienen als Kandidatenquelle. Der veröffentlichte
Dify-Workflow erzeugt die strukturierte Empfehlung; das Backend validiert die
Auswahl und rendert versioniertes CV-Markdown. Skills, Berufserfahrung,
Projekte, Ausbildung und Zertifikate sind vorausgewählt und abwählbar,
Referenzen optional. Aktivitäts-Bullets werden in der Verwaltung gepflegt.

## Datenschutz und Netzwerk

Die Anwendung ist für den privaten lokalen Betrieb vorgesehen. Sie besitzt
keine Benutzeranmeldung. `compose.yaml` bindet den Host-Port deshalb
ausschließlich an `127.0.0.1`; die Weboberflächen sind nicht aus dem LAN oder
Internet erreichbar.

Die lokale `.env`, Datenbanken, Bewerbungsunterlagen und Workflow-Sicherungen
werden nicht versioniert. Echte Lebensläufe oder andere personenbezogene
Dokumente gehören nicht in das Repository.

## Oberflächen

| Bereich | Adresse |
|---|---|
| Jobs und Bewerbungen (Hauptseite) | `http://localhost:8080/` |
| Zentralverwaltung und Jobimport | `http://localhost:8080/manage` |
| Jobdetails, Matching und Bewerbung | `http://localhost:8080/jobs/{job_id}` |
| Browser-Bridge für Ein-Klick-Jobimport | `http://localhost:8080/browser-import` |
| Profilverwaltung, Master-Profile und Jobimport | `http://localhost:8080/manage` |
| API-Dokumentation in Entwicklung | `http://localhost:8080/docs` |
| Dify | `http://localhost:8088/` |

## Voraussetzungen

- Docker Desktop
- vorhandene Dify-, PostgreSQL-, Redis- und MinerU-Dienste
- gemeinsames Docker-Netzwerk, standardmäßig `docker_default`
- veröffentlichte Dify-Workflows für die gewünschten KI-Funktionen

## Schnellstart

1. Konfiguration anlegen:

   ```powershell
   Copy-Item .env.example .env
   ```

2. In `.env` mindestens `DATABASE_URL` eintragen. Für lokale semantische
   Suche zusätzlich Ollama starten, ein Embedding-Modell laden und die
   `EMBEDDING_*`-Variablen wie oben konfigurieren. Für CV-Import, Matching und
   semantische Job-Metadaten zusätzlich die jeweiligen Dify-API-Schlüssel
   hinterlegen.

3. Backend bauen und starten:

   ```powershell
   cd D:\Projects\DataScience\Portfolio\ai-application-assistant\ai-application-assistant-ws
   docker compose up -d --build application-assistant-backend
   ```
   oder
   ```powershell
   docker compose up -d --force-recreate application-assistant-backend
   ```
   oder (--build: neues Image bauen, --force-recreate: Contrainer mit dem neuen Image ersatzen, --d im Hintergrund starten) 
   ```powershell
   docker compose up -d --build --force-recreate application-assistant-backend
   ```

4. Zustand prüfen:

   ```powershell
   docker compose ps
   Invoke-RestMethod http://localhost:8080/health
   .\scripts\check-local-readiness.ps1
   ```

Beim Containerstart werden ausstehende Alembic-Migrationen automatisch
ausgeführt.

## Präsentationsmodus

Für Vorführungen mit fiktiven Stellenanzeigen steht eine strikt getrennte
Demo-Umgebung auf `http://localhost:8081` bereit. Sie verwendet eine eigene
Datenbank und eigene persistente Volumes; ein Live-Import während der Demo
bleibt dadurch von den echten Daten getrennt. Einrichtung und Ablauf stehen in
[`docs/demo-mode.md`](docs/demo-mode.md).

## Review-Integration (Dify)

Optional kann die Anwendung sogenannte Review-Workflows an Dify auslagern
(z. B. Prüfung von extrahierten Job-Metadaten oder Matching-Qualitätschecks).
Die Review-Workflows sind optional und brechen Importe oder Matchingläufe
nicht ab; fehlerhafte oder fehlgeschlagene Reviews werden in der Review-
Historie protokolliert.

- Konfiguration: In der lokalen `.env` kann `REVIEW_WORKFLOWS` als JSON
   hinterlegt werden. Das Mapping verwendet Dify-App-API-Keys (als Literale
   `app-...`) als Schlüssel; die Workflows werden serverseitig per App-Key
   aufgerufen.
- Beispiel (vereinfachte Form):

   ```text
   REVIEW_WORKFLOWS='{"app-abc123": {"enabled": true, "api_key": "app-abc123"}}'
   ```

- Hinweis: `workflow_id` wird nicht mehr in der Payload erwartet; stattdessen
   wird der App-API-Key verwendet. Die Dify-Workflows erwarten das Feld
   `attempt` als String (nicht als Zahl).
- Nach dem Import/Aktualisierung der Workflows ist die Migration für die
   Review-Historie notwendig (enthält u. a. `review_runs` und `review_issues`).
   Beispiel:

   ```powershell
   docker compose exec application-assistant-backend alembic upgrade head
   ```

Weitere technische Details befinden sich in den Dokumenten unter `docs/`.

Die aktuelle Profilverwaltung pflegt angewandte Skills direkt an Erfahrung,
Ausbildung, Zertifikaten und Projekten. Eine separate manuelle Skill-Evidenz und
Änderungsgrund-Felder in den Editoren sind nicht mehr Bestandteil des Workflows.

## Bedienungsablauf

1. Profil in `Verwaltung > Profil` anlegen oder auswählen.
2. Stammdaten, Zielprofil und Arbeitspräferenzen manuell pflegen.
3. Unter `Praxis & Qualifikationen` Berufserfahrung, Ausbildung, Referenzen,
   Portfolio-Projekte und Zertifikate pflegen. Die angewandten Skills jeweils
   direkt am konkreten Eintrag aus der separaten Skillliste auswählen.
4. Die deutschen und englischen Master-Profile getrennt importieren und ihre
   Versionen bei Bedarf auswählen.
5. Stellenanzeige per URL, PDF oder HTML importieren.
6. Alternativ das Browser-Lesezeichen wie unter `Verwaltung > Stellen importieren > Browser-Import einrichten` erstellen und
   eine geöffnete Stellenanzeige mit einem Klick an die lokale Anwendung senden.
   Auch komplexe Seiten wie Indeed werden dabei automatisch in strukturierte
   Jobdaten umgewandelt.
7. Erkannte Metadaten kontrollieren und gegebenenfalls bearbeiten.
8. Matching für das gewünschte Profil ausführen.
9. Bewerbungsstatus, Kommunikationsweg und Verlauf pflegen.
10. Tatsächlich versendete Unterlagen am Bewerbungsdatensatz archivieren.
11. Offene Stellen und Bewerbungen auf der Hauptseite filtern oder durchsuchen.

Ein Import wird nur gespeichert, wenn ausreichend verwertbarer Inhalt
vorliegt. CV-Importe überschreiben das kanonische Profil niemals automatisch.

## Tests

Die reproduzierbare Testausführung erfolgt über das Test-Image:

```powershell
docker build --target test -t application-assistant-backend:test backend
docker run --rm application-assistant-backend:test
```

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Architektur und technischer Kontext](docs/architecture.md) | Systemgrenzen, Konfiguration und Datenhaltung |
| [Backend-API](docs/api.md) | aktuelle Endpunkte und Sicherheitsgrenzen |
| [Profilverwaltung](docs/profile-management.md) | Profilpflege und CV-Vorschläge |
| [Dify-Setup](docs/dify-setup.md) | lokaler Dify-Betrieb |
| [Dify-Workflows](workflow/dify/README.md) | Import und Veröffentlichung der DSLs |
| [MinerU-Setup](docs/mineru-setup.md) | OCR-Dienst lokal betreiben |
| [Betrieb und Readiness](docs/deployment.md) | Startprüfung und Diagnose |
| [Roadmap](docs/roadmap.md) | aktueller Arbeitsplan |
| [Lernprotokoll](docs/learning-journal.md) | knappe Entwicklungsnotizen |
| [Evaluation](docs/evaluation.md) | Referenzstellen und Qualitätsprüfung |
| [Historischer Entwicklungsplan](docs/historical-development-plan.md) | ursprüngliche Planungsgrundlage |

## Lizenz

Veröffentlicht unter der [MIT-Lizenz](LICENSE).
