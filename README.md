# Test

Tischlerei-Tooling auf Python-Basis (Mistral Workflows Worker).

- Wochenbericht über offene Aufträge: `src/tischlerei/workflows/report.py`
- Angebots-Workflow (Phase 1: LLM-Extraktion + Kalkulation): `src/tischlerei/workflows/angebot.py`
- Zeichnungs-Workflow (Phase 2: parametrischer Korpus → STL + DXF/SVG mit Schriftfeld): `src/tischlerei/workflows/zeichnung.py`, Geometrie in `src/tischlerei/modell3d.py`
- Zeichnungsrahmen/Schriftfeld (DIN 6771 / ISO 7200, aus PR #1): `src/tischlerei/zeichnung/`
- Konzept der durchgängigen KI-Planungskette (Angebot → 3D-Zeichnung → Produktion): [docs/ki-planungskette-konzept.md](docs/ki-planungskette-konzept.md)

## Zeichnung lokal erzeugen (Demo)

```bash
PYTHONPATH=src python -m tischlerei.modell3d --breite 2400 --hoehe 2600 --tiefe 600 --tueren 3 --ausgabe artefakte/DEMO
```

## Start

```bash
uv sync
python worker.py
```
