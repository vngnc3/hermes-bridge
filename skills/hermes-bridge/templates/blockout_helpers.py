# blockout helpers for the blender bridge. paste into a bridge call (bpy and Vector are
# available; add `from mathutils import Vector` if the call doesn't have it) or copy and edit.
# box_object, fetch_or_create_collection, aim_camera and base_footprint ran on a live 5.3 scene.
# snapshot_camera / restore_camera are not yet exercised live: run a restore readback once before relying on them.
# all values are metres. convert to mm only in the readback.
import bpy
from mathutils import Vector


def fetch_or_create_collection(name, parent):
    """collection by fixed name, linked under parent if not already a child."""
    coll = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if coll.name not in [c.name for c in parent.children]:
        parent.children.link(coll)
    return coll


def replace_object(name):
    """remove an object by name and its mesh if nothing else uses it."""
    old = bpy.data.objects.get(name)
    if old:
        mesh = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def box_object(name, coll, x0, x1, y0, y1, z0, z1):
    """axis-aligned box from world extents. replaces any object with this name. faces wound outward."""
    replace_object(name)
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(v, [], f)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def aim_camera(cam, loc, target):
    """put cam at loc, looking at target (-Z toward target, +Y up). does not touch scene.camera.
    readback check: loc (0,-3.2,1.4) -> target (0,0,0.7) gives rot_x 77.66 deg."""
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def base_footprint(obj, eps=0.02):
    """world-space x/y range of the verts within eps of the object's lowest z.
    call bpy.context.view_layer.update() after any move before reading."""
    wv = [obj.matrix_world @ v.co for v in obj.data.vertices]
    zmin = min(p.z for p in wv)
    low = [p for p in wv if p.z - zmin < eps]
    return dict(n=len(low), zmin=round(zmin, 4),
                xmin=round(min(p.x for p in low), 4), xmax=round(max(p.x for p in low), 4),
                ymin=round(min(p.y for p in low), 4), ymax=round(max(p.y for p in low), 4))


def snapshot_camera(cam):
    """capture pose, lens and the scene camera before a sweep. pass the result to restore_camera."""
    s = bpy.context.scene
    return dict(name=cam.name, loc=cam.location.copy(), rot=cam.rotation_euler.copy(),
                lens=cam.data.lens, scene_camera=s.camera.name if s.camera else None)


def restore_camera(snap):
    cam = bpy.data.objects[snap['name']]
    cam.location = snap['loc']
    cam.rotation_euler = snap['rot']
    cam.data.lens = snap['lens']
    bpy.context.scene.camera = bpy.data.objects[snap['scene_camera']] if snap['scene_camera'] else None
    bpy.context.view_layer.update()
