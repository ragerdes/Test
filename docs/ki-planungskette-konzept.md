# Konzept: Durchgängige KI-Planungskette für die Tischlerei

**Angebot → 3D-Zeichnung → Produktion** – ein Auftrag fließt KI-gestützt und ohne
Medienbruch durch alle drei Stufen.

## 1. Ausgangslage im Repository

- `src/tischlerei/workflows/report.py` – Mistral-Workflows-Worker für den
  Wochenbericht (bekanntes Muster: Pydantic-Modelle + `@workflows.activity()` +
  `@workflows.workflow.define`).
- Branch `vibe/schriftfeld-5f1177` (PR #1) – Modul `tischlerei.zeichnung`:
  Zeichnungsrahmen nach DIN 6771-1 mit Schriftfeld nach ISO-7200 als DXF und SVG
  (reiner Python-DXF-Writer, keine externen Abhängigkeiten).

Beides ist der Ausgangspunkt: Workflows als Orchestrierung, Python-Geometrie für
Zeichnungen.

## 2. Zielbild

```
Kundenanfrage (Text / Skizze / Foto)
        │
        ▼
┌─────────────────┐   ┌──────────────────┐   ┌────────────────────┐
│ 1. ANGEBOT      │──▶│ 2. 3D-ZEICHNUNG  │──▶│ 3. PRODUKTION      │
│ Anforderungen   │   │ parametrisches   │   │ Stückliste /       │
│ extrahieren,    │   │ 3D-Modell, 2D-   │   │ Schnittliste, CNC- │
│ kalkulieren,    │   │ Ansichten mit   │   │ Daten, Fertigungs- │
│ Angebotsdokument│   │ Schriftfeld      │   │ zeichnungen        │
└─────────────────┘   └──────────────────┘   └────────────────────┘
        └──────────────────┴───────────────────┘
                    gemeinsames Auftragsobjekt
              (alle Artefakte versioniert pro Stufe)
```

## 3. Die drei Stufen im Detail

### Stufe 1 – Angebot

- **Input:** Kundenanfrage als Freitext (E-Mail, Chat, Upload).
- **KI-Aktivität:** LLM extrahiert strukturierte Anforderungen
  (Maße, Material, Stückzahl, Oberflächen, Sonderwünsche) in ein
  Pydantic-Modell `Anforderung`.
- **Kalkulation:** Materialverbrauch + Arbeitszeit + Maschinenzeit → Preis,
  als nachvollziehbare Positionen.
- **Output:** Angebotsdokument (Markdown/PDF) + maschinenlesbare
  Angebotsdaten, die Stufe 2 direkt weiterverwendet.
- **Mensch-in-the-Loop:** Angebot wird vor Versand freigegeben.

### Stufe 2 – 3D-Zeichnung

- **Parametrisches 3D-Modell** aus den Angebotsparametern
  (z. B. Korpusmöbel: Schrank, Regal, Tisch – Python mit CadQuery oder
  erweitertes eigenes Geometrie-Modul).
- **Ableitungen:** 2D-Ansichten (Grundriss, Front, Schnitt) mit dem
  vorhandenen Schriftfeld-Modul als **DXF + SVG**, 3D-Export **STEP/STL**,
  Web-Vorschau (Three.js).
- **Automatische Prüfungen:** Maß-/Kollisionscheck, Mindestabstände,
  Plattenstärken.

### Stufe 3 – Produktion

- **Stückliste / Schnittliste** direkt aus dem 3D-Modell (Platten, Kanten,
  Beschläge).
- **CNC-/Fräsdaten** (G-Code über Postprozessor) und Fertigungszeichnungen
  mit der Vorgangsnummer aus dem Angebot.
- **Rückkopplung:** Ist-Zeiten und Ist-Material aus der Werkstatt fließen in
  die Kalkulation der nächsten Angebote.

## 4. Gemeinsames Datenmodell

Alle Stufen arbeiten auf einem versionierten Auftragsobjekt (Pydantic, JSON):

```
Auftrag
 ├── Anforderung      (Stufe 1: LLM-Extrakt)
 ├── Angebot          (Positionen, Preis, Status: Entwurf/Freigegeben/Bestellt)
 ├── ModellParameter  (Stufe 2: alle Maße, typsicher Aufbau)
 ├── ZeichnungsSet    (DXF/SVG/STEP/STL + Zeichnungsnummer)
 └── ProduktionsDaten (Stückliste, Schnittliste, CNC-Dateien)
```

Jede Stufe persistiert ihre Artefakte unter der Auftragsnummer – damit ist der
Stand jeder Stufe jederzeit reproduzierbar (z. B. für den Wochenbericht).

## 5. Architektur & Stack

| Schicht        | Technologie                                             |
| -------------- | ------------------------------------------------------- |
| Orchestrierung | Mistral Workflows (wie `TischlereiReportWorkflow`): ein Hauptworkflow „planungskette" mit einer Activity/Sub-Workflow pro Stufe |
| KI/LLM         | Mistral-Modelle für Anforderungsextraktion, Textgenerierung, Plausibilitätsprüfungen |
| Datenmodell    | Pydantic v2 (JSON-serialisierbar, versioniert)          |
| 3D-Geometrie   | Python – CadQuery für Volumenmodelle, bestehendes `tischlerei.zeichnung` für 2D/DXF/SVG |
| Produktion     | Stücklisten-Generator + CNC-Postprozessor (G-Code)       |
| Frontend (später) | Web-App mit 3D-Viewer (Three.js), Angebots-PDF-Export |
| Laufzeit       | bestehender Dockerfile/uv-Worker (`worker.py`)           |

## 6. Roadmap

1. **Phase 1 – Angebots-Workflow (MVP):** Anfrage-Text → `Anforderung`
   (LLM) → Kalkulations-Activity → Angebots-Markdown. Erster lauffähiger
   End-to-End-Durchlauf einer Stufe.
2. **Phase 2 – 3D-Zeichnung:** parametrischer Korpus (Schrank/Regal/Tisch)
   → 2D-Ansichten mit Schriftfeld (DXF/SVG, Modul aus PR #1 mergen) →
   STEP/STL-Export.
3. **Phase 3 – Produktion:** Stückliste/Schnittliste aus dem Modell +
   CNC-Daten + Fertigungszeichnung mit Vorgangsnummer.
4. **Phase 4 – Web-Frontend:** Anfrage erfassen, 3D-Vorschau, Freigabe des
   Angebots, PDF-Download.
5. **Phase 5 – Lernschleife:** Ist-Daten aus der Produktion verbessern die
   Kalkulation.

## 7. Risiken & offene Fragen

- **Maßhaltigkeit der LLM-Extraktion:** immer mit Human-Freigabe; unklare Maße
  aktiv zurückfragen lassen.
- **CAD-Qualität:** DXF R12 ist bewusst minimal – für Produktion ggf. auf
  vollständigeres DXF oder STEP für 3D setzen.
- **Datenschutz:** Kundendaten nur in der eigenen Mistral-Instanz verarbeiten.
- **Toleranzen & Normen:** Passungen, Kantenband, Beschläge brauchen eine
  eigene Regelbasis (Material-/Maschinendatenbank).

## 8. Stand & nächste Schritte

- Dieses Konzept in PR reviewen.
- **Phase 1 ist in diesem Branch umgesetzt:** `tischlerei.workflows.angebot`
  (LLM-Extraktion der Anforderungen → regelbasierte Kalkulation → Angebotstext),
  plus Datenmodelle in `tischlerei.modelle` und Richtwerte in `tischlerei.kalkulation`.
- **Phase 2 ist in diesem Branch umgesetzt:** `tischlerei.workflows.zeichnung` +
  `tischlerei.modell3d` – parametrischer Korpus (Schrank/Regal) als STL (3D) und
  A3-Zeichnungsblatt mit Frontansicht/Grundriss/Seitenansicht + Schriftfeld als
  DXF/SVG (Modul `tischlerei.zeichnung` aus PR #1 übernommen). Demo:
  `PYTHONPATH=src python -m tischlerei.modell3d`.
- Danach Phase 3 starten: Stückliste/Schnittliste + CNC-Daten aus dem Modell.
