"""helpers for building architecture against a hard envelope over the hermes bridge.

paste into the bridge heredoc; the bridge namespace persists between calls.
tested on Blender 5.3 (facade build session).
"""
import bpy, bmesh, math
from mathutils import Vector


def mesh_obj(coll, name, verts, faces):
    """fetch-or-rebuild a named mesh object. a rerun replaces the mesh, no duplicates."""
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    om = bpy.data.meshes.get(name + '_mesh')
    if om:
        bpy.data.meshes.remove(om)
    me = bpy.data.meshes.new(name + '_mesh')
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(); me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def boolean_cut(target, cutter, mesh_name):
    """apply a DIFFERENCE boolean without ops: swap in the evaluated mesh."""
    mod = target.modifiers.new('cut', 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = cutter
    if hasattr(mod, 'solver'):
        mod.solver = 'EXACT'
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
    old = target.data
    target.modifiers.remove(mod)
    target.data = me
    bpy.data.meshes.remove(old)
    me.name = mesh_name
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free(); me.update()
    return target


def prism_vf(poly, z0, z1):
    """extrude a convex CCW xy polygon between two heights -> (verts, faces)."""
    n = len(poly)
    v = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [
        (i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return v, f


def lathe(profile, segs, cx=0.0, cy=0.0):
    """closed-ring lathe from a bottom-up profile [(r, z), ...].
    returns verts, faces, band index per face, cap face index."""
    verts = []
    for (r, z) in profile:
        for j in range(segs):
            a = 2 * math.pi * j / segs
            verts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    faces, band = [], []
    for i in range(len(profile) - 1):
        for j in range(segs):
            j2 = (j + 1) % segs
            faces.append((i * segs + j, i * segs + j2, (i + 1) * segs + j2, (i + 1) * segs + j))
            band.append(i)
    top0 = (len(profile) - 1) * segs
    faces.append(tuple(top0 + j for j in range(segs)))
    band.append(len(profile) - 1)
    return verts, faces, band


def offset_poly(pts, d):
    """outward miter offset of a convex CCW xy polygon.
    NOTE: miters overshoot the nominal offset at corners by up to ~30%; check the envelope."""
    n = len(pts); out = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        d1 = (p1[0] - p0[0], p1[1] - p0[1]); l1 = math.hypot(*d1); d1 = (d1[0] / l1, d1[1] / l1)
        d2 = (p2[0] - p1[0], p2[1] - p1[1]); l2 = math.hypot(*d2); d2 = (d2[0] / l2, d2[1] / l2)
        n1 = (d1[1], -d1[0]); n2 = (d2[1], -d2[0])
        ox1, oy1 = p0[0] + n1[0] * d, p0[1] + n1[1] * d
        ox2, oy2 = p1[0] + n2[0] * d, p1[1] + n2[1] * d
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append((p1[0] + n1[0] * d, p1[1] + n1[1] * d)); continue
        t = ((ox2 - ox1) * d2[1] - (oy2 - oy1) * d2[0]) / den
        out.append((ox1 + d1[0] * t, oy1 + d1[1] * t))
    return out


def wall_frame(A, B, interior=(0.0, 30.0)):
    """wall from A to B in xy -> (unit dir, unit OUTWARD normal, length)."""
    dx, dy = B[0] - A[0], B[1] - A[1]
    L = math.hypot(dx, dy); d = (dx / L, dy / L)
    n = (d[1], -d[0])
    mx, my = (A[0] + B[0]) / 2, (A[1] + B[1]) / 2
    if mx * n[0] + (my - interior[1]) * n[1] < 0:
        n = (-n[0], -n[1])
    return d, n, L


def wbox(verts, faces, A, d, n, u0, u1, o0, o1, z0, z1):
    """box in wall space: u along the wall, o along the outward normal, z up."""
    b = len(verts)
    for u in (u0, u1):
        for o in (o0, o1):
            for z in (z0, z1):
                verts.append((A[0] + d[0] * u + n[0] * o, A[1] + d[1] * u + n[1] * o, z))
    F = [(0, 2, 6, 4), (1, 5, 7, 3), (0, 1, 5, 4), (2, 3, 7, 6), (0, 1, 3, 2), (4, 5, 7, 6)]
    faces += [tuple(b + i for i in f) for f in F]


def envelope_check(coll, env):
    """env = {'x': (min, max), 'y': (min, max), 'z': (min, max)}.
    checks every mesh/text object's world bbox; returns totals and violations."""
    gmin = [1e9] * 3; gmax = [-1e9] * 3; viol = []
    for ob in coll.objects:
        if ob.type not in {'MESH', 'FONT', 'CURVE'}:
            continue
        ws = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        mn = [min(v[i] for v in ws) for i in range(3)]
        mx = [max(v[i] for v in ws) for i in range(3)]
        for i in range(3):
            gmin[i] = min(gmin[i], mn[i]); gmax[i] = max(gmax[i], mx[i])
        if any(mn[i] < env[k][0] - 1e-4 or mx[i] > env[k][1] + 1e-4 for i, k in enumerate('xyz')):
            viol.append((ob.name, [round(x, 3) for x in mn], [round(x, 3) for x in mx]))
    return {'min': [round(v, 3) for v in gmin], 'max': [round(v, 3) for v in gmax], 'violations': viol}


def place_flat(ob, y_front, z_center):
    """place an extruded FONT sign flat facing -Y: front face at y_front, centred on x=0.
    call after any body/size change; returns the measured world bbox."""
    ob.location = (ob.location.x, 0.0, 0.0)
    ob.location.y = y_front + ob.data.extrude
    bpy.context.view_layer.update()
    ws = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    ymin = min(v.y for v in ws)
    zmid = (min(v.z for v in ws) + max(v.z for v in ws)) / 2
    xmid = (min(v.x for v in ws) + max(v.x for v in ws)) / 2
    ob.location.y += (y_front - ymin)
    ob.location.z += (z_center - zmid)
    ob.location.x -= xmid
    bpy.context.view_layer.update()
    ws = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return {'x': (round(min(v.x for v in ws), 2), round(max(v.x for v in ws), 2)),
            'y': (round(min(v.y for v in ws), 2), round(max(v.y for v in ws), 2)),
            'z': (round(min(v.z for v in ws), 2), round(max(v.z for v in ws), 2))}
