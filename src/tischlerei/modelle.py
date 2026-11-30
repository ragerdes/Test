from typing import Optional

from pydantic import BaseModel, Field


class Kundenanfrage(BaseModel):
    kunde: str
    ansprechpartner: str = ""
    text: str
    gewuenschter_termin: Optional[str] = None


class Masse(BaseModel):
    breite: Optional[float] = None
    hoehe: Optional[float] = None
    tiefe: Optional[float] = None


class Anforderung(BaseModel):
    projekt: str = ""
    bauart: str = ""
    masse: Masse = Field(default_factory=Masse)
    material: str = ""
    oberflaeche: str = ""
    stueckzahl: int = 1
    sonderwuensche: list[str] = Field(default_factory=list)
    rueckfragen: list[str] = Field(default_factory=list)


class AngebotsPosition(BaseModel):
    bezeichnung: str
    menge: float
    einheit: str
    einzelpreis: float
    gesamtpreis: float


class Angebot(BaseModel):
    angebotsnummer: str
    kunde: str
    anforderung: Anforderung
    positionen: list[AngebotsPosition] = Field(default_factory=list)
    gesamtpreis: float = 0.0
    status: str = "Entwurf"
    text: str = ""
