import os
from datetime import date
from uuid import uuid4

import mistralai.workflows as workflows
from pydantic import BaseModel

from tischlerei import kalkulation
from tischlerei.modelle import Angebot, AngebotsPosition, Anforderung, Kundenanfrage

SYSTEM_ANFORDERUNG = (
    "Du bist Kalkulations-Assistent einer Tischlerei. Extrahiere aus der Kundenanfrage "
    "die strukturierten Anforderungen. Alle Maße in mm. Material und Bauart erkennen "
    "(z. B. Schrank, Regal, Tisch). Bei unklaren oder fehlenden Angaben fülle "
    "'rueckfragen' mit konkreten Rückfragen an den Kunden. Antworte ausschließlich "
    "im vorgegebenen JSON-Schema."
)

SYSTEM_ANGEBOTSTEXT = (
    "Du formulierst Angebote einer Tischlerei. Schreibe einen höflichen, klaren "
    "Angebotstext in Markdown: kurze Einleitung, Auflistung der Positionen mit "
    "Preisen, Gesamtpreis, Hinweis auf offene Rückfragen und einen Gültigkeitszeitraum "
    "von 30 Tagen. Keine erfundenen Rabatte oder Liefertermine."
)


class AngebotInput(BaseModel):
    anfrage: Kundenanfrage
    angebotsnummer: str = ""


def neue_angebotsnummer() -> str:
    return f"ANG-{date.today():%Y%m%d}-{uuid4().hex[:6].upper()}"


def _client() -> "object":
    from mistralai.client import Mistral

    return Mistral()


def _modell() -> str:
    return os.environ.get("MISTRAL_MODEL", "mistral-large-latest")


@workflows.activity()
async def extrahiere_anforderungen(anfrage: Kundenanfrage) -> Anforderung:
    """LLM extrahiert die strukturierten Anforderungen aus dem Anfrage-Freitext."""
    nachricht = f"Kunde: {anfrage.kunde}\n"
    if anfrage.ansprechpartner:
        nachricht += f"Ansprechpartner: {anfrage.ansprechpartner}\n"
    nachricht += f"\nAnfrage:\n{anfrage.text}"
    if anfrage.gewuenschter_termin:
        nachricht += f"\nGewünschter Termin: {anfrage.gewuenschter_termin}"
    response = _client().chat.parse(
        model=_modell(),
        messages=[
            {"role": "system", "content": SYSTEM_ANFORDERUNG},
            {"role": "user", "content": nachricht},
        ],
        response_format=Anforderung,
    )
    return response.parsed


@workflows.activity()
async def kalkuliere_positionen(anforderung: Anforderung) -> list[AngebotsPosition]:
    """Regelbasierte Vorkalkulation (Material, Kantenband, Arbeitszeit, Einrichtung)."""
    return kalkulation.kalkuliere(anforderung)


@workflows.activity()
async def erstelle_angebotstext(angebot: Angebot) -> str:
    """LLM formuliert den Angebotstext als Markdown."""
    positionen = "\n".join(
        f"- {p.bezeichnung}: {p.menge} {p.einheit} à {p.einzelpreis:.2f} EUR = {p.gesamtpreis:.2f} EUR"
        for p in angebot.positionen
    )
    rueckfragen = "\n".join(f"- {r}" for r in angebot.anforderung.rueckfragen) or "- keine"
    response = _client().chat.complete(
        model=_modell(),
        messages=[
            {"role": "system", "content": SYSTEM_ANGEBOTSTEXT},
            {
                "role": "user",
                "content": (
                    f"Angebots-Nr.: {angebot.angebotsnummer}\nKunde: {angebot.kunde}\n"
                    f"Projekt: {angebot.anforderung.projekt or angebot.anforderung.bauart}\n"
                    f"Material: {angebot.anforderung.material}\nStückzahl: {angebot.anforderung.stueckzahl}\n\n"
                    f"Positionen:\n{positionen}\n\nGesamtpreis: {angebot.gesamtpreis:.2f} EUR (netto)\n\n"
                    f"Offene Rückfragen:\n{rueckfragen}"
                ),
            },
        ],
    )
    return response.choices[0].message.content


@workflows.workflow.define(
    name="tischlerei-angebot",
    workflow_display_name="Tischlerei Angebot",
    workflow_description="Erzeugt aus einer Kundenanfrage per LLM ein kalkuliertes Angebot (Entwurf zur Freigabe).",
)
class AngebotWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, input: AngebotInput) -> dict:
        anforderung = await extrahiere_anforderungen(input.anfrage)
        positionen = await kalkuliere_positionen(anforderung)
        angebot = Angebot(
            angebotsnummer=input.angebotsnummer or neue_angebotsnummer(),
            kunde=input.anfrage.kunde,
            anforderung=anforderung,
            positionen=positionen,
            gesamtpreis=kalkulation.gesamtpreis(positionen),
            status="Entwurf",
        )
        angebot.text = await erstelle_angebotstext(angebot)
        return {
            "angebot": angebot.model_dump(),
            "rueckfragen": anforderung.rueckfragen,
        }
