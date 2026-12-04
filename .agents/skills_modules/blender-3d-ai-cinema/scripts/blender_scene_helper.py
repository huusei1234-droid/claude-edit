"""
Blender 5.3 Headless 3D Blockout & Multi-Camera Reference Generator.
Dùng trực tiếp với:
  blender.exe -b -P blender_scene_helper.py -- --preset k4_living_room --ratio 9:16 --out-dir <dir>
Hoặc kiểm tra nhanh ngoài Blender:
  python -X utf8 blender_scene_helper.py --self-test
"""
import argparse
import json
import math
import os
import sys

PRESETS = ("k4_living_room", "table_consultation", "product_podium")


def parse_args(argv):
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = argv[1:]
    p = argparse.ArgumentParser(description="Blender 3D AI Cinema blockout renderer")
    p.add_argument("--preset", choices=PRESETS, default="k4_living_room")
    p.add_argument("--ratio", choices=("9:16", "16:9"), default="9:16")
    p.add_argument("--out-dir", default=os.path.join(os.getcwd(), "blender_3d_refs"))
    p.add_argument("--self-test", action="store_true")
    return p.parse_args(argv)


def get_resolution(ratio: str):
    return (1080, 1920) if ratio == "9:16" else (1920, 1080)


def run_self_test():
    assert get_resolution("9:16") == (1080, 1920)
    assert get_resolution("16:9") == (1920, 1080)
    assert set(PRESETS) == {"k4_living_room", "table_consultation", "product_podium"}
    print("SELF_TEST_OK")


def render_in_blender(args):
    import bpy

    os.makedirs(args.out_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    engine_ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    for cand in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"):
        if cand in engine_ids:
            scene.render.engine = cand
            break

    rx, ry = get_resolution(args.ratio)
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.16, 0.18, 0.22, 1.0)
        bg.inputs[1].default_value = 0.85

    def make_mat(name, rgba, rough=0.55):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = rough
        return mat

    def add_box(name, loc, scale, mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        obj.data.materials.append(mat)
        return obj

    def add_cyl(name, loc, radius, depth, mat):
        bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.data.materials.append(mat)
        return obj

    def add_character(name, x, y, yaw_deg, shirt_rgba, height=1.64, seated=False):
        mat_skin = make_mat(f"{name}_skin", (0.85, 0.67, 0.56, 1.0), 0.5)
        mat_shirt = make_mat(f"{name}_shirt", shirt_rgba, 0.65)
        mat_pants = make_mat(f"{name}_pants", (0.15, 0.17, 0.22, 1.0), 0.7)

        parent = bpy.data.objects.new(name, None)
        scene.collection.objects.link(parent)
        parent.location = (x, y, 0.0)
        parent.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))

        z_off = -0.35 if seated else 0.0
        parts = [
            add_cyl(f"{name}_LegL", (-0.11, 0, max(0.22, 0.40 + z_off)), 0.08, 0.45 if seated else 0.80, mat_pants),
            add_cyl(f"{name}_LegR", (0.11, 0, max(0.22, 0.40 + z_off)), 0.08, 0.45 if seated else 0.80, mat_pants),
            add_box(f"{name}_Torso", (0, 0, 1.08 + z_off), (0.38, 0.22, 0.56), mat_shirt),
            add_cyl(f"{name}_ArmL", (-0.25, 0.02, 1.06 + z_off), 0.06, 0.50, mat_shirt),
            add_cyl(f"{name}_ArmR", (0.25, 0.02, 1.06 + z_off), 0.06, 0.50, mat_shirt),
        ]
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.125, location=(0, 0, height - 0.14 + z_off))
        head = bpy.context.active_object
        head.name = f"{name}_Head"
        head.data.materials.append(mat_skin)
        parts.append(head)
        parts.append(add_box(f"{name}_Nose", (0, 0.13, height - 0.14 + z_off), (0.04, 0.06, 0.04), mat_skin))
        for p in parts:
            p.parent = parent
        return parent

    m_floor = make_mat("WoodFloor", (0.34, 0.22, 0.13, 1.0), 0.45)
    m_wall = make_mat("CreamWall", (0.86, 0.83, 0.77, 1.0), 0.85)
    m_sofa = make_mat("SofaBeige", (0.72, 0.67, 0.59, 1.0), 0.80)
    m_table = make_mat("CoffeeTable", (0.22, 0.14, 0.09, 1.0), 0.30)
    m_rug = make_mat("Rug", (0.55, 0.52, 0.48, 1.0), 0.95)
    m_podium = make_mat("Podium", (0.90, 0.88, 0.84, 1.0), 0.25)
    m_box = make_mat("ProductBox", (0.14, 0.52, 0.46, 1.0), 0.30)

    add_box("Floor", (0, 0, -0.05), (6.0, 6.0, 0.10), m_floor)
    add_box("BackWall", (0, 2.8, 1.5), (6.0, 0.15, 3.0), m_wall)
    add_box("LeftWall", (-2.9, 0, 1.5), (0.15, 6.0, 3.0), m_wall)
    add_box("RightWall", (2.9, 0, 1.5), (0.15, 6.0, 3.0), m_wall)

    bpy.ops.object.light_add(type="AREA", location=(-2.4, 0.6, 2.1))
    key_l = bpy.context.active_object
    key_l.data.energy = 320
    key_l.data.size = 1.6
    key_l.data.color = (1.0, 0.92, 0.78)
    key_l.rotation_euler = (math.radians(55), 0, math.radians(-90))

    bpy.ops.object.light_add(type="AREA", location=(0.2, -1.8, 2.5))
    fill_l = bpy.context.active_object
    fill_l.data.energy = 190
    fill_l.data.size = 2.4
    fill_l.data.color = (0.88, 0.93, 1.0)
    fill_l.rotation_euler = (math.radians(45), 0, 0)

    cameras = []
    if args.preset == "k4_living_room":
        add_box("Rug", (0, 0.4, 0.01), (2.6, 2.0, 0.02), m_rug)
        add_box("SofaBase", (0, 1.75, 0.22), (2.4, 0.88, 0.44), m_sofa)
        add_box("SofaBack", (0, 2.12, 0.58), (2.4, 0.16, 0.72), m_sofa)
        add_box("CoffeeTableTop", (0, 0.45, 0.42), (1.25, 0.68, 0.05), m_table)
        add_box("CoffeeTableLegs", (0, 0.45, 0.20), (1.05, 0.50, 0.38), m_table)
        add_character("CharA", -0.85, 0.55, -100.0, (0.58, 0.18, 0.22, 1.0), height=1.60)
        add_character("CharB", 0.78, 0.30, 78.0, (0.20, 0.42, 0.65, 1.0), height=1.64)
        cameras = [
            ("01_WS_toan", (-0.15, -2.55, 1.38), (0.0, 0.75, 1.05), 28),
            ("02_OTS_trai_sang_phai", (-1.35, 0.95, 1.48), (0.75, 0.30, 1.35), 42),
            ("03_OTS_phai_sang_trai", (1.28, 0.70, 1.50), (-0.80, 0.55, 1.32), 42),
        ]
    elif args.preset == "table_consultation":
        add_box("DeskTop", (0, 0.15, 0.74), (1.55, 0.78, 0.05), m_table)
        add_box("DeskBase", (0, 0.15, 0.36), (1.35, 0.60, 0.72), m_table)
        add_character("Consultant", 0.0, 0.78, 180.0, (0.92, 0.94, 0.97, 1.0), height=1.62, seated=True)
        cameras = [
            ("01_MS_ngoi_ban", (0.0, -1.65, 1.18), (0.0, 0.55, 1.02), 38),
            ("02_CU_mat_ban", (0.35, -1.15, 1.22), (0.0, 0.45, 0.96), 50),
        ]
    else:
        add_cyl("Podium", (0, 0, 0.35), 0.45, 0.70, m_podium)
        add_box("ProductPlaceholder", (0, 0, 0.86), (0.14, 0.08, 0.24), m_box)
        cameras = [
            ("01_FRONT", (0.0, -1.15, 0.92), (0.0, 0.0, 0.84), 45),
            ("02_HERO_45", (0.75, -0.85, 1.05), (0.0, 0.0, 0.84), 50),
            ("03_TOP_ANGLE", (0.0, -0.65, 1.48), (0.0, 0.0, 0.82), 40),
        ]

    rendered = []
    for cname, loc, tgt_xyz, lens in cameras:
        cam_data = bpy.data.cameras.new(cname)
        cam_data.lens = lens
        cam_obj = bpy.data.objects.new(cname, cam_data)
        scene.collection.objects.link(cam_obj)
        cam_obj.location = loc

        bpy.ops.object.empty_add(location=tgt_xyz)
        tgt = bpy.context.active_object
        cns = cam_obj.constraints.new(type="TRACK_TO")
        cns.target = tgt
        cns.track_axis = "TRACK_NEGATIVE_Z"
        cns.up_axis = "UP_Y"

        out_path = os.path.join(args.out_dir, f"{args.preset}_{cname}_{args.ratio.replace(':', 'x')}.png")
        scene.camera = cam_obj
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        rendered.append({"camera": cname, "lens_mm": lens, "file": out_path})

    manifest = {
        "preset": args.preset,
        "ratio": args.ratio,
        "engine": scene.render.engine,
        "resolution": [rx, ry],
        "renders": rendered,
    }
    manifest_path = os.path.join(args.out_dir, "camera_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print("BLENDER_MANIFEST:", manifest_path)


if __name__ == "__main__":
    args = parse_args(sys.argv)
    if args.self_test:
        run_self_test()
    else:
        render_in_blender(args)
