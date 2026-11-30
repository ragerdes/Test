"""Regelbasierte Kalkulation für Angebote (Richtwerte in EUR, MVP)."""

from tischlerei.modelle import AngebotsPosition, Anforderung

MATERIAL_PREIS_M2 = {
    "spanplatte": 22.0,
    "mdf": 18.0,
    "multiplex": 48.0,
    "eiche": 85.0,
    "buche": 70.0,
}
MATERIAL_SONSTIG_PREIS_M2 = 30.0

KANTENBAND_EUR_PRO_M = 1.50
STUNDENSATZ_EUR = 65.0
ARBEITSZEIT_H_PRO_M2 = 0.75
EINRICHTUNG_EUR = 45.0

FALLBACK_FLAECHE_M2 = 1.5


def material_preis_m2(material: str) -> float:
    m = (material or "").lower()
    for schluessel, preis in MATERIAL_PREIS_M2.items():
        if schluessel in m:
            return preis
    return MATERIAL_SONSTIG_PREIS_M2


def flaeche_m2(anforderung: Anforderung) -> float:
    """Geschätzte Plattenfläche: Oberfläche des Korpus-Quaders in m²."""
    masse = anforderung.masse
    if masse.breite is None or masse.hoehe is None or masse.tiefe is None:
        return FALLBACK_FLAECHE_M2
    b, h, t = masse.breite / 1000.0, masse.hoehe / 1000.0, masse.tiefe / 1000.0
    return round(2.0 * (b * h + b * t + h * t), 3)


def kantenband_m(anforderung: Anforderung) -> float:
    """Geschätzter Kantenband-Verbrauch: Front-Umfang je Stück."""
    masse = anforderung.masse
    if masse.breite is None or masse.tiefe is None:
        return round(2.0 * FALLBACK_FLAECHE_M2, 3)
    return round(2.0 * (masse.breite + masse.tiefe) / 1000.0, 3)


def arbeitszeit_h(anforderung: Anforderung, flaeche: float) -> float:
    return round(flaeche * ARBEITSZEIT_H_PRO_M2, 2)


def kalkuliere(anforderung: Anforderung) -> list[AngebotsPosition]:
    stueckzahl = max(anforderung.stueckzahl, 1)
    flaeche = flaeche_m2(anforderung)
    material_eur_m2 = material_preis_m2(anforderung.material)
    material_gesamt = round(flaeche * stueckzahl, 3)
    kanten_gesamt = round(kantenband_m(anforderung) * stueckzahl, 3)
    arbeitszeit = arbeitszeit_h(anforderung, flaeche) * stueckzahl

    def position(bezeichnung: str, menge: float, einheit: str, einzelpreis: float) -> AngebotsPosition:
        return AngebotsPosition(
            bezeichnung=bezeichnung,
            menge=menge,
            einheit=einheit,
            einzelpreis=einzelpreis,
            gesamtpreis=round(menge * einzelpreis, 2),
        )

    return [
        position(f"Material ({anforderung.material or 'nach Wahl'})", material_gesamt, "m²", material_eur_m2),
        position("Kantenband", kanten_gesamt, "m", KANTENBAND_EUR_PRO_M),
        position("Arbeitszeit Fertigung", round(arbeitszeit, 2), "h", STUNDENSATZ_EUR),
        position("Einrichtung / Rüsten", 1.0, "Pauschale", EINRICHTUNG_EUR),
    ]


def gesamtpreis(positionen: list[AngebotsPosition]) -> float:
    return round(sum(p.gesamtpreis for p in positionen), 2)
