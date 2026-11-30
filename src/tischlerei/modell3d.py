"""Parametrisches 3D-Modell eines Korpusmöbels + 2D-Zeichnungsblatt (STL/DXF/SVG)."""

import argparse
import math
import os
from dataclasses import dataclass
from datetime import date

from tischlerei.modelle import Anforderung
from tischlerei.zeichnung.ausgabe import dxf_schreiben, svg_schreiben
from tischlerei.zeichnung.geometrie import faltenmarke, schriftfeld_position, zentriermarken, zeichnungsrahmen
from tischlerei.zeichnung.schriftfeld import (
    FORMATE,
    SCHRIFTFELD_BREITE,
    SCHRIFTFELD_HOEHE,
    SchriftfeldDaten,
    schriftfeld_zellen,
)

BLATT = "A3"
ANSICHT_X = 60.0
ANSICHT_Y = 70.0
ANSICHT_LUECKE = 20.0
ANSICHT_MAX_B = 170.0
ANSICHT_MAX_H = 170.0


@dataclass
class Box:
    x: float
    y: float
    z: float
    w: float
    d: float
    h: float
    name: str = ""


@dataclass
class KorpusParameter:
    breite: float = 1200.0
    hoehe: float = 2400.0
    tiefe: float = 600.0
    plattenstaerke: float = 19.0
    sockelhoehe: float = 100.0
    tueren: int = 2
    faecher: int = 0


def parameter_aus_anforderung(anforderung: Anforderung) -> tuple[KorpusParameter, list[str]]:
    """Leitet Korpus-Parameter aus der LLM-Anforderung ab; liefert Warnungen bei Lücken."""
    warnungen = []
    masse = anforderung.masse
    b = masse.breite or 1200.0
    h = masse.hoehe or 2400.0
    t = masse.tiefe or 600.0
    if masse.breite is None:
        warnungen.append("Breite fehlt – Standard 1200 mm angenommen")
    if masse.hoehe is None:
        warnungen.append("Höhe fehlt – Standard 2400 mm angenommen")
    if masse.tiefe is None:
        warnungen.append("Tiefe fehlt – Standard 600 mm angenommen")
    bauart = (anforderung.bauart or "").lower()
    if "regal" in bauart:
        tueren, faecher = 0, 4
    else:
        tueren, faecher = 2, 0
    return KorpusParameter(breite=b, hoehe=h, tiefe=t, tueren=max(1, tueren) if tueren else 0, faecher=faecher), warnungen


def korpus_teile(p: KorpusParameter) -> list[Box]:
    """Zerlegt den Korpus in Platten (Seiten, Boden, Deckel, Rückwand, Blende, Türen, Fachböden)."""
    s, d = p.plattenstaerke, p.tiefe
    b, h = p.breite, p.hoehe
    innen_b = b - 2 * s
    teile = [
        Box(0, 0, p.sockelhoehe, s, d, h - p.sockelhoehe, "Seite links"),
        Box(b - s, 0, p.sockelhoehe, s, d, h - p.sockelhoehe, "Seite rechts"),
        Box(s, s, p.sockelhoehe, innen_b, d - s, s, "Boden"),
        Box(s, s, h - s, innen_b, d - s, s, "Deckel"),
        Box(s, d - s, p.sockelhoehe, innen_b, s, h - p.sockelhoehe - s, "Rückwand"),
        Box(s, 0, 0, innen_b, s, p.sockelhoehe, "Blende"),
    ]
    if p.faecher > 0:
        tuer_h = h - p.sockelhoehe - s
        for i in range(1, p.faecher + 1):
            z = p.sockelhoehe + tuer_h * i / (p.faecher + 1)
            teile.append(Box(s, s, z, innen_b, d - 2 * s, s, f"Fachboden {i}"))
    if p.tueren > 0:
        tuer_h = h - p.sockelhoehe - s
        tuer_b = innen_b / p.tueren
        for i in range(p.tueren):
            teile.append(Box(s + i * tuer_b, -s, p.sockelhoehe, tuer_b, s, tuer_h, f"Tür {i + 1}"))
    return teile


def _box_triangles(box: Box) -> list[tuple[tuple[float, float, float], ...]]:
    x, y, z, w, d, h = box.x, box.y, box.z, box.w, box.d, box.h
    v = [
        (x, y, z), (x + w, y, z), (x + w, y + d, z), (x, y + d, z),
        (x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h),
    ]
    quads = [
        (4, 5, 6, 7),
        (0, 3, 2, 1),
        (3, 7, 6, 2),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (0, 4, 7, 3),
    ]
    tris = []
    for q in quads:
        tris.append((v[q[0]], v[q[1]], v[q[3]]))
        tris.append((v[q[1]], v[q[2]], v[q[3]]))
    return tris


def stl_schreiben(pfad: str, teile: list[Box], name: str) -> int:
    """ASCII-STL (mm); liefert die Anzahl der Facetten."""
    facetten = 0
    with open(pfad, "w", encoding="utf-8") as f:
        f.write(f"solid {name}\n")
        for box in teile:
            for tri in _box_triangles(box):
                (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = tri
                ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
                vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
                nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
                laenge = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                nx, ny, nz = nx / laenge, ny / laenge, nz / laenge
                f.write(f" facet normal {nx:.6f} {ny:.6f} {nz:.6f}\n  outer loop\n")
                for px, py, pz in tri:
                    f.write(f"   vertex {px:.4f} {py:.4f} {pz:.4f}\n")
                f.write("  endloop\n endfacet\n")
                facetten += 1
        f.write(f"endsolid {name}\n")
    return facetten


def _rechteck(x0: float, y0: float, b: float, h: float, layer: str) -> list[tuple[str, float, float, float, float]]:
    return [
        (layer, x0, y0, x0 + b, y0),
        (layer, x0 + b, y0, x0 + b, y0 + h),
        (layer, x0 + b, y0 + h, x0, y0 + h),
        (layer, x0, y0 + h, x0, y0),
    ]


def ansicht_front(p: KorpusParameter, scale: float) -> tuple[float, float, list[tuple[str, float, float, float, float]]]:
    b, h, s, t = p.breite * scale, p.hoehe * scale, p.plattenstaerke * scale, p.sockelhoehe * scale
    linien = _rechteck(0, 0, b, h, "Ansicht")
    linien.append(("Ansicht", 0, t, b, t))
    tuer_h = h - t - s
    if p.tueren > 0:
        tuer_b = (b - 2 * s) / p.tueren
        for i in range(1, p.tueren):
            x = s + i * tuer_b
            linien.append(("Ansicht", x, t, x, t + tuer_h))
    if p.faecher > 0:
        for i in range(1, p.faecher + 1):
            y = t + tuer_h * i / (p.faecher + 1)
            linien.append(("Ansicht", s, y, b - s, y))
    return b, h, linien


def ansicht_grundriss(p: KorpusParameter, scale: float) -> tuple[float, float, list[tuple[str, float, float, float, float]]]:
    b, t, s = p.breite * scale, p.tiefe * scale, p.plattenstaerke * scale
    linien = _rechteck(0, 0, b, t, "Ansicht")
    linien.append(("Ansicht", s, t - s, b - s, t - s))
    return b, t, linien


def ansicht_seite(p: KorpusParameter, scale: float) -> tuple[float, float, list[tuple[str, float, float, float, float]]]:
    t, h, s = p.tiefe * scale, p.hoehe * scale, p.sockelhoehe * scale
    linien = _rechteck(0, 0, t, h, "Ansicht")
    linien.append(("Ansicht", 0, s, t, s))
    return t, h, linien


def massstab_fuer(p: KorpusParameter) -> tuple[float, str]:
    s = min(1.0, ANSICHT_MAX_B / p.breite, ANSICHT_MAX_H / (p.hoehe + p.tiefe), 320.0 / (p.breite + p.tiefe))
    if s >= 1.0:
        return 1.0, "1:1"
    return s, f"1:{max(2, round(1.0 / s))}"


def blatt_baue(p: KorpusParameter, daten: SchriftfeldDaten, format_name: str = BLATT) -> tuple[float, float, list, list, str]:
    """A3-Blatt mit Zeichnungsrahmen, Schriftfeld und den drei Ansichten (Front, Grundriss, Seite)."""
    breite, hoehe, _, _ = FORMATE[format_name]
    x0, y0, x1, y1 = zeichnungsrahmen(format_name)
    linien = [
        ("Zeichnungsrahmen", x0, y0, x1, y0),
        ("Zeichnungsrahmen", x1, y0, x1, y1),
        ("Zeichnungsrahmen", x1, y1, x0, y1),
        ("Zeichnungsrahmen", x0, y1, x0, y0),
    ]
    for mx1, my1, mx2, my2 in zentriermarken(format_name):
        linien.append(("Zeichnungsrahmen", mx1, my1, mx2, my2))
    for fx1, fy1, fx2, fy2 in faltenmarke(format_name):
        linien.append(("Zeichnungsrahmen", fx1, fy1, fx2, fy2))

    sx, sy = schriftfeld_position(format_name)
    linien += _rechteck(sx, sy, SCHRIFTFELD_BREITE, SCHRIFTFELD_HOEHE, "Schriftfeld")
    texte = []
    for z in schriftfeld_zellen(daten):
        linien += _rechteck(sx + z["x"], sy + z["y"], z["w"], z["h"], "Schriftfeld")
        texte.append(("Texte", sx + z["x"] + 1.0, sy + z["y"] + z["h"] - 3.0, 2.2, z["label"]))
        if z["value"]:
            texte.append(("Texte", sx + z["x"] + 1.0, sy + z["y"] + z["h"] - 3.0 - z["wert_hoehe"] - 1.0, z["wert_hoehe"], z["value"]))

    scale, massstab = massstab_fuer(p)
    fb, fh, front = ansicht_front(p, scale)
    gb, gt, grund = ansicht_grundriss(p, scale)
    sb, sh, seite = ansicht_seite(p, scale)

    ox, oy = ANSICHT_X, ANSICHT_Y
    for _, lx1, ly1, lx2, ly2 in front:
        linien.append(("Ansicht", ox + lx1, oy + ly1, ox + lx2, oy + ly2))
    for _, lx1, ly1, lx2, ly2 in grund:
        linien.append(("Ansicht", ox + lx1, oy + fh + ANSICHT_LUECKE + ly1, ox + lx2, oy + fh + ANSICHT_LUECKE + ly2))
    for _, lx1, ly1, lx2, ly2 in seite:
        linien.append(("Ansicht", ox + fb + ANSICHT_LUECKE + lx1, oy + ly1, ox + fb + ANSICHT_LUECKE + lx2, oy + ly2))

    texte.append(("Texte", ox, oy - 8.0, 3.5, "Frontansicht"))
    texte.append(("Texte", ox, oy + fh + ANSICHT_LUECKE - 8.0, 3.5, "Grundriss"))
    texte.append(("Texte", ox + fb + ANSICHT_LUECKE, oy - 8.0, 3.5, "Seitenansicht"))
    return breite, hoehe, linien, texte, massstab


def exportiere(
    anforderung: Anforderung,
    angebotsnummer: str,
    kunde: str,
    ausgabe_pfad: str = "artefakte",
    tueren: int | None = None,
    faecher: int | None = None,
) -> dict:
    """Erzeugt STL + DXF + SVG unter <ausgabe_pfad>/<angebotsnummer>/ und liefert Metadaten."""
    p, warnungen = parameter_aus_anforderung(anforderung)
    if tueren is not None:
        p.tueren = tueren
    if faecher is not None:
        p.faecher = faecher
    teile = korpus_teile(p)

    daten = SchriftfeldDaten(
        titel=anforderung.projekt or anforderung.bauart or "Korpusmöbel",
        vorgangsnummer=angebotsnummer,
        kunde=kunde,
        projekt=anforderung.projekt,
        material=anforderung.material,
        datum=date.today().isoformat(),
        gezeichnet="KI-Planungskette",
        format=BLATT,
    )
    daten.massstab = massstab_fuer(p)[1]
    breite, hoehe, linien, texte, massstab = blatt_baue(p, daten)

    verzeichnis = os.path.join(ausgabe_pfad, angebotsnummer)
    os.makedirs(verzeichnis, exist_ok=True)
    stl_pfad = os.path.join(verzeichnis, "modell.stl")
    dxf_pfad = os.path.join(verzeichnis, "zeichnung.dxf")
    svg_pfad = os.path.join(verzeichnis, "zeichnung.svg")
    facetten = stl_schreiben(stl_pfad, teile, angebotsnummer)
    dxf_schreiben(dxf_pfad, linien, texte)
    svg_schreiben(svg_pfad, breite, hoehe, linien, texte)

    return {
        "verzeichnis": verzeichnis,
        "dateien": {"stl": stl_pfad, "dxf": dxf_pfad, "svg": svg_pfad},
        "teile": len(teile),
        "stl_facetten": facetten,
        "massstab": massstab,
        "warnungen": warnungen,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Demo: Korpus-Modell + Zeichnung als STL/DXF/SVG.")
    ap.add_argument("--breite", type=float, default=2400.0)
    ap.add_argument("--hoehe", type=float, default=2600.0)
    ap.add_argument("--tiefe", type=float, default=600.0)
    ap.add_argument("--tueren", type=int, default=3)
    ap.add_argument("--ausgabe", default="artefakte/DEMO")
    args = ap.parse_args()

    anforderung = Anforderung(
        projekt="Demo-Einbauschrank",
        bauart="Schrank",
        material="Spanplatte weiß",
    )
    anforderung.masse.breite = args.breite
    anforderung.masse.hoehe = args.hoehe
    anforderung.masse.tiefe = args.tiefe
    meta = exportiere(anforderung, "DEMO-000001", "Demo-Kunde", args.ausgabe, tueren=args.tueren)
    print(f"erzeugt: {meta['verzeichnis']} ({meta['teile']} Teile, {meta['stl_facetten']} STL-Facetten, Maßstab {meta['massstab']})")


if __name__ == "__main__":
    main()
