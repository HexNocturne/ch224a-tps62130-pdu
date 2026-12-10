"""Render placement previews from the PDU's native assembly and fabrication files."""

import argparse

import csv
import hashlib
import json
import math
import os
import re
import runpy
import subprocess
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KICAD = Path("/Applications/KiCad/KiCad.app/Contents")
LAYERS = ("gko", "gtl", "gbl", "gto", "gbo", "gts", "gbs")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def polygons(shape):
    if shape.geom_type == "Polygon":
        yield shape
    elif hasattr(shape, "geoms"):
        for child in shape.geoms:
            yield from polygons(child)


def xy(row, prefix):
    return [
        float(row[f"{prefix} X"].removesuffix("mm")),
        float(row[f"{prefix} Y"].removesuffix("mm")),
    ]


def vrml(shapes):
    lines = ["#VRML V2.0 utf8"]
    for points, faces, color in shapes:
        coords = ",\n".join(" ".join(f"{v / 2.54:.7f}" for v in pt) for pt in points)
        indices = ",\n".join(",".join(map(str, face)) + ",-1" for face in faces)
        rgb = " ".join(map(str, color))
        lines.append(f"""Shape {{
 appearance Appearance {{ material Material {{ diffuseColor {rgb} shininess 0.18 }} }}
 geometry IndexedFaceSet {{ solid FALSE coord Coordinate {{ point [{coords}] }}
 coordIndex [{indices}] }}
}}""")
    return "\n".join(lines) + "\n"


def box(x, y, z, w, d, h, color):
    coords = [
        (x + i * w / 2, y + j * d / 2, z + k * h)
        for k in (0, 1)
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]
    return (
        coords,
        [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ],
        color,
    )


def transform(x, y, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return x * c - y * s, x * s + y * c


def obtain(url, file):
    if not file.is_file():
        subprocess.run(
            ["curl", "-fsSL", "--max-time", "35", "--retry", "1", url, "-o", str(file)],
            check=True,
        )
    return file.read_bytes()


def mesh(code, rotation, offset, cache):
    url = f"https://easyeda.com/api/products/{code}/components?version=6.4.19.5"
    payload = json.loads(obtain(url, cache / f"{code}.json"))["result"]
    shapes = payload["packageDetail"]["dataStr"]["shape"]
    (attrs,) = [
        json.loads(row.split("~", 1)[1])["attrs"]
        for row in shapes
        if row.startswith("SVGNODE~")
    ]
    uid = attrs["uuid"]
    if not re.fullmatch(r"[0-9a-f]{32}", uid):
        raise ValueError(f"Unexpected model identifier {uid}")
    source = f"https://modules.easyeda.com/3dmodel/{uid}"
    obj = obtain(source, cache / f"{uid}.obj")
    vertices, faces, colors = [], {}, {}
    active, material = None, None
    for line in obj.decode().splitlines():
        cells = line.split()
        if not cells:
            continue
        kind, *values = cells
        if kind == "v":
            vertices.append(tuple(map(float, values[:3])))
        elif kind == "newmtl":
            material = values[0]
        elif kind == "Kd":
            colors[material] = tuple(map(float, values[:3]))
        elif kind == "usemtl":
            active = values[0]
        elif kind == "f":
            faces.setdefault(active, []).append(
                [int(i.split("/")[0]) - 1 for i in values]
            )
    ox, oy = map(float, attrs["c_origin"].split(","))
    pin_one = next(
        row.split("~")
        for row in shapes
        if row.startswith("PAD~") and row.split("~")[8] == "1"
    )
    pin_x, pin_y = transform(
        (float(pin_one[2]) - ox) * 0.254, (oy - float(pin_one[3])) * 0.254, rotation
    )
    model_pin_one = (pin_x + offset[0], pin_y + offset[1])
    floor = min(p[2] for p in vertices)
    posed = [
        (a + offset[0], b + offset[1], z - floor)
        for x, y, z in vertices
        for a, b in [transform(x, y, rotation)]
    ]
    low = [point[:2] for point in posed if point[2] < 0.13]
    return (
        vrml(
            [(posed, fc, colors.get(mat, (0.5, 0.5, 0.5))) for mat, fc in faces.items()]
        ),
        low,
        dict(
            provider="EasyEDA SKU-linked model",
            model=attrs["title"],
            source=source,
            sha256=hashlib.sha256(obj).hexdigest(),
            packageSource=url,
            modelRotationDeg=rotation,
            modelOffsetMm=offset,
            catalogPinOneLocalMm=model_pin_one,
            extentMm=[round(max(v) - min(v), 4) for v in zip(*posed)],
        ),
    )


def switch_model(points):
    # Grayhill 76SC02T, two raised rockers and six through-hole terminals.
    # Body height and pinout are the raised-rocker variant in the 76/78 drawing.
    dark = (0.13, 0.14, 0.15)
    silver = (0.68, 0.69, 0.71)
    shape = [box(0, 0, 0.10, 9.65, 7.49, 5.20, dark)]
    for x, y in points:
        shape.append(box(x, y, -2.29, 0.30, 0.51, 2.55, silver))
    for x in (-2.54, 2.54):
        shape.append(box(x, 0, 5.30, 1.84, 3.8, 0.97, (0.84, 0.83, 0.78)))
    shape.append(box(-3.9, 2.8, 5.29, 0.55, 0.55, 0.035, (0.89, 0.88, 0.84)))
    return vrml(shape)


def prepare(args):
    from gerbonara.ipc356 import Netlist
    from gerbonara.utils import MM
    from shapely.geometry import Point, Polygon

    stored = json.loads((args.inputs / "assembly.json").read_text())
    if not stored["passed"]:
        raise ValueError("Native assembly preflight failed")
    for name, digest in stored["sha256"].items():
        if sha(args.inputs / name) != digest:
            raise ValueError(f"Assembly input changed: {name}")
    models = json.loads((HERE / "models.json").read_text())
    catalog = json.loads((HERE / "catalog.json").read_text())
    codes = {ref: g.get("code") for g in catalog for ref in g["references"]}
    entries = list(
        csv.DictReader(
            (args.inputs / "CPL.tsv").read_text(encoding="utf-16").splitlines(),
            delimiter="\t",
        )
    )
    if {row["Designator"] for row in entries} != set(codes):
        raise ValueError("Selection and native CPL have different references")
    dfm = runpy.run_path(str(args.skill / "scripts/production-dfm.py"))
    artwork, slots = {}, set()
    with zipfile.ZipFile(args.inputs / "gerber.zip") as z:
        for ext in LAYERS:
            (name,) = [n for n in z.namelist() if n.lower().endswith("." + ext)]
            bitmap = (dfm["outline"] if ext == "gko" else dfm["composed"])(
                z.read(name).decode("utf-8-sig")
            )
            artwork[ext] = [
                [list(p.exterior.coords), *[list(r.coords) for r in p.interiors]]
                for p in polygons(bitmap.simplify(0.001, preserve_topology=True))
            ]
        from gerbonara.graphic_objects import Line

        for name in z.namelist():
            if not name.lower().endswith(".drl"):
                continue
            plated = "NPTH" not in name.upper()
            drill = dfm["parse_drill"](z.read(name).decode("utf-8-sig"), plated)
            for obj in drill.objects:
                if isinstance(obj, Line):
                    a, b = sorted(
                        [
                            (MM(obj.x1, obj.unit), MM(obj.y1, obj.unit)),
                            (MM(obj.x2, obj.unit), MM(obj.y2, obj.unit)),
                        ]
                    )
                    slots.add(
                        (*a, *b, MM(obj.aperture.diameter, obj.aperture.unit), plated)
                    )
    path = args.inputs / "board.356"
    ipc = Netlist.from_string(path.read_text(encoding="utf-8-sig"), filename=path)
    anchors, drills = {}, set()
    for rec in ipc.test_records:
        px, py = MM(rec.x, rec.unit), MM(rec.y, rec.unit)
        if rec.ref_des and rec.ref_des != "VIA":
            anchors.setdefault(rec.ref_des, set()).add(
                (str(rec.pin or rec.pin_num), px, py)
            )
        if rec.hole_dia and (rec.is_via or rec.ref_des != "J1"):
            hole = MM(rec.hole_dia, rec.unit)
            drills.add((px, py, hole, MM(rec.w, rec.unit) if rec.w else hole))
    masks = [Polygon(rings[0], rings[1:]) for rings in artwork["gts"]]
    cache = args.out / "cache"
    cache.mkdir()
    registrations = {}
    placements = []
    for row in entries:
        ref, fp = row["Designator"], row["Footprint"]
        if row["Layer"] != "T":
            raise ValueError("This fixture renders top-side parts")
        x, y = xy(row, "Ref")
        angle = float(row["Rotation"])
        padx, pady = xy(row, "Pad")
        nearest = min(anchors[ref], key=lambda p: math.dist(p[1:], (padx, pady)))
        offset = math.dist(nearest[1:], (padx, pady))
        if offset > 0.005:
            raise ValueError(
                f"{ref}: native CPL pad position differs from IPC by {offset:.4f} mm"
            )
        expected = [
            (pin, *transform(px - x, py - y, -angle))
            for pin, px, py in sorted(anchors[ref])
        ]
        item = dict(ref=ref, footprint=fp, x=x, y=y, angle=angle, anchors=expected)
        placement = dict(
            reference=ref,
            code=codes[ref],
            footprint=fp,
            cplOriginMm=[x, y],
            cplRotationDeg=angle,
            cplPad=nearest[0],
            cplIpcPadErrorMm=round(offset, 6),
        )
        if ref in models["boardOnly"]:
            placement["provider"] = "PCB copper, no mounted part"
        elif ref == models["switch"]["ref"]:
            model = args.out / f"{ref}.wrl"
            model.write_text(switch_model([(px, py) for _, px, py in expected]))
            item["custom"] = str(model)
            placement.update(
                provider="Dimensional approximation", source=models["switch"]["source"]
            )
        elif ref in models["catalog"]:
            opt = models["catalog"][ref]
            model = args.out / f"{ref}.wrl"
            text, low, record = mesh(codes[ref], opt["rotation"], opt["offset"], cache)
            model.write_text(text)
            item["custom"] = str(model)
            cloud = [
                Point(x + a, y + b)
                for px, py in low
                for a, b in [transform(px, py, angle)]
            ]
            distances = {}
            for pin, px, py in anchors[ref]:
                if pin in opt.get("exclude", []):
                    continue
                openings = [m for m in masks if m.covers(Point(px, py))]
                if not openings:
                    raise ValueError(f"{ref}.{pin}: terminal has no top mask opening")
                distance = round(min(openings[0].distance(p) for p in cloud), 5)
                distances[pin] = max(distances.get(pin, 0), distance)
            if max(distances.values(), default=0) > opt.get(
                "terminalToleranceMm", 0.12
            ):
                raise ValueError(f"{ref}: rendered mesh registration {distances}")
            pin_error = min(
                math.dist(record["catalogPinOneLocalMm"], (px, py))
                for pin, px, py in expected
                if pin == "1"
            )
            if pin_error > 0.22:
                raise ValueError(
                    f"{ref}: supplier pin 1 rotated away from the board pad"
                )
            placement.update(
                record,
                terminalToMaskMm=distances,
                catalogPinOneErrorMm=round(pin_error, 6),
            )
        else:
            item["library"] = True
            placement["provider"] = "KiCad package model"
        if len(item) > 6:
            placements.append(item)
        registrations[ref] = placement
    (args.out / "artwork.json").write_text(json.dumps(artwork, separators=(",", ":")))
    stack = stored["stack"]
    mm_per_unit = {"mil": 0.0254, "mm": 1}[stack["unit"]]
    (args.out / "placements.json").write_text(
        json.dumps(
            dict(
                placements=placements,
                thicknessMm=stack["totalThickness"] * mm_per_unit,
                drills=sorted(drills),
                slots=sorted(slots),
            )
        )
    )
    (args.out / "registration.json").write_text(
        json.dumps(
            dict(
                documentUuid=stored["documentUuid"],
                sourceSha256=stored["sha256"],
                placementMount=stored["placementMount"],
                nativeAnchorsChecked=len(registrations),
                platedSlots=sum(s[-1] for s in slots),
                placedModels=len(placements),
                components=registrations,
            ),
            indent=2,
        )
        + "\n"
    )


def render_board(args):
    import pcbnew as k

    b = k.BOARD()
    data = json.loads((args.out / "placements.json").read_text())
    registration_file = args.out / "registration.json"
    registration = json.loads(registration_file.read_text())
    art = json.loads((args.out / "artwork.json").read_text())
    b.GetDesignSettings().SetBoardThickness(k.FromMM(data["thicknessMm"]))

    def point(x, y):
        return k.VECTOR2I(k.FromMM(100 + x), k.FromMM(100 - y))

    for ring in art["gko"][0]:
        for a, z in zip(ring, ring[1:]):
            line = k.PCB_SHAPE(b)
            line.SetShape(k.SHAPE_T_SEGMENT)
            line.SetStart(point(*a))
            line.SetEnd(point(*z))
            line.SetWidth(k.FromMM(0.05))
            line.SetLayer(k.Edge_Cuts)
            b.Add(line)
    for ext, layer in zip(
        LAYERS[1:], (k.F_Cu, k.B_Cu, k.F_SilkS, k.B_SilkS, k.F_Mask, k.B_Mask)
    ):
        for rings in art[ext]:
            shape = k.PCB_SHAPE(b)
            shape.SetShape(k.SHAPE_T_POLY)
            shape.SetLayer(layer)
            poly = k.SHAPE_POLY_SET()
            poly.NewOutline()
            for index, ring in enumerate(rings):
                if index:
                    poly.NewHole(0)
                for xy_ in ring[:-1]:
                    poly.Append(point(*xy_), 0, index - 1)
            shape.SetPolyShape(poly)
            shape.SetFilled(True)
            shape.SetWidth(0)
            b.Add(shape)
    for x, y, hole, width in data["drills"]:
        via = k.PCB_VIA(b)
        via.SetPosition(point(x, y))
        via.SetWidth(k.FromMM(max(hole, width)))
        via.SetDrill(k.FromMM(hole))
        b.Add(via)
    if data["slots"]:
        holes = k.FOOTPRINT(b)
        holes.Reference().SetVisible(False)
        holes.Value().SetVisible(False)
        for x1, y1, x2, y2, width, plated in data["slots"]:
            pad = k.PAD(holes)
            pad.SetAttribute(k.PAD_ATTRIB_PTH if plated else k.PAD_ATTRIB_NPTH)
            pad.SetShape(k.PAD_SHAPE_OVAL)
            pad.SetDrillShape(k.PAD_DRILL_SHAPE_OBLONG)
            pad.SetPosition(point((x1 + x2) / 2, (y1 + y2) / 2))
            size = k.VECTOR2I(
                k.FromMM(width + math.hypot(x2 - x1, y2 - y1)), k.FromMM(width)
            )
            pad.SetSize(size)
            pad.SetDrillSize(size)
            pad.SetOrientationDegrees(math.degrees(math.atan2(y2 - y1, x2 - x1)))
            holes.Add(pad)
        b.Add(holes)
    for item in data["placements"]:
        name, ref = item["footprint"], item["ref"]
        fp = k.FOOTPRINT(b)
        if item.get("library"):
            (lib,) = list(
                args.kicad.glob(f"SharedSupport/footprints/*.pretty/{name}.kicad_mod")
            )
            source = k.FootprintLoad(str(lib.parent), name)
            model = source.Models()[0]
            filename = model.m_Filename.split("}/")[-1]
            model.m_Filename = str(args.kicad / "SharedSupport/3dmodels" / filename)
            if not Path(model.m_Filename).is_file():
                raise FileNotFoundError(model.m_Filename)
            native = item["anchors"]
            errors = []
            for pad in source.Pads():
                pn = pad.GetNumber()
                if not pn:
                    continue
                pos = pad.GetPosition()
                local = (k.ToMM(pos.x), -k.ToMM(pos.y))
                matching = [
                    math.dist(local, (px, py)) for pin, px, py in native if pin == pn
                ]
                if not matching:
                    raise ValueError(
                        f"{ref}.{pn}: model footprint has no matching IPC pad"
                    )
                errors.append(min(matching))
            if not errors or max(errors) > 0.035:
                raise ValueError(
                    f"{ref}: KiCad package origin or orientation differs: {errors}"
                )
            registration["components"][ref].update(
                model=filename,
                libraryAnchors=len(errors),
                maxLibraryIpcAnchorErrorMm=round(max(errors), 6),
            )
        else:
            model = k.FP_3DMODEL()
            model.m_Filename = item["custom"]
        fp.Models().append(model)
        fp.SetReference(ref)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        fp.SetPosition(point(item["x"], item["y"]))
        fp.SetOrientationDegrees(item["angle"])
        b.Add(fp)
    k.SaveBoard(str(args.out / "preview.kicad_pcb"), b)
    registration_file.write_text(json.dumps(registration, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path)
    p.add_argument("--skill", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--kicad", type=Path, default=KICAD)
    p.add_argument("--build", action="store_true", help=argparse.SUPPRESS)
    a = p.parse_args()
    a.out = a.out.resolve()
    if a.build:
        render_board(a)
        return
    from PIL import Image

    a.out.mkdir(parents=True)
    prepare(a)
    env = dict(
        os.environ,
        KICAD_CONFIG_HOME=str(a.out / "config"),
        KICAD_CACHE_HOME=str(a.out / "cache"),
    )
    subprocess.run(
        [
            str(a.kicad / "Frameworks/Python.framework/Versions/Current/bin/python3"),
            str(Path(__file__).resolve()),
            "--build",
            "--kicad",
            str(a.kicad),
            "--out",
            str(a.out),
        ],
        check=True,
        env=env,
    )
    for name, angle in [("assembly-top", "0,0,0"), ("assembly-oblique", "318,0,-16")]:
        dest = a.out / f"{name}.png"
        subprocess.run(
            [
                str(a.kicad / "MacOS/kicad-cli"),
                "pcb",
                "render",
                "--output",
                str(dest),
                "--width",
                "2400",
                "--height",
                "1720",
                "--background",
                "transparent",
                "--quality",
                "high",
                "--rotate=" + angle,
                "--zoom",
                "1.03",
                str(a.out / "preview.kicad_pcb"),
            ],
            check=True,
            env=env,
        )
        with Image.open(dest) as raw:
            rgba = raw.convert("RGBA")
        composite = Image.new("RGBA", rgba.size, "#edf0f3")
        composite.alpha_composite(rgba)
        composite.convert("RGB").save(dest, optimize=True)


if __name__ == "__main__":
    main()
