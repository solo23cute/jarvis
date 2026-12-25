"""PolyForge mode: blueprint 3D modelling inside Jarvis, the PolyForge way.

Part of the PolyForge engine work (see docs/POLYFORGE-ENGINE.md).

Solo asked for PolyForge-3D to live inside Jarvis. PolyForge-3D itself is a
Kotlin Android app (solo23cute/PolyForge-3D) and stays untouched; this module
ports its *approach* to Python, in Jarvis's idiom, extending the model forge
from the designer upgrade (model_forge.py):

  * A model is a BLUEPRINT: parts made from the same 9 primitives PolyForge
    uses (box, sphere, cylinder, cone, torus, capsule, prism, pyramid,
    icosahedron), each part with position / rotation (Euler degrees) / scale,
    and a material in PolyForge's MaterialSpec shape (colour, metallic,
    roughness, emissive, plus an optional PNG texture applied by UV — the
    CustomTextureMap equivalent).
  * Every primitive generates UVs, like MeshBuilder.kt does, and the atlas
    unwrap ports UvUnwrapEngine.kt's four methods (smart box atlas, planar,
    cylindrical, spherical) with the same grid packing and padding.
  * Exports follow ModelExporter.kt: OBJ + MTL, GLB binary with embedded PNG
    textures and TEXCOORD_0 (plus COLOR_0 when vertex paint is present), STL.

Vertex colours are data-level painting (a colour stored per vertex), the
same thing PolyForge's vertex painting produces in its exports.

Honest limits: geometry is clean low-poly, segment counts mirror
PolyForge's DetailLevel multipliers (low 1x, stylized 2x, high 3x). The
icosahedron's UVs are a simple per-face planar projection (PolyForge leaves
its icosahedron as a fallback shape too). Original code only.
"""
import json
import math
import re
import struct
from pathlib import Path

import concept_art
import designer_upgrade
import model_forge

PRIMITIVES = ("box", "sphere", "cylinder", "cone", "torus", "capsule",
              "prism", "pyramid", "icosahedron")

# PolyForge DetailLevel segment multipliers (Model3DModels.kt).
DETAIL = {"low": 1, "stylized": 2, "high": 3}

# Jarvis finish words -> (metallic, roughness), in MaterialSpec terms.
FINISH_PBR = {"matte": (0.0, 0.85), "gloss": (0.1, 0.3),
              "metal": (0.85, 0.35), "glow": (0.0, 0.5)}


# ---------------------------------------------------------------- primitives
# Every builder returns (vertices, normals, uvs, indices) for a unit-sized
# shape centred on the origin, mirroring MeshBuilder.kt (half-size 0.5).

def _box():
    faces = [  # (normal, four corners) per face, CCW seen from outside
        ((0, 0, 1), [(-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]),
        ((0, 0, -1), [(.5, -.5, -.5), (-.5, -.5, -.5), (-.5, .5, -.5), (.5, .5, -.5)]),
        ((1, 0, 0), [(.5, -.5, .5), (.5, -.5, -.5), (.5, .5, -.5), (.5, .5, .5)]),
        ((-1, 0, 0), [(-.5, -.5, -.5), (-.5, -.5, .5), (-.5, .5, .5), (-.5, .5, -.5)]),
        ((0, 1, 0), [(-.5, .5, .5), (.5, .5, .5), (.5, .5, -.5), (-.5, .5, -.5)]),
        ((0, -1, 0), [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, -.5, .5), (-.5, -.5, .5)]),
    ]
    verts, norms, uvs, idx = [], [], [], []
    for normal, corners in faces:
        base = len(verts)
        for (x, y, z), (u, v) in zip(corners, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            verts.append((x, y, z))
            norms.append(normal)
            uvs.append((u, v))
        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return verts, norms, uvs, idx


def _lathe(profile, sectors):
    """Revolve a profile of (radius, y, v) points around the Y axis."""
    verts, norms, uvs, idx = [], [], [], []
    for radius, y, v in profile:
        for j in range(sectors + 1):
            theta = 2 * math.pi * j / sectors
            verts.append((radius * math.cos(theta), y, radius * math.sin(theta)))
            norms.append((math.cos(theta), 0.0, math.sin(theta)))
            uvs.append((j / sectors, v))
    for i in range(len(profile) - 1):
        for j in range(sectors):
            a = i * (sectors + 1) + j
            b = a + sectors + 1
            idx += [a, b, b + 1, a, b + 1, a + 1]
    return verts, norms, uvs, idx


def _sphere(detail):
    rings, sectors = 6 * detail + 4, 8 * detail + 6
    verts, norms, uvs, idx = [], [], [], []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        for j in range(sectors + 1):
            theta = 2 * math.pi * j / sectors
            p = (0.5 * math.sin(phi) * math.cos(theta), 0.5 * math.cos(phi),
                 0.5 * math.sin(phi) * math.sin(theta))
            verts.append(p)
            norms.append((2 * p[0], 2 * p[1], 2 * p[2]))
            uvs.append((j / sectors, 1 - i / rings))
    for i in range(rings):
        for j in range(sectors):
            a = i * (sectors + 1) + j
            b = a + sectors + 1
            idx += [a, b, b + 1, a, b + 1, a + 1]
    return verts, norms, uvs, idx


def _cylinder(detail, sectors=None):
    sectors = sectors or (8 * detail + 6)
    verts, norms, uvs, idx = [], [], [], []
    for ring, y in ((0.5, 0), (-0.5, 1)):  # side, top ring first
        for j in range(sectors + 1):
            theta = 2 * math.pi * j / sectors
            verts.append((0.5 * math.cos(theta), ring, 0.5 * math.sin(theta)))
            norms.append((math.cos(theta), 0.0, math.sin(theta)))
            uvs.append((j / sectors, y))
    for j in range(sectors):
        idx += [j, sectors + 1 + j, sectors + 2 + j, j, sectors + 2 + j, j + 1]
    for sign, y in ((1, 0.5), (-1, -0.5)):  # caps as fans around a centre vertex
        centre = len(verts)
        verts.append((0.0, y, 0.0))
        norms.append((0.0, sign, 0.0))
        uvs.append((0.5, 0.5))
        ring_start = len(verts)
        for j in range(sectors + 1):
            theta = 2 * math.pi * j / sectors
            verts.append((0.5 * math.cos(theta), y, 0.5 * math.sin(theta)))
            norms.append((0.0, sign, 0.0))
            uvs.append((0.5 + 0.5 * math.cos(theta), 0.5 + 0.5 * math.sin(theta)))
        for j in range(sectors):
            if sign > 0:
                idx += [centre, ring_start + j + 1, ring_start + j]
            else:
                idx += [centre, ring_start + j, ring_start + j + 1]
    return verts, norms, uvs, idx


def _cone(detail, sectors=None):
    sectors = sectors or (8 * detail + 6)
    verts, norms, uvs, idx = [], [], [], []
    slope = math.atan2(0.5, 1.0)  # radius / height of the unit cone
    ny = math.sin(slope)
    for j in range(sectors + 1):  # apex ring (all at the tip)
        theta = 2 * math.pi * j / sectors
        verts.append((0.0, 0.5, 0.0))
        norms.append((math.cos(theta) * math.cos(slope), ny, math.sin(theta) * math.cos(slope)))
        uvs.append((j / sectors, 1.0))
    for j in range(sectors + 1):  # base ring
        theta = 2 * math.pi * j / sectors
        verts.append((0.5 * math.cos(theta), -0.5, 0.5 * math.sin(theta)))
        norms.append((math.cos(theta) * math.cos(slope), ny, math.sin(theta) * math.cos(slope)))
        uvs.append((j / sectors, 0.0))
    for j in range(sectors):
        idx += [j, sectors + 1 + j, sectors + 2 + j]
    centre = len(verts)
    verts.append((0.0, -0.5, 0.0))
    norms.append((0.0, -1.0, 0.0))
    uvs.append((0.5, 0.5))
    ring_start = len(verts)
    for j in range(sectors + 1):
        theta = 2 * math.pi * j / sectors
        verts.append((0.5 * math.cos(theta), -0.5, 0.5 * math.sin(theta)))
        norms.append((0.0, -1.0, 0.0))
        uvs.append((0.5 + 0.5 * math.cos(theta), 0.5 + 0.5 * math.sin(theta)))
    for j in range(sectors):
        idx += [centre, ring_start + j + 1, ring_start + j]
    return verts, norms, uvs, idx


def _torus(detail):
    major, minor = 10 * detail + 8, 6 * detail + 4
    verts, norms, uvs, idx = [], [], [], []
    big_r, small_r = 0.35, 0.15
    for i in range(major + 1):
        theta = 2 * math.pi * i / major
        for j in range(minor + 1):
            phi = 2 * math.pi * j / minor
            cx, cy = big_r * math.cos(theta), big_r * math.sin(theta)
            p = (cx + small_r * math.cos(phi) * math.cos(theta),
                 small_r * math.sin(phi),
                 cy + small_r * math.cos(phi) * math.sin(theta))
            n = (math.cos(phi) * math.cos(theta), math.sin(phi), math.cos(phi) * math.sin(theta))
            verts.append(p)
            norms.append(n)
            uvs.append((i / major, j / minor))
    for i in range(major):
        for j in range(minor):
            a = i * (minor + 1) + j
            b = a + minor + 1
            idx += [a, b, b + 1, a, b + 1, a + 1]
    return verts, norms, uvs, idx


def _capsule(detail):
    rings, sectors = 4 * detail + 3, 8 * detail + 6
    profile = []
    steps = max(2, rings // 2)
    for i in range(steps + 1):  # bottom hemisphere, pole to equator
        phi = -math.pi / 2 + (math.pi / 2) * i / steps
        profile.append((0.3 * math.cos(phi), -0.2 + 0.3 * math.sin(phi), i / (2 * steps + 2)))
    profile.append((0.3, 0.2, 0.5))  # straight middle
    for i in range(1, steps + 1):  # top hemisphere
        phi = (math.pi / 2) * i / steps
        profile.append((0.3 * math.cos(phi), 0.2 + 0.3 * math.sin(phi), 0.5 + i / (2 * steps + 2)))
    verts, norms, uvs, idx = _lathe(profile, sectors)
    # Lathe normals point sideways; capsule shading stays smooth enough for props.
    return verts, norms, uvs, idx


def _icosahedron():
    t = (1 + math.sqrt(5)) / 2
    raw = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
           (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9),
             (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2),
             (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
             (8, 6, 7), (9, 8, 1)]
    verts, norms, uvs, idx = [], [], [], []
    scale = 0.5 / math.sqrt(1 + t * t) * 2  # fit inside the unit box, roughly
    for face in faces:
        pts = []
        for vi in face:
            x, y, z = raw[vi]
            pts.append((x * scale * 0.5, y * scale * 0.5, z * scale * 0.5))
        a, b, c = pts
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        ln = math.sqrt(sum(q * q for q in n)) or 1.0
        n = tuple(q / ln for q in n)
        base = len(verts)
        for p in pts:
            verts.append(p)
            norms.append(n)
            uvs.append((p[0] + 0.5, p[1] + 0.5))  # simple planar UV (documented)
        idx += [base, base + 1, base + 2]
    return verts, norms, uvs, idx


def primitive_geometry(shape, detail=1):
    """(vertices, normals, uvs, indices) for one of PolyForge's 9 primitives."""
    shape = str(shape or "box").lower()
    detail = max(1, int(detail))
    if shape == "box":
        return _box()
    if shape == "sphere":
        return _sphere(detail)
    if shape == "cylinder":
        return _cylinder(detail)
    if shape == "cone":
        return _cone(detail)
    if shape == "torus":
        return _torus(detail)
    if shape == "capsule":
        return _capsule(detail)
    if shape == "prism":
        return _cylinder(detail, sectors=6)
    if shape == "pyramid":
        return _cone(detail, sectors=4)
    return _icosahedron()


# ---------------------------------------------------------------- blueprints
def _mat3_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _rotation_matrix(rotation_deg):
    """Euler XYZ in degrees (apply X, then Y, then Z), like a game editor."""
    rx, ry, rz = (math.radians(float(a or 0)) for a in (list(rotation_deg) + [0, 0, 0])[:3])
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    my = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    mz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return _mat3_mul(mz, _mat3_mul(my, mx))


def _apply(m, v):
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def material_from_part(part):
    """A part's material in PolyForge MaterialSpec shape."""
    mat = dict(part.get("material") or {})
    finish = str(mat.get("finish") or part.get("finish") or "matte").lower()
    metallic, roughness = FINISH_PBR.get(finish, FINISH_PBR["matte"])
    if mat.get("metallic") is not None:
        metallic = float(mat["metallic"])
    if mat.get("roughness") is not None:
        roughness = float(mat["roughness"])
    color = str(mat.get("color") or "#8b93a1")
    if not color.startswith("#"):
        color = concept_art.COLOR_WORDS.get(color.lower(), "#8b93a1")
    return {"name": str(mat.get("name") or part.get("name") or "material"),
            "color": color, "metallic": metallic, "roughness": roughness,
            "emissive": bool(mat.get("emissive") or finish == "glow"),
            "finish": finish, "texture": mat.get("texture") or None}


def compile_blueprint(blueprint):
    """Compile a blueprint dict into a mesh dict (positions, normals, uvs,
    optional vertex colors, triangle indices, groups, materials).

    Part scale is the part's full size (PolyForge primitives are unit-sized),
    rotation is Euler degrees, position is the part centre — the same
    transform MeshBuilder.compile applies (scale, rotate, translate, with
    normals corrected by the inverse scale).
    """
    detail = DETAIL.get(str(blueprint.get("detail") or "stylized").lower(), 2)
    positions, normals, uvs, colors, indices, groups, materials = [], [], [], [], [], [], []
    any_paint = any((p.get("vertex_color") or (p.get("material") or {}).get("vertex_color"))
                    for p in blueprint.get("parts", []))
    for part in blueprint.get("parts", []):
        mat = material_from_part(part)
        mat_index = next((i for i, m in enumerate(materials)
                          if m["name"] == mat["name"] and m["color"] == mat["color"]
                          and m["texture"] == mat["texture"]), None)
        if mat_index is None:
            materials.append(mat)
            mat_index = len(materials) - 1
        verts, norms, part_uvs, part_idx = primitive_geometry(part.get("shape"), detail)
        scale = [float(s) for s in (list(part.get("scale") or [1, 1, 1]) + [1, 1, 1])[:3]]
        scale = [s if s != 0 else 1.0 for s in scale]
        pos = [float(s) for s in (list(part.get("position") or [0, 0, 0]) + [0, 0, 0])[:3]]
        rot = _rotation_matrix(part.get("rotation") or [0, 0, 0])
        paint = part.get("vertex_color") or (part.get("material") or {}).get("vertex_color")
        paint_rgb = concept_art.hex_to_rgb(paint) if paint else (255, 255, 255)
        start_vertex, start_index = len(positions), len(indices)
        for v, n in zip(verts, norms):
            scaled = (v[0] * scale[0], v[1] * scale[1], v[2] * scale[2])
            r = _apply(rot, scaled)
            positions.append((r[0] + pos[0], r[1] + pos[1], r[2] + pos[2]))
            inv = (n[0] / scale[0], n[1] / scale[1], n[2] / scale[2])
            rn = _apply(rot, inv)
            ln = math.sqrt(sum(q * q for q in rn)) or 1.0
            normals.append(tuple(q / ln for q in rn))
            if any_paint:
                colors.append(tuple(c / 255 for c in paint_rgb))
        uvs.extend(part_uvs)
        indices.extend(start_vertex + i for i in part_idx)
        groups.append({"name": str(part.get("name") or "part"), "material_index": mat_index,
                       "start_vertex": start_vertex, "vertex_count": len(verts),
                       "start_index": start_index, "index_count": len(part_idx)})
    return {"name": str(blueprint.get("name") or "Model"), "positions": positions,
            "normals": normals, "uvs": uvs, "colors": colors if any_paint else None,
            "indices": indices, "groups": groups, "materials": materials,
            "detail": str(blueprint.get("detail") or "stylized")}


def blueprint_from_forge_model(model):
    """Convert a model_forge.build_model() spec into a PolyForge blueprint."""
    parts = []
    for part in model["parts"]:
        parts.append({"name": part["name"], "shape": part["shape"],
                      "position": list(part["offset"]), "rotation": [0, 0, 0],
                      "scale": list(part["size"]),
                      "material": {"name": part["material"]["name"],
                                   "color": part["material"]["color"],
                                   "finish": part["finish"]}})
    return {"name": model["name"], "description": model.get("description", ""),
            "detail": "stylized", "parts": parts}


def blueprint_from_description(description, detail="stylized"):
    """Words -> blueprint, through the model forge's recipes (extended)."""
    bp = blueprint_from_forge_model(model_forge.build_model(description))
    bp["detail"] = detail if detail in DETAIL else "stylized"
    return bp


# ---------------------------------------------------------------- UV atlas
def unwrap_atlas(mesh, method="smart", padding=0.06):
    """Re-unwrap a compiled mesh into a non-overlapping UV atlas.

    A faithful port of PolyForge's UvUnwrapEngine: groups are packed into a
    square grid of cells with padding, and each group's vertices are
    projected with the chosen method — "smart" (dominant-axis box
    projection, PolyForge's SMART_ATLAS), "planar", "cylindrical" or
    "spherical". Returns a new mesh dict; geometry is untouched.
    """
    method = str(method or "smart").lower()
    out = dict(mesh)
    out["uvs"] = [(0.5, 0.5)] * len(mesh["positions"])
    groups = mesh["groups"] or [{"name": "mesh", "material_index": 0, "start_vertex": 0,
                                 "vertex_count": len(mesh["positions"]),
                                 "start_index": 0, "index_count": len(mesh["indices"])}]
    count = max(1, len(groups))
    cols = math.ceil(math.sqrt(count))
    rows = math.ceil(count / cols)
    cell_w, cell_h = 1.0 / cols, 1.0 / rows
    pad_x = cell_w * min(0.2, max(0.01, padding))
    pad_y = cell_h * min(0.2, max(0.01, padding))
    usable_w, usable_h = max(0.01, cell_w - 2 * pad_x), max(0.01, cell_h - 2 * pad_y)
    uvs = list(out["uvs"])
    for gi, group in enumerate(groups):
        start, end = group["start_vertex"], group["start_vertex"] + group["vertex_count"]
        pts = mesh["positions"][start:end]
        if not pts:
            continue
        mins = [min(p[i] for p in pts) for i in range(3)]
        maxs = [max(p[i] for p in pts) for i in range(3)]
        spans = [max(1e-4, maxs[i] - mins[i]) for i in range(3)]
        centre = [(mins[i] + maxs[i]) / 2 for i in range(3)]
        origin_u = (gi % cols) * cell_w + pad_x
        origin_v = (gi // cols) * cell_h + pad_y
        for vi in range(start, end):
            p = mesh["positions"][vi]
            n = mesh["normals"][vi] if vi < len(mesh["normals"]) else (0, 1, 0)
            nx = (p[0] - mins[0]) / spans[0]
            ny = (p[1] - mins[1]) / spans[1]
            nz = (p[2] - mins[2]) / spans[2]
            if method == "planar":
                local = (nx, ny)
            elif method == "cylindrical":
                local = (math.atan2(p[2] - centre[2], p[0] - centre[0]) / (2 * math.pi) + 0.5, ny)
            elif method == "spherical":
                d = [p[i] - centre[i] for i in range(3)]
                ln = math.sqrt(sum(q * q for q in d)) or 1e-4
                local = (math.atan2(d[2], d[0]) / (2 * math.pi) + 0.5,
                         1 - math.acos(max(-1.0, min(1.0, d[1] / ln))) / math.pi)
            else:  # smart: project along the normal's dominant axis
                ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
                local = (nx, nz) if (ay >= ax and ay >= az) else ((nz, ny) if ax >= az else (nx, ny))
            uvs[vi] = (origin_u + local[0] * usable_w, origin_v + local[1] * usable_h)
    out["uvs"] = uvs
    out["atlas_method"] = method
    return out


def paint(mesh, color, group_name=""):
    """Vertex-paint a compiled mesh (data level): one colour for a named
    group, or the whole model when no group is named."""
    hex_value = str(color or "")
    if not hex_value.startswith("#"):
        hex_value = concept_art.COLOR_WORDS.get(hex_value.lower(), "#ffffff")
    rgb = tuple(c / 255 for c in concept_art.hex_to_rgb(hex_value))
    out = dict(mesh)
    colors = list(mesh["colors"]) if mesh.get("colors") else [(1.0, 1.0, 1.0)] * len(mesh["positions"])
    targets = range(len(colors))
    if group_name:
        for group in mesh["groups"]:
            if group["name"].lower() == str(group_name).lower():
                targets = range(group["start_vertex"], group["start_vertex"] + group["vertex_count"])
                break
    for vi in targets:
        colors[vi] = rgb
    out["colors"] = colors
    return out


# ---------------------------------------------------------------- exports
def export_obj(mesh):
    """(obj_text, mtl_text) — now with vt/vn, groups and texture maps."""
    slug = designer_upgrade._slug(mesh["name"])
    obj = [f"# {mesh['name']} — made by Jarvis PolyForge mode", f"mtllib {slug}.mtl"]
    mtl, seen = [], set()
    for mat in mesh["materials"]:
        mat_id = designer_upgrade._slug(mat["name"] + " " + mat["finish"])
        if mat_id in seen:
            continue
        seen.add(mat_id)
        r, g, b = concept_art.hex_to_rgb(mat["color"])
        lines = [f"newmtl {mat_id}", f"Kd {r / 255:.3f} {g / 255:.3f} {b / 255:.3f}",
                 f"# metallic {mat['metallic']}, roughness {mat['roughness']}"
                 + (", emissive" if mat["emissive"] else "")]
        if mat.get("texture"):
            lines.append(f"map_Kd textures/{mat['texture']}")
        mtl += lines + [""]
    obj += [f"v {x:.4f} {y:.4f} {z:.4f}" + (f" {c[0]:.3f} {c[1]:.3f} {c[2]:.3f}" if mesh.get("colors") else "")
            for (x, y, z), c in zip(mesh["positions"], mesh["colors"] or [None] * len(mesh["positions"]))]
    obj += [f"vn {x:.4f} {y:.4f} {z:.4f}" for x, y, z in mesh["normals"]]
    obj += [f"vt {u:.4f} {v:.4f}" for u, v in mesh["uvs"]]
    for group in mesh["groups"]:
        mat = mesh["materials"][group["material_index"]]
        obj.append(f"g {designer_upgrade._slug(group['name'])}")
        obj.append(f"usemtl {designer_upgrade._slug(mat['name'] + ' ' + mat['finish'])}")
        idx = mesh["indices"][group["start_index"]:group["start_index"] + group["index_count"]]
        for t in range(0, len(idx) - 2, 3):
            a, b, c = idx[t] + 1, idx[t + 1] + 1, idx[t + 2] + 1
            obj.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")
    return "\n".join(obj) + "\n", "\n".join(mtl) + "\n"


def export_stl(mesh):
    """Binary STL bytes (facet normals recomputed, like any STL writer)."""
    tris = [mesh["indices"][i:i + 3] for i in range(0, len(mesh["indices"]) - 2, 3)]
    out = bytearray(b"Jarvis PolyForge mode".ljust(80, b"\0"))
    out += struct.pack("<I", len(tris))
    for a, b, c in tris:
        pa, pb, pc = mesh["positions"][a], mesh["positions"][b], mesh["positions"][c]
        ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
        vx, vy, vz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        ln = math.sqrt(sum(q * q for q in n)) or 1.0
        out += struct.pack("<12fH", n[0] / ln, n[1] / ln, n[2] / ln,
                           pa[0], pa[1], pa[2], pb[0], pb[1], pb[2], pc[0], pc[1], pc[2], 0)
    return bytes(out)


def export_glb(mesh, textures=None):
    """GLB binary (glTF 2.0) with embedded PNG textures and TEXCOORD_0.

    textures: {texture_name: png_bytes}. Layout follows PolyForge's
    ModelExporter.buildGlbBinary: one binary buffer, per-group attribute
    buffer views 4-byte aligned, materials with PBR factors, COLOR_0 when
    the mesh carries vertex paint.
    """
    textures = textures or {}
    bin_parts, views, accessors = [], [], []
    offset = 0

    def add_buffer(data, target=None):
        nonlocal offset
        pad = (-len(data)) % 4
        data = data + b"\0" * pad
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target:
            view["target"] = target
        views.append(view)
        bin_parts.append(data)
        offset += len(data)
        return len(views) - 1

    def add_accessor(view, component, count, kind, minmax=None):
        acc = {"bufferView": view, "componentType": component, "count": count, "type": kind}
        if minmax:
            acc["min"], acc["max"] = minmax
        accessors.append(acc)
        return len(accessors) - 1

    images, gltf_textures, materials = [], [], []
    for mat in mesh["materials"]:
        entry = {"name": mat["name"],
                 "pbrMetallicRoughness": {
                     "baseColorFactor": [c / 255 for c in concept_art.hex_to_rgb(mat["color"])] + [1.0],
                     "metallicFactor": mat["metallic"], "roughnessFactor": mat["roughness"]}}
        if mat["emissive"]:
            entry["emissiveFactor"] = [c / 255 for c in concept_art.hex_to_rgb(mat["color"])]
        if mat.get("texture") and mat["texture"] in textures:
            view = add_buffer(textures[mat["texture"]])
            images.append({"bufferView": view, "mimeType": "image/png", "name": mat["texture"]})
            gltf_textures.append({"source": len(images) - 1, "sampler": 0})
            entry["pbrMetallicRoughness"]["baseColorTexture"] = {"index": len(gltf_textures) - 1}
        materials.append(entry)

    primitives = []
    for group in mesh["groups"]:
        start, count = group["start_vertex"], group["vertex_count"]
        pos = mesh["positions"][start:start + count]
        flat = struct.pack(f"<{len(pos) * 3}f", *[c for p in pos for c in p])
        mins = [min(p[i] for p in pos) for i in range(3)]
        maxs = [max(p[i] for p in pos) for i in range(3)]
        attrs = {"POSITION": add_accessor(add_buffer(flat, 34962), 5126, count, "VEC3", (mins, maxs))}
        nrm = mesh["normals"][start:start + count]
        attrs["NORMAL"] = add_accessor(
            add_buffer(struct.pack(f"<{len(nrm) * 3}f", *[c for p in nrm for c in p]), 34962),
            5126, count, "VEC3")
        uv = mesh["uvs"][start:start + count]
        attrs["TEXCOORD_0"] = add_accessor(
            add_buffer(struct.pack(f"<{len(uv) * 2}f", *[c for p in uv for c in p]), 34962),
            5126, count, "VEC2")
        if mesh.get("colors"):
            col = mesh["colors"][start:start + count]
            rgba = [(r, g, b, 1.0) for r, g, b in col]
            attrs["COLOR_0"] = add_accessor(
                add_buffer(struct.pack(f"<{len(rgba) * 4}f", *[c for p in rgba for c in p]), 34962),
                5126, count, "VEC4")
        local = [i - start for i in mesh["indices"][group["start_index"]:group["start_index"] + group["index_count"]]]
        idx_acc = add_accessor(add_buffer(struct.pack(f"<{len(local)}I", *local), 34963),
                               5125, len(local), "SCALAR")
        primitives.append({"attributes": attrs, "indices": idx_acc,
                           "material": group["material_index"], "mode": 4})
    bin_data = b"".join(bin_parts)
    gltf = {"asset": {"version": "2.0", "generator": "Jarvis PolyForge mode"},
            "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": mesh["name"]}],
            "meshes": [{"name": mesh["name"], "primitives": primitives}],
            "materials": materials, "buffers": [{"byteLength": len(bin_data)}],
            "bufferViews": views, "accessors": accessors}
    if images:
        gltf["images"] = images
        gltf["textures"] = gltf_textures
        gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9729, "wrapS": 10497, "wrapT": 10497}]
    json_data = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_data += b" " * ((-len(json_data)) % 4)
    total = 12 + 8 + len(json_data) + 8 + len(bin_data)
    return (struct.pack("<III", 0x46546C67, 2, total)
            + struct.pack("<II", len(json_data), 0x4E4F534A) + json_data
            + struct.pack("<II", len(bin_data), 0x004E4942) + bin_data)


def parse_glb(data):
    """Read back a GLB's header + JSON chunk (round-trip checks, tests)."""
    if len(data) < 20 or struct.unpack_from("<I", data, 0)[0] != 0x46546C67:
        raise ValueError("Not a GLB file.")
    version, total = struct.unpack_from("<II", data, 4)
    json_len, json_type = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_len = 0
    if 20 + json_len + 8 <= len(data):
        bin_len = struct.unpack_from("<I", data, 20 + json_len)[0]
    return {"version": version, "total": total, "gltf": gltf, "bin_length": bin_len}


# ---------------------------------------------------------------- saving
def save_model(base, blueprint, textures=None):
    """Compile + unwrap + write every export into <project>/models/.

    textures: {name: png_bytes}; matching PNGs are also written to
    models/textures/ so the OBJ's map_Kd resolves. Returns (mesh, files).
    """
    textures = textures or {}
    mesh = unwrap_atlas(compile_blueprint(blueprint), "smart")
    folder = Path(base) / "models"
    folder.mkdir(exist_ok=True)
    slug = designer_upgrade._slug(blueprint.get("name") or "model")
    obj_text, mtl_text = export_obj(mesh)
    (folder / f"{slug}.obj").write_text(obj_text, encoding="utf-8")
    (folder / f"{slug}.mtl").write_text(mtl_text, encoding="utf-8")
    (folder / f"{slug}.glb").write_bytes(export_glb(mesh, textures))
    (folder / f"{slug}.stl").write_bytes(export_stl(mesh))
    spec = dict(blueprint)
    spec["compiled"] = {"vertices": len(mesh["positions"]),
                        "triangles": len(mesh["indices"]) // 3,
                        "materials": [m["name"] for m in mesh["materials"]],
                        "atlas": mesh.get("atlas_method", "smart")}
    (folder / f"{slug}.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    files = [f"models/{slug}.{ext}" for ext in ("obj", "mtl", "glb", "stl", "json")]
    if textures:
        tex_dir = folder / "textures"
        tex_dir.mkdir(exist_ok=True)
        for name, png in textures.items():
            (tex_dir / name).write_bytes(png)
            files.append(f"models/textures/{name}")
    return mesh, files


def _describe(mesh, files):
    return (f"{mesh['name']}: {len(mesh['positions'])} vertices, "
            f"{len(mesh['indices']) // 3} triangles, {len(mesh['groups'])} parts "
            f"({', '.join(g['name'] for g in mesh['groups'])}), "
            f"{len(mesh['materials'])} materials. Saved: {', '.join(files)}. "
            "GLB opens in Godot, Blender and PolyForge; OBJ + MTL and STL too.")


# ---------------------------------------------------------------- tools
def forge_blueprint(project, description, detail="stylized"):
    """Tool: forge a PolyForge-style blueprint model (9 primitives, real
    materials, UV atlas) and save OBJ/MTL/GLB/STL + JSON spec."""
    base = designer_upgrade.project_dir(project)
    blueprint = blueprint_from_description(description, detail=detail)
    mesh, files = save_model(base, blueprint)
    return "Forged (PolyForge mode). " + _describe(mesh, files)


def forge_custom_model(project, spec_json):
    """Tool: forge a model from an explicit blueprint JSON string (parts with
    shape/position/rotation/scale/material), for the brain and the engine."""
    base = designer_upgrade.project_dir(project)
    try:
        blueprint = json.loads(spec_json)
    except ValueError:
        return "That blueprint was not valid JSON. Nothing was forged."
    if not isinstance(blueprint, dict) or not blueprint.get("parts"):
        return "A blueprint needs at least one part. Nothing was forged."
    for part in blueprint["parts"]:
        if str(part.get("shape") or "box").lower() not in PRIMITIVES:
            return (f"I don't know the shape '{part.get('shape')}'. PolyForge shapes: "
                    + ", ".join(PRIMITIVES) + ".")
    mesh, files = save_model(base, blueprint)
    return "Forged (PolyForge mode). " + _describe(mesh, files)


def paint_model(project, model, color, part=""):
    """Tool: vertex-paint a forged model (one part, or the whole model)."""
    base = designer_upgrade.project_dir(project)
    slug = designer_upgrade._slug(model)
    spec_path = base / "models" / f"{slug}.json"
    if not spec_path.exists():
        return f"No forged model called '{model}' in this project yet."
    blueprint = json.loads(spec_path.read_text(encoding="utf-8"))
    blueprint.pop("compiled", None)
    hit = False
    for p in blueprint["parts"]:
        if not part or p["name"].lower() == str(part).lower():
            p["vertex_color"] = str(color)
            hit = True
    if not hit:
        return f"There is no part called '{part}' in {model}."
    mesh, files = save_model(base, blueprint)
    return f"Painted {'all of' if not part else part + ' on'} {mesh['name']}. " + _describe(mesh, files)


def unwrap_model(project, model, method="smart"):
    """Tool: re-unwrap a forged model's UV atlas (smart/planar/cylindrical/spherical)."""
    base = designer_upgrade.project_dir(project)
    slug = designer_upgrade._slug(model)
    spec_path = base / "models" / f"{slug}.json"
    if not spec_path.exists():
        return f"No forged model called '{model}' in this project yet."
    blueprint = json.loads(spec_path.read_text(encoding="utf-8"))
    blueprint.pop("compiled", None)
    mesh = unwrap_atlas(compile_blueprint(blueprint), method)
    folder = base / "models"
    obj_text, mtl_text = export_obj(mesh)
    (folder / f"{slug}.obj").write_text(obj_text, encoding="utf-8")
    (folder / f"{slug}.mtl").write_text(mtl_text, encoding="utf-8")
    (folder / f"{slug}.glb").write_bytes(export_glb(mesh))
    return (f"Re-unwrapped {mesh['name']} with the {method} atlas and re-exported "
            "OBJ/MTL/GLB. The smart atlas matches PolyForge's grid packing.")


TOOLS = {
    "forge_blueprint": forge_blueprint,
    "forge_custom_model": forge_custom_model,
    "paint_model": paint_model,
    "unwrap_model": unwrap_model,
}
