import mistralai.workflows as workflows
from pydantic import BaseModel

from tischlerei import modell3d
from tischlerei.modelle import Angebot


class ZeichnungInput(BaseModel):
    angebot: Angebot
    ausgabe_pfad: str = "artefakte"


@workflows.activity()
async def pruefe_anforderung(angebot: Angebot) -> list[str]:
    """Plausibilitäts-Check der Maße; liefert Warnungen/Annahmen für den Entwurf."""
    _, warnungen = modell3d.parameter_aus_anforderung(angebot.anforderung)
    return warnungen


@workflows.activity()
async def exportiere_artefakte(angebot: Angebot, ausgabe_pfad: str) -> dict:
    """Erzeugt STL (3D) + DXF/SVG (2D-Zeichnung mit Schriftfeld) zum Angebot."""
    return modell3d.exportiere(
        anforderung=angebot.anforderung,
        angebotsnummer=angebot.angebotsnummer,
        kunde=angebot.kunde,
        ausgabe_pfad=ausgabe_pfad,
    )


@workflows.workflow.define(
    name="tischlerei-zeichnung",
    workflow_display_name="Tischlerei 3D-Zeichnung",
    workflow_description="Erzeugt aus einem Angebot ein parametrisches 3D-Modell (STL) und eine 2D-Zeichnung mit Schriftfeld (DXF/SVG).",
)
class ZeichnungsWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, input: ZeichnungInput) -> dict:
        warnungen = await pruefe_anforderung(input.angebot)
        artefakte = await exportiere_artefakte(input.angebot, input.ausgabe_pfad)
        return {
            "angebotsnummer": input.angebot.angebotsnummer,
            "warnungen": warnungen,
            **artefakte,
        }
