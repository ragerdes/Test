# Test

Tischlerei-Tooling auf Python-Basis (Mistral Workflows Worker).

- Wochenbericht über offene Aufträge: `src/tischlerei/workflows/report.py`
- Angebots-Workflow (Phase 1: LLM-Extraktion + Kalkulation): `src/tischlerei/workflows/angebot.py`
- Konzept der durchgängigen KI-Planungskette (Angebot → 3D-Zeichnung → Produktion): [docs/ki-planungskette-konzept.md](docs/ki-planungskette-konzept.md)

## Start

```bash
uv sync
python worker.py
```
