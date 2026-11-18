"""Generic military-base kit for the raptor film: perimeter fences, guard towers, floodlights, the
main gate, sandbags, vehicles, hangars, aircraft, the command bunker, barracks, radar, soldiers
with rifles, and the command centre's consoles, screens, beacons, blast door and generators.
Shapes and markings are generic: no real insignia, unit badges or base names."""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

from studio.assets import characters, vehicles
from studio.assets.meshes import merged_boxes
from studio.blender.primitives import add_noise, box, clear_keys, cone, cylinder, empty, ico, key, multi_box, multi_shape, parent, set_interp, text


# ----- lights and glows ------------------------------------------------------------------------
def light(ctx, name, kind, loc, energy, colour=(1.0, 0.95, 0.85), size=0.4, target=None, angle=60.0, tag=None):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = colour
    if kind == "AREA":
        data.size = size
    else:
        data.shadow_soft_size = size
    if kind == "SPOT":
        data.spot_size = math.radians(angle)
        data.spot_blend = 0.45
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    if target is not None:
        obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    ctx.link(obj)
    if tag:
        ctx.tag(tag, obj)
    return obj


def glow_material(name, rgb, strength, alpha):
    """Semi-transparent emission for light beams."""
    material = bpy.data.materials.get(name)
    if material is not None:
        return material
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*rgb, 1.0)
    emit.inputs["Strength"].default_value = strength
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = alpha
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(emit.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    material.surface_render_method = "BLENDED"
    return material


def beam(ctx, name, origin, target, radius=6.0, strength=1.2, alpha=0.06):
    """A soft cone of light from `origin` towards `target` (searchlights and floodlights at night)."""
    length = (Vector(target) - Vector(origin)).length
    obj = cone(ctx, name, radius, length, (0, 0, 0), glow_material("beam glow", (1.0, 0.96, 0.86), strength, alpha), segments=16, anchor="base", tip=0.3)
    obj.location = origin
    obj.rotation_euler = (Vector(origin) - Vector(target)).to_track_quat("-Z", "Y").to_euler()
    obj.visible_shadow = False
    ctx.tag("beams", obj)
    return obj


def beacon(ctx, name, loc, colour="emergency_red", rate=1.0, start=0.0, end=None, strength=12.0, lamp=40.0):
    """A warning beacon that pulses softly (never a hard on/off strobe) with a weak light of its own."""
    material = ctx.palette.emissive(f"{name} glow", colour, strength)
    base = cylinder(ctx, f"{name}.base", 0.12, 0.08, loc, ctx.mat("black"), segments=10, anchor="base")
    dome = ico(ctx, name, 0.11, (loc[0], loc[1], loc[2] + 0.14), material, subdiv=1, smooth=True)
    parent(dome, base)
    dome.location = (0.0, 0.0, 0.14)
    socket = material.node_tree.nodes["Emission"].inputs["Strength"] if "Emission" in material.node_tree.nodes else None
    bulb = light(ctx, f"{name}.light", "POINT", (loc[0], loc[1], loc[2] + 0.3), lamp, ctx.palette.colour(colour), size=0.2, tag="beacon_lights") if lamp else None
    f0 = ctx.frame(start)
    f1 = ctx.frames if end is None else ctx.frame(end)
    step = max(2, round(ctx.fps / rate / 4))
    for f in range(1, ctx.frames + 1, step):
        on = f0 <= f <= f1
        level = (0.5 + 0.5 * math.sin(math.tau * rate * (f - f0) / ctx.fps)) if on else 0.0
        if socket is not None:
            socket.default_value = strength * (0.15 + 0.85 * level) if on else 0.0
            socket.keyframe_insert("default_value", frame=f)
        if bulb is not None:
            key(bulb.data, "energy", f, lamp * level)
    ctx.tag("beacons", dome)
    return dome


# ----- perimeter -------------------------------------------------------------------------------
def fence(ctx, name, start, end, height=3.4, gap=3.5, down=()):
    """Chain-link fence with barbed wire between two points on one axis. `down` lists (from, to)
    fractions of its length that have collapsed flat outwards."""
    (x0, y0), (x1, y1) = start, end
    along_x = abs(x1 - x0) >= abs(y1 - y0)
    length = abs(x1 - x0) if along_x else abs(y1 - y0)
    n = max(1, round(length / gap))
    posts, panels = [], []
    for i in range(n + 1):
        u = i / n
        if any(a <= u <= b for a, b in down):
            continue
        px, py = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        posts.append(((px, py, height / 2), (0.09, 0.09, height + 0.2), 0))
        posts.append(((px, py, height + 0.25), (0.06, 0.06, 0.6), 0))
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        mid = (u0 + u1) / 2
        cx, cy = x0 + (x1 - x0) * mid, y0 + (y1 - y0) * mid
        seg = length / n
        if any(a <= mid <= b for a, b in down):
            size = (seg, height, 0.03) if along_x else (height, seg, 0.03)
            off = (0.0, height / 2 + 0.2) if along_x else (height / 2 + 0.2, 0.0)
            panels.append(((cx + off[0], cy + off[1], 0.05), size, 1))
            continue
        panels.append(((cx, cy, height / 2), (seg, 0.025, height) if along_x else (0.025, seg, height), 1))
        for z in (height + 0.15, height + 0.35, height + 0.55):
            panels.append(((cx, cy, z), (seg, 0.02, 0.02) if along_x else (0.02, seg, 0.02), 0))
    wire = ctx.mat("wire", roughness=0.5, metallic=0.6)
    mesh = ctx.mat("fence_mesh", roughness=0.6, metallic=0.4, alpha=0.18)
    return merged_boxes(ctx, name, posts + panels, [wire, mesh])


def guard_tower(ctx, name, loc, height=8.0, rot=0.0, searchlight=False, target=None, lit=False, beam_alpha=0.0):
    x, y, z = loc
    steel, cabin, glass, roof = ctx.mat("army_dark", roughness=0.7), ctx.mat("concrete_mil", roughness=0.8), ctx.mat("glass_mil", roughness=0.2), ctx.mat("steel_mil", roughness=0.6)
    boxes = [((sx * 1.3, sy * 1.3, height / 2), (0.25, 0.25, height), 0) for sx in (-1, 1) for sy in (-1, 1)]
    boxes += [((0, sy * 1.3, height * f), (2.6, 0.12, 0.12), 0) for sy in (-1, 1) for f in (0.3, 0.6)]
    boxes += [((0, 0, height + 0.15), (3.4, 3.4, 0.3), 3), ((0, 0, height + 0.85), (3.2, 3.2, 1.1), 1), ((0, 0, height + 1.85), (3.2, 3.2, 0.9), 2)]
    boxes += [((0, 0, height + 1.4), (3.25, 3.25, 0.06), 0), ((0, 0, height + 2.45), (3.8, 3.8, 0.3), 3)]
    tower = multi_box(ctx, name, boxes, [steel, cabin, glass, roof], (x, y, z), (0, 0, rot))
    if searchlight:
        head = ctx.palette.emissive(f"{name} lamp", "lamp_white", 8.0 if lit else 0.0)
        parent(box(ctx, f"{name}.lamp", (0.6, 0.6, 0.6), (0.0, 0.0, height + 2.85), head), tower)  # falls with the tower
        if lit and target is not None:
            light(ctx, f"{name}.spot", "SPOT", (x, y, z + height + 2.9), 60000.0, target=target, angle=18.0, tag="searchlights")
            if beam_alpha:
                beam(ctx, f"{name}.beam", (x, y, z + height + 2.9), target, radius=7.0, alpha=beam_alpha)
    ctx.tag("towers", tower)
    return tower


def floodlight(ctx, name, loc, target, on=True, height=14.0, energy=250000.0, beam_alpha=0.0):
    """A mast with a bank of lamps aimed at `target`, lighting the ground with a real spot light."""
    x, y, z = loc
    lamp = ctx.palette.emissive(f"{name} lamps", "lamp_white", 14.0 if on else 0.0)
    head = Vector(target) - Vector((x, y, z + height))
    facing = math.atan2(head.x, head.y)
    bank = [((dx, 0.0, dz), (0.7, 0.3, 0.6), 1) for dx in (-0.8, 0.0, 0.8) for dz in (-0.4, 0.35)]
    multi_box(ctx, f"{name}.mast", [((0, 0, height / 2), (0.35, 0.35, height), 0), ((0, 0, 0.5), (1.6, 1.6, 1.0), 0)], [ctx.mat("army_dark", roughness=0.7)], (x, y, z))
    heads = multi_box(ctx, f"{name}.bank", bank + [((0, -0.2, 0.0), (2.6, 0.12, 1.5), 0)], [ctx.mat("army_dark", roughness=0.7), lamp], (x, y, z + height), (0, 0, -facing))
    ctx.tag("floodlights", heads)
    ctx.tag("base_lights", lamp)
    if on:
        spot = light(ctx, f"{name}.spot", "SPOT", (x, y, z + height + 0.2), energy, target=target, angle=55.0, tag="flood_spots")
        ctx.tag("base_lights", spot)
        if beam_alpha:
            beam(ctx, f"{name}.beam", (x, y, z + height + 0.2), target, radius=18.0, alpha=beam_alpha)
    return heads


def gate(ctx, name, loc, width=16.0, fall_at=None, fallen=False, sign=True):
    """The main gate on a fence along X: two leaves, a guard booth and a barrier arm. The leaves
    topple inwards (towards -Y) at `fall_at` or lie flat when `fallen`."""
    x, y, z = loc
    frame, mesh = ctx.mat("army_dark", roughness=0.6), ctx.mat("fence_mesh", roughness=0.6, metallic=0.4, alpha=0.18)
    leaves = []
    for side in (-1, 1):
        hinge = empty(ctx, f"{name}.hinge{side}", (x + side * width / 4, y, z))
        leaf = multi_box(ctx, f"{name}.leaf{side}", [((0, 0, 1.8), (width / 2 - 0.2, 0.04, 3.4), 1), ((0, 0, 0.1), (width / 2, 0.14, 0.14), 0), ((0, 0, 3.5), (width / 2, 0.14, 0.14), 0), ((0, 0, 1.8), (width / 2, 0.08, 0.1), 0)] + [((dx, 0, 1.8), (0.12, 0.12, 3.5), 0) for dx in (-width / 4 + 0.06, width / 4 - 0.06)], [frame, mesh])
        parent(leaf, hinge)
        if fallen:
            hinge.rotation_euler = (math.radians(-88), 0.0, math.radians(side * 4))
        elif fall_at is not None:
            f0 = ctx.frame(fall_at) + (0 if side < 0 else 4)
            key(hinge, "rotation_euler", f0, (0.0, 0.0, 0.0))
            key(hinge, "rotation_euler", f0 + 5, (math.radians(-12), 0.0, math.radians(side * 2)))
            key(hinge, "rotation_euler", f0 + 16, (math.radians(-88), 0.0, math.radians(side * 4)))
            set_interp(hinge, "QUAD", "EASE_IN")
        leaves.append(hinge)
        ctx.tag("gate", leaf)
    booth = multi_box(ctx, f"{name}.booth", [((0, 0, 1.4), (3.0, 2.6, 2.8), 0), ((0, 0, 1.9), (3.06, 2.66, 0.9), 1), ((0, 0, 2.95), (3.6, 3.2, 0.3), 2)], [ctx.mat("concrete_mil", roughness=0.8), ctx.mat("glass_mil", roughness=0.2), ctx.mat("steel_mil")], (x + width / 2 + 3.5, y - 4.0, z))
    arm = multi_box(ctx, f"{name}.arm", [((k * 0.8 + 0.4, 0, 1.0), (0.8, 0.12, 0.12), k % 2) for k in range(9)] + [((0, 0, 0.5), (0.3, 0.3, 1.0), 2)], [ctx.mat("warning_red", roughness=0.5), ctx.mat("white"), ctx.mat("army_dark")], (x + width / 2 + 1.0, y - 7.0, z), (0, 0, math.pi))
    if sign:
        board = box(ctx, f"{name}.sign", (5.0, 0.12, 1.6), (x + width / 2 + 3.5, y + 1.2, z + 2.6), ctx.mat("warning_red", roughness=0.5))
        text(ctx, f"{name}.words", "RESTRICTED AREA", 0.42, ctx.mat("white"), (x + width / 2 + 3.5, y + 1.3, z + 2.75), (math.pi / 2, 0, math.pi), weight=0.01)
        text(ctx, f"{name}.words2", "USE OF FORCE AUTHORISED", 0.24, ctx.mat("white"), (x + width / 2 + 3.5, y + 1.3, z + 2.2), (math.pi / 2, 0, math.pi), weight=0.005)
        ctx.tag("gate", board)
    ctx.anchor(name, (x, y, z + 2.0))
    return leaves, booth, arm


def sandbags(ctx, name, start, end, height=1.1, z=0.0):
    """A wall of staggered sandbags between two points."""
    a, b = Vector((start[0], start[1], 0.0)), Vector((end[0], end[1], 0.0))
    length = (b - a).length
    rows = max(1, round(height / 0.22))
    boxes = []
    for r in range(rows):
        count = max(1, round(length / 0.62))
        offset = 0.31 if r % 2 else 0.0
        for i in range(count):
            px = -length / 2 + (i + 0.5) * length / count + offset
            if abs(px) > length / 2:
                continue
            boxes.append(((px + ctx.rng.uniform(-0.04, 0.04), ctx.rng.uniform(-0.04, 0.04), 0.11 + r * 0.2), (0.6 * ctx.rng.uniform(0.92, 1.05), 0.42, 0.2 * ctx.rng.uniform(0.9, 1.1)), ctx.rng.randrange(2)))
    mid = (a + b) / 2
    wall = multi_box(ctx, name, boxes, [ctx.mat("sandbag", roughness=0.95), ctx.mat("sandbag_dark", roughness=0.95)], (mid.x, mid.y, z), (0, 0, math.atan2(b.y - a.y, b.x - a.x)), bevel=0.09)
    ctx.tag("sandbags", wall)
    return wall


# ----- vehicles --------------------------------------------------------------------------------
def _wheels(ctx, name, positions, radius=0.48, width=0.36, burnt=False):
    tyre = ctx.mat("charred" if burnt else "black", roughness=0.9)
    return multi_shape(ctx, name, [], [((x, y, radius), radius, width, "x", 0) for x, y in positions], [tyre])


def _vehicle_root(ctx, name, loc, rot):
    root = empty(ctx, name, loc, (0, 0, rot))
    ctx.objects[name] = root
    return root


def humvee(ctx, name, loc, rot=0.0, colour="army_tan", turret=True, lit=False, doors_open=False, burnt=False):
    """Generic light utility vehicle (faces local +Y); `burnt` leaves a charred, glassless shell."""
    root = _vehicle_root(ctx, name, loc, rot)
    paint = ctx.mat("charred" if burnt else colour, roughness=0.7 if not burnt else 0.95)
    glass = ctx.mat("charred" if burnt else "glass_mil", roughness=0.2)
    dark = ctx.mat("army_dark", roughness=0.7)
    body = [((0, 0.0, 1.0), (2.2, 4.6, 0.75), 0), ((0, 1.55, 1.48), (2.1, 1.5, 0.3), 0), ((0, -0.4, 1.75), (2.1, 2.2, 0.8), 0), ((0, -1.85, 1.5), (2.15, 0.9, 0.3), 0)]
    body += [((0, 0.72, 1.78), (1.9, 0.06, 0.55), 1)]
    if not doors_open:
        body += [((sx * 1.06, -0.4, 1.78), (0.04, 1.8, 0.5), 1) for sx in (-1, 1)]
    body += [((0, 2.32, 1.05), (2.0, 0.12, 0.5), 2)]
    if turret:
        body += [((0, -0.5, 2.25), (1.1, 1.1, 0.22), 2), ((0, -0.2, 2.6), (0.9, 0.08, 0.5), 2), ((0, 0.35, 2.55), (0.1, 1.1, 0.1), 2)]
    shell = multi_box(ctx, f"{name}.body", body, [paint, glass, dark], bevel=0.05)
    parent(shell, root)
    wheels = _wheels(ctx, f"{name}.wheels", [(sx * 1.0, sy) for sx in (-1, 1) for sy in (1.5, -1.5)], burnt=burnt)
    parent(wheels, root)
    if doors_open:
        for side in (-1, 1):
            door = box(ctx, f"{name}.door{side}", (0.06, 1.0, 0.9), (0, 0, 0), paint)
            parent(door, root)
            door.location = (side * 1.45, 0.1, 1.5)
            door.rotation_euler = (0.0, 0.0, side * math.radians(55))
    if lit and not burnt:
        lamps = multi_box(ctx, f"{name}.lamps", [((sx * 0.75, 2.39, 1.1), (0.3, 0.04, 0.18), 0) for sx in (-1, 1)], [ctx.palette.emissive(f"{name} headlamps", "lamp_white", 8.0)])
        parent(lamps, root)
    ctx.tag("vehicles", shell)
    return root


def mrap(ctx, name, loc, rot=0.0, colour="army_tan", lit=False, burnt=False):
    """Generic mine-resistant armoured truck with a roof gun (faces local +Y)."""
    root = _vehicle_root(ctx, name, loc, rot)
    paint = ctx.mat("charred" if burnt else colour, roughness=0.7 if not burnt else 0.95)
    glass = ctx.mat("charred" if burnt else "glass_mil", roughness=0.2)
    dark = ctx.mat("army_dark", roughness=0.7)
    body = [((0, 0.0, 1.35), (2.5, 6.4, 0.9), 0), ((0, 2.35, 2.05), (2.4, 1.6, 0.9), 0), ((0, -0.8, 2.35), (2.5, 4.0, 1.5), 0), ((0, 1.62, 2.45), (2.2, 0.06, 0.6), 1)]
    body += [((sx * 1.26, -0.2, 2.5), (0.04, 1.4, 0.45), 1) for sx in (-1, 1)]
    body += [((0, -0.8, 3.25), (1.2, 1.2, 0.3), 2), ((0, -0.4, 3.7), (1.0, 0.08, 0.6), 2), ((0, 0.25, 3.6), (0.12, 1.4, 0.12), 2), ((0, 3.25, 1.2), (2.4, 0.2, 0.6), 2)]
    shell = multi_box(ctx, f"{name}.body", body, [paint, glass, dark], bevel=0.06)
    parent(shell, root)
    wheels = _wheels(ctx, f"{name}.wheels", [(sx * 1.15, sy) for sx in (-1, 1) for sy in (2.1, -0.6, -2.3)], radius=0.6, width=0.45, burnt=burnt)
    parent(wheels, root)
    if lit and not burnt:
        lamps = multi_box(ctx, f"{name}.lamps", [((sx * 0.9, 3.36, 1.6), (0.32, 0.04, 0.2), 0) for sx in (-1, 1)], [ctx.palette.emissive(f"{name} headlamps", "lamp_white", 8.0)])
        parent(lamps, root)
    ctx.tag("vehicles", shell)
    return root


def army_truck(ctx, name, loc, rot=0.0, colour="army_green", cover=True, burnt=False):
    """Generic cargo truck with a canvas-covered bed (faces local +Y)."""
    root = _vehicle_root(ctx, name, loc, rot)
    paint = ctx.mat("charred" if burnt else colour, roughness=0.75 if not burnt else 0.95)
    canvas = ctx.mat("charred" if burnt else "canvas_mil", roughness=0.95)
    glass = ctx.mat("charred" if burnt else "glass_mil", roughness=0.2)
    body = [((0, 2.6, 1.6), (2.4, 1.9, 1.6), 0), ((0, 3.56, 2.05), (2.1, 0.06, 0.6), 2), ((0, 3.3, 1.0), (2.3, 0.6, 0.6), 0), ((0, -0.9, 1.3), (2.5, 5.0, 0.4), 0)]
    body += [((sx * 1.2, -0.9, 1.9), (0.08, 5.0, 0.8), 0) for sx in (-1, 1)]
    if cover and not burnt:
        body += [((0, -0.9, 2.65), (2.5, 5.0, 1.5), 1)]
    shell = multi_box(ctx, f"{name}.body", body, [paint, canvas, glass], bevel=0.05)
    parent(shell, root)
    wheels = _wheels(ctx, f"{name}.wheels", [(sx * 1.1, sy) for sx in (-1, 1) for sy in (2.6, -1.2, -2.6)], radius=0.55, width=0.4, burnt=burnt)
    parent(wheels, root)
    ctx.tag("vehicles", shell)
    return root


def fighter(ctx, name, loc, rot=0.0):
    """Generic single-seat jet on the ground (faces local +Y)."""
    grey, dark, glass = ctx.mat("jet_grey", roughness=0.5), ctx.mat("army_dark", roughness=0.6), ctx.mat("glass_mil", roughness=0.15)
    boxes = [((0, 0, 1.9), (1.5, 14.0, 1.3), 0), ((0, 4.6, 2.75), (0.8, 2.6, 0.6), 2), ((0, -7.3, 1.9), (1.1, 0.8, 1.0), 1)]
    boxes += [((0, -0.5 - k * 0.7, 1.75), (3.2 + k * 1.5, 0.7, 0.12), 0) for k in range(5)]
    boxes += [((0, -5.6, 1.9), (5.0, 1.2, 0.1), 0), ((0, -5.6, 3.6), (0.12, 1.8, 2.4), 0)]
    boxes += [((sx * 0.3, sy, 0.75), (0.25, 0.25, 1.4), 1) for sx in (-1, 1) for sy in (-1.5,)] + [((0, 4.5, 0.75), (0.2, 0.2, 1.4), 1)]
    obj = multi_box(ctx, name, boxes, [grey, dark, glass], loc, (0, 0, rot), bevel=0.05)
    nose = cone(ctx, f"{name}.nose", 0.68, 2.4, (0, 0, 0), grey, segments=10, rot=(-math.pi / 2, 0, 0))
    parent(nose, obj)
    nose.location = (0.0, 7.0, 1.9)
    ctx.tag("aircraft", obj)
    return obj


def transport(ctx, name, loc, rot=0.0):
    """Generic four-engine military transport on the ground (faces local +Y)."""
    paint, dark, glass = ctx.mat("transport_grey", roughness=0.6), ctx.mat("army_dark", roughness=0.6), ctx.mat("glass_mil", roughness=0.15)
    boxes = [((0, 0, 3.2), (4.2, 26.0, 4.0), 0), ((0, 13.4, 3.0), (3.6, 1.6, 3.2), 0), ((0, 13.8, 4.1), (3.0, 1.0, 0.8), 2), ((0, -12.0, 4.4), (2.6, 4.0, 2.2), 0)]
    boxes += [((0, 2.0, 5.4), (38.0, 3.6, 0.45), 0), ((0, -13.0, 8.4), (0.4, 3.6, 6.0), 0), ((0, -14.0, 11.2), (12.0, 2.6, 0.3), 0)]
    boxes += [((sx, 3.6, 4.9), (1.0, 3.2, 1.1), 1) for sx in (-14.0, -8.0, 8.0, 14.0)]
    boxes += [((sx, 5.3, 4.9), (0.2, 0.1, 3.6), 1) for sx in (-14.0, -8.0, 8.0, 14.0)]
    boxes += [((sx * 2.0, sy, 0.7), (0.5, 0.9, 1.4), 1) for sx in (-1, 1) for sy in (0.0, -2.0)] + [((0, 11.0, 0.7), (0.4, 0.8, 1.4), 1)]
    obj = multi_box(ctx, name, boxes, [paint, dark, glass], loc, (0, 0, rot), bevel=0.1)
    ctx.tag("aircraft", obj)
    return obj


def helicopter(ctx, name, loc, rot=0.0, searchlight=False, lit=True, spinning=True):
    """The shared helicopter in army green; `spinning=False` parks it with its rotors still."""
    root = vehicles.helicopter(ctx, name, loc, rot, searchlight=searchlight, lit=lit)
    body = ctx.collection.objects.get(f"{name}.body")
    if body is not None:
        body.material_slots[0].material = ctx.mat("army_green", roughness=0.6)
    if not spinning:
        for part in (f"{name}.rotor", f"{name}.tail_rotor"):
            obj = ctx.collection.objects.get(part)
            if obj is not None:
                obj.animation_data_clear()
    return root


# ----- buildings -------------------------------------------------------------------------------
def hangar(ctx, name, loc, size=(46.0, 40.0, 16.0), rot=0.0, door_open=0.0, damage=0, lit=False):
    """A big hangar with its doors on the local -Y face. `damage` 1 tears the doors and punches holes in
    the roof; 2 also drops part of the roof."""
    w, d, h = size
    wall, door, roof, dark = ctx.mat("hangar_grey", roughness=0.7, metallic=0.2), ctx.mat("hangar_door", roughness=0.6, metallic=0.3), ctx.mat("steel_mil", roughness=0.6, metallic=0.3), ctx.mat("charred", roughness=0.95)
    inside = ctx.palette.emissive(f"{name} inside", "lamp_warm", 2.0) if lit else ctx.mat("hangar_dark", roughness=0.9)
    boxes = [((-w / 2 + 0.4, 0, h / 2), (0.8, d, h), 0), ((w / 2 - 0.4, 0, h / 2), (0.8, d, h), 0), ((0, d / 2 - 0.4, h / 2), (w, 0.8, h), 0)]
    steps = 7
    for k in range(steps):  # a low curved roof from stepped slabs
        u = (k + 0.5) / steps
        boxes.append(((-w / 2 + w * u, 0, h + 3.5 * math.sin(math.pi * u)), (w / steps + 0.3, d + 0.6, 0.6), 2))
    boxes += [((0, -d / 2 + 1.5, h - 1.0), (w, 0.6, 2.0), 0), ((0, 0.5, 0.06), (w - 1.6, d - 2.0, 0.12), 4)]
    leaves = 6
    for k in range(leaves):
        lw = w / leaves
        x = -w / 2 + lw * (k + 0.5)
        shift = door_open * (w / 2) * (1 if x > 0 else -1)
        if damage and k == 2:
            boxes.append(((x + shift, -d / 2 - 1.5, 0.6), (lw, (h - 2) * 0.9, 0.4), 1))  # torn off, lying flat
            continue
        if damage and k == 3:
            continue
        boxes.append(((x + shift * (k not in (2, 3)), -d / 2 + 0.3, (h - 2.0) / 2), (lw - 0.1, 0.4, h - 2.0), 1))
    if damage:
        for hx, hy in ((-0.2, 0.1), (0.25, -0.2), (0.05, 0.3)):
            boxes.append(((w * hx, d * hy, h + 3.6), (w * 0.12, d * 0.14, 0.7), 3))
    if damage >= 2:
        boxes = [b for b in boxes if not (b[2] == 2 and b[0][0] > w * 0.15)]
        boxes.append(((w * 0.32, 0, h * 0.35), (w * 0.36, d * 0.8, 0.8), 2))
    obj = multi_box(ctx, name, boxes, [wall, door, roof, dark, inside], loc, (0, 0, rot), bevel=0.05)
    ctx.tag("hangars", obj)
    return obj


def bunker(ctx, name, loc, rot=0.0, lit=True, emergency=False):
    """The command bunker: a low, heavy concrete block with slit windows, an earth berm, antennas and dishes."""
    x, y, z = loc
    concrete, dark, berm, steel = ctx.mat("concrete_mil", roughness=0.85), ctx.mat("concrete_dark", roughness=0.9), ctx.mat("desert_sand", roughness=1.0), ctx.mat("steel_mil", roughness=0.5, metallic=0.4)
    window = ctx.palette.emissive(f"{name} windows", "emergency_red" if emergency else "lamp_warm", 3.5 if lit else 0.0)
    boxes = [((0, 0, 4.0), (44.0, 28.0, 8.0), 0), ((0, 0, 8.4), (41.0, 25.0, 0.8), 1), ((0, -14.4, 2.2), (7.0, 1.2, 4.4), 1)]
    boxes += [((wx, -14.06, 5.6), (2.4, 0.2, 0.55), 4) for wx in (-18, -13, -8, 8, 13, 18)]
    boxes += [((sx * 22.06, wy, 5.6), (0.2, 2.4, 0.55), 4) for sx in (-1, 1) for wy in (-8, 0, 8)]
    boxes += [((0, -14.9, 2.0), (4.6, 0.3, 3.8), 3)]
    for side in (-1, 1):  # sloped earth berm along the long sides
        for k in range(4):
            boxes.append(((side * (23.0 + k * 1.6), 0, 2.4 - k * 0.6), (1.7, 30.0, 4.8 - k * 1.2), 2))
    obj = multi_box(ctx, name, boxes, [concrete, dark, berm, steel, window], (x, y, z), (0, 0, rot), bevel=0.08)
    masts = [((-14.0, 8.0, 14.0), (0.3, 0.3, 12.0), 0), ((-14.0, 8.0, 20.0), (2.4, 0.08, 0.08), 0), ((16.0, -6.0, 12.5), (0.25, 0.25, 9.0), 0)]
    multi_box(ctx, f"{name}.masts", masts, [steel], (x, y, z), (0, 0, rot))
    for i, (dx, dy) in enumerate(((6.0, 6.0), (12.0, 7.5))):
        dish = cylinder(ctx, f"{name}.dish{i}", 1.6, 0.25, (0, 0, 0), ctx.mat("white", roughness=0.4), segments=18, rot=(math.radians(55), 0, math.radians(30 + i * 40)))
        dish.location = (x + dx * math.cos(rot) - dy * math.sin(rot), y + dx * math.sin(rot) + dy * math.cos(rot), z + 9.6)
    ctx.tag("bunker", obj)
    ctx.tag("base_lights", window)
    ctx.tag("bunker_windows", window)
    return obj


def barracks(ctx, name, loc, rot=0.0, lit=False, length=40.0):
    x, y, z = loc
    window = ctx.palette.emissive(f"{name} windows", "lamp_warm", 3.0) if lit else ctx.mat("glass_mil", roughness=0.2)
    boxes = [((0, 0, 2.0), (length, 10.0, 4.0), 0), ((0, 0, 4.3), (length + 0.8, 10.8, 0.6), 1)]
    boxes += [((-length / 2 + 2.5 + k * 3.6, sy * 5.03, 2.3), (1.4, 0.1, 1.1), 2) for k in range(int(length / 3.6) - 1) for sy in (-1, 1)]
    obj = multi_box(ctx, name, boxes, [ctx.mat("concrete_mil", roughness=0.85), ctx.mat("steel_mil", roughness=0.6), window], (x, y, z), (0, 0, rot), bevel=0.04)
    if lit:
        ctx.tag("base_lights", window)
    return obj


def radar(ctx, name, loc, spin=0.25):
    """A lattice tower with a rotating search antenna (spin: turns per second) beside a radome."""
    x, y, z = loc
    steel = ctx.mat("steel_mil", roughness=0.5, metallic=0.4)
    legs = [((sx * 1.2, sy * 1.2, 7.0), (0.18, 0.18, 14.0), 0) for sx in (-1, 1) for sy in (-1, 1)]
    legs += [((0, sy * 1.2, h), (2.4, 0.1, 0.1), 0) for sy in (-1, 1) for h in (3.5, 7.0, 10.5, 14.0)]
    multi_box(ctx, f"{name}.tower", legs, [steel], (x, y, z))
    head = empty(ctx, f"{name}.head", (x, y, z + 14.6))
    antenna = multi_box(ctx, f"{name}.antenna", [((0, 0, 0.8), (7.0, 0.4, 1.6), 0), ((0, 0.6, 0.2), (0.6, 1.2, 0.4), 0)], [ctx.mat("white", roughness=0.4)])
    parent(antenna, head)
    key(head, "rotation_euler", 1, (0.0, 0.0, 0.0))
    key(head, "rotation_euler", ctx.frames, (0.0, 0.0, math.tau * spin * ctx.frames / ctx.fps))
    set_interp(head, "LINEAR")
    ico(ctx, f"{name}.dome", 6.0, (x + 22.0, y - 4.0, z + 6.5), ctx.mat("white", roughness=0.5), subdiv=2, smooth=True)
    box(ctx, f"{name}.dome_base", (9.0, 9.0, 4.0), (x + 22.0, y - 4.0, z + 2.0), ctx.mat("concrete_mil", roughness=0.85))
    return head


def mast(ctx, name, loc, height=40.0, lit=False):
    x, y, z = loc
    steel = ctx.mat("steel_mil", roughness=0.5, metallic=0.4)
    boxes = [((sx * 0.5, sy * 0.5, height / 2), (0.12, 0.12, height), 0) for sx in (-1, 1) for sy in (-1, 1)]
    boxes += [((0, 0, h), (1.1, 1.1, 0.08), 0) for h in range(3, int(height), 3)]
    multi_box(ctx, name, boxes, [steel], (x, y, z))
    if lit:
        beacon(ctx, f"{name}.light", (x, y, z + height), "beacon_red", rate=0.5, strength=8.0, lamp=0.0)


def runway(ctx, name, centre, length=640.0, width=45.0, lit=False):
    """Runway along X with centreline dashes, threshold bars and edge lights."""
    cx, cy = centre
    boxes = [((cx, cy, 0.04), (length, width, 0.08), 0)]
    boxes += [((cx - length / 2 + 30 + k * 30, cy, 0.085), (15.0, 0.9, 0.02), 1) for k in range(int((length - 60) / 30))]
    for end in (-1, 1):
        boxes += [((cx + end * (length / 2 - 12), cy - width / 2 + 4 + k * 3.4, 0.085), (18.0, 1.8, 0.02), 1) for k in range(int((width - 8) / 3.4) + 1)]
    merged_boxes(ctx, name, boxes, [ctx.mat("runway", roughness=0.85), ctx.mat("runway_white", roughness=0.7)])
    edge = ctx.palette.emissive(f"{name} edge lights", "runway_light", 6.0 if lit else 0.0)
    lights = [((cx - length / 2 + k * 20, cy + side * (width / 2 + 1.0), 0.25), (0.35, 0.35, 0.4), 0) for k in range(int(length / 20) + 1) for side in (-1, 1)]
    merged_boxes(ctx, f"{name}.lights", lights, [edge])
    ctx.tag("base_lights", edge)
    ctx.tag("runway_lights", edge)


# ----- soldiers --------------------------------------------------------------------------------
POSES = {
    # arm pitch (deg), rifle location on the torso, rifle pitch (deg)
    "ready": (70.0, (0.06, 0.30, 0.28), -18.0),
    "aim": (88.0, (0.10, 0.30, 0.42), 0.0),
    "carry": (52.0, (0.05, 0.28, 0.20), -35.0),
}


def rifle(ctx, name):
    steel, furniture = ctx.mat("army_dark", roughness=0.5, metallic=0.5), ctx.mat("black", roughness=0.7)
    return multi_box(ctx, name, [((0, -0.28, -0.04), (0.06, 0.24, 0.12), 1), ((0, 0.0, 0.0), (0.07, 0.36, 0.1), 0), ((0, 0.34, 0.01), (0.06, 0.34, 0.07), 1), ((0, 0.6, 0.02), (0.025, 0.3, 0.025), 0), ((0, 0.06, -0.12), (0.05, 0.08, 0.16), 0), ((0, 0.02, 0.08), (0.04, 0.14, 0.05), 0)], [steel, furniture])


def soldier(ctx, name, at, face=0.0, action="ready", start=0.0, path=None, speed=None, end=None, fire_from=None, fire_to=None, armed=True):
    """A soldier in olive with a vest and a rifle. Actions: ready, aim, fire (aim with bursts of
    small muzzle flashes and recoil), run or walk along `path` with the rifle carried, point and
    look_around (unarmed), sit (exhausted, on the floor) and operate (seated at a desk)."""
    actor = characters.build(ctx, {"id": name, "role": "soldier", "at": at, "face": face})
    vest = box(ctx, f"{name}.vest", (0.44, 0.29, 0.36), (0, 0, 0.15), ctx.mat("army_tan", roughness=0.9), bevel=0.03, anchor="base")
    parent(vest, actor.torso)
    moving = action in ("run", "walk") and bool(path)
    if moving:
        # characters.animate squeezes a path that outlasts the shot into the shot; cut it to what
        # the soldier can cover at his own pace instead
        pace = float(speed or (characters.RUN if action == "run" else characters.WALK)["speed"])
        reach = max(1.0, pace * (ctx.duration + 0.5 - start))
        a, b = Vector((path[0][0], path[0][1])), Vector((path[-1][0], path[-1][1]))
        if (b - a).length > reach:
            b = a + (b - a).normalized() * reach
            path = [[a.x, a.y], [b.x, b.y]]
        anim = {"action": action, "start": start, "path": path, "speed": pace}
        if speed:
            anim["speed"] = speed
        if end is not None:
            anim["end"] = end
        characters.animate(ctx, actor, anim)
    elif action in ("point", "look_around"):
        characters.animate(ctx, actor, {"action": action, "start": start})
    else:
        characters.animate(ctx, actor, {"action": "idle"})
    if action in ("sit", "operate"):
        _seat(ctx, actor, action)
    if armed and action not in ("sit", "operate", "point"):
        pose = "carry" if moving else ("aim" if action in ("aim", "fire") else "ready")
        pitch, where, gun_pitch = POSES[pose]
        gun = rifle(ctx, f"{name}.rifle")
        parent(gun, actor.torso)
        gun.location = where
        gun.rotation_euler = (math.radians(gun_pitch), 0.0, 0.0)
        for side, arm in actor.arms.items():  # both hands on the rifle, which sits right of centre
            clear_keys(arm, "rotation_euler", 1, ctx.frames + 60)
            key(arm, "rotation_euler", 1, (math.radians(pitch), 0.0, math.radians(12 if side == "l" else -22)))
        if action == "fire":
            _fire(ctx, actor, gun, start if fire_from is None else fire_from, fire_to)
    for obj in _parts(actor):
        ctx.tag("soldier", obj)
    return actor


def _seat(ctx, actor, action):
    """Sit on the floor against a wall (sit) or on a chair at a desk (operate)."""
    clear_keys(actor.hips, "location", 1, ctx.frames + 60)
    key(actor.hips, "location", 1, (0.0, 0.0, 0.14 if action == "sit" else 0.58))
    for leg in actor.legs.values():
        key(leg, "rotation_euler", 1, (math.radians(88.0), 0.0, 0.0))
    if action == "sit":
        key(actor.torso, "rotation_euler", 1, (math.radians(14.0), 0.0, 0.0))
        clear_keys(actor.head, "rotation_euler", 1, ctx.frames + 60)
        key(actor.head, "rotation_euler", 1, (math.radians(-22.0), 0.0, 0.0))
        for side, arm in actor.arms.items():
            key(arm, "rotation_euler", 1, (math.radians(24.0), 0.0, math.radians(-8 if side == "l" else 8)))
    else:
        key(actor.torso, "rotation_euler", 1, (math.radians(-6.0), 0.0, 0.0))
        for side, arm in actor.arms.items():
            key(arm, "rotation_euler", 1, (math.radians(62.0), 0.0, math.radians(10 if side == "l" else -10)))


def _parts(actor):
    stack, out = [actor.root], []
    while stack:
        obj = stack.pop()
        out.append(obj)
        stack.extend(obj.children)
    return out


def _fire(ctx, actor, gun, start, end):
    """Short bursts: a small flash at the muzzle for single frames, a little recoil. The flashes are
    tiny and local, so the strobe check (whole-picture flashes) is never at risk."""
    rng = ctx.rng
    flash = cone(ctx, f"{actor.id}.flash", 0.07, 0.22, (0, 0, 0), ctx.palette.emissive(f"{actor.id} muzzle", "muzzle", 25.0), segments=6, rot=(-math.pi / 2, 0, 0))
    parent(flash, gun)
    flash.location = (0.0, 0.77, 0.02)
    flash.hide_render = True
    key(flash, "hide_render", 1)
    f = ctx.frame(start) + rng.randrange(8)
    last = ctx.frames if end is None else ctx.frame(end)
    while f < last:
        for _ in range(rng.randint(3, 5)):
            if f >= last:
                break
            flash.hide_render = False
            key(flash, "hide_render", f)
            flash.hide_render = True
            key(flash, "hide_render", f + 1)
            key(actor.torso, "rotation_euler", f, (math.radians(-3.0), 0.0, 0.0))
            key(actor.torso, "rotation_euler", f + 2, (0.0, 0.0, 0.0))
            f += 3
        f += rng.randint(10, 26)
    ctx.tag("muzzle", flash)


def squad(ctx, name, spots, action="ready", start=0.0, stagger=0.4, **kwargs):
    """Soldiers at (x, y, facing degrees[, z]) spots."""
    rng = ctx.rng
    out = []
    for i, spot in enumerate(spots):
        x, y, face = spot[:3]
        z = spot[3] if len(spot) > 3 else 0.0
        what = action if isinstance(action, str) else action[i % len(action)]
        out.append(soldier(ctx, f"{name}{i}", (x, y, z), face, what, start + rng.uniform(0.0, stagger), **kwargs))
    return out


# ----- inside the command centre ----------------------------------------------------------------
def screen(ctx, name, centre, size, kind, rot=0.0, start=0.0, counts=(), strength=2.2, label="HEAT SIGNATURES"):
    """A screen panel standing upright (facing local -Y), with animated content: thermal (white-hot
    silhouettes on a cold field), radar (sweep and multiplying blips), count (a number that climbs
    through `counts` [[t, text], ...]), map (the base outline with red spreading in), lost (SIGNAL
    LOST) or feed (a grey camera picture)."""
    x, y, z = centre
    w, h = size
    holder = empty(ctx, name, (x, y, z), (0.0, 0.0, rot))
    back = {"thermal": "thermal_cold", "radar": "radar_dark", "count": "screen_dark", "map": "map_blue", "lost": "screen_red", "feed": "feed_grey"}[kind]
    panel = box(ctx, f"{name}.panel", (w, 0.04, h), (0, 0, 0), ctx.palette.emissive(f"{name} back", back, strength * (0.35 if kind in ("thermal", "radar", "count") else 0.8)))
    parent(panel, holder)
    frame = box(ctx, f"{name}.frame", (w + 0.08, 0.06, h + 0.08), (0, 0.03, 0), ctx.mat("console_grey", roughness=0.6))
    parent(frame, holder)
    face = -0.03
    rng = ctx.rng
    if kind == "thermal":
        hot = ctx.palette.emissive(f"{name} hot", "thermal_hot", strength * 2.5)
        ground = ctx.palette.emissive(f"{name} ground", "thermal_ground", strength * 0.6)
        g = box(ctx, f"{name}.ground", (w, 0.01, h * 0.45), (0, face, -h * 0.275), ground)
        parent(g, holder)
        dots = []
        for _ in range(60):
            px, pz = rng.uniform(-w * 0.45, w * 0.45), rng.uniform(-h * 0.1, h * 0.02)
            s = h * rng.uniform(0.012, 0.03)
            dots += [((px, 0, pz), (s * 2.2, 0.01, s), 0), ((px + s * 1.1, 0, pz + s * 0.7), (s * 0.8, 0.01, s * 0.8), 0)]
        blobs = multi_box(ctx, f"{name}.targets", dots, [hot])
        parent(blobs, holder)
        blobs.location = (0.0, face - 0.005, 0.0)
        key(blobs, "location", 1, (0.0, face - 0.005, 0.0))
        key(blobs, "location", ctx.frames, (0.0, face - 0.005, -h * 0.08))
        reticle = multi_box(ctx, f"{name}.reticle", [((0, 0, 0), (w * 0.12, 0.01, 0.006), 0), ((0, 0, 0), (0.006, 0.01, h * 0.12), 0)], [ctx.palette.emissive(f"{name} reticle", "thermal_warm", strength)])
        parent(reticle, holder)
        reticle.location = (0.0, face - 0.01, 0.0)
    elif kind == "radar":
        green = ctx.palette.emissive(f"{name} green", "radar_green", strength * 1.5)
        r = min(w, h) * 0.45
        rings = [((0, 0, 0), (0.008, 0.01, r * 2), 0), ((0, 0, 0), (r * 2, 0.01, 0.008), 0)]
        lines = multi_box(ctx, f"{name}.grid", rings, [green])
        parent(lines, holder)
        lines.location = (0.0, face, 0.0)
        for k, rr in enumerate((r * 0.33, r * 0.66, r)):
            ring = cylinder(ctx, f"{name}.ring{k}", rr, 0.01, (0, 0, 0), ctx.mat("radar_dark"), segments=40, rot=(math.pi / 2, 0, 0))
            edge = cylinder(ctx, f"{name}.edge{k}", rr + 0.006, 0.008, (0, 0, 0), green, segments=40, rot=(math.pi / 2, 0, 0))
            for obj, dy in ((edge, 0.0), (ring, -0.002)):
                parent(obj, holder)
                obj.location = (0.0, face + dy - 0.004 * k, 0.0)
        sweep = empty(ctx, f"{name}.sweep", (0, 0, 0))
        parent(sweep, holder)
        sweep.location = (0.0, face - 0.02, 0.0)
        arm = box(ctx, f"{name}.arm", (0.01, 0.01, r), (0, 0, r / 2), green)
        parent(arm, sweep)
        key(sweep, "rotation_euler", 1, (0.0, 0.0, 0.0))
        key(sweep, "rotation_euler", ctx.frames, (0.0, -math.tau * 0.5 * ctx.frames / ctx.fps, 0.0))
        set_interp(sweep, "LINEAR")
        blip = ctx.palette.emissive(f"{name} blips", "thermal_warm", strength * 2.0)
        waves = [[], [], []]
        for k in range(150):
            a = rng.uniform(math.radians(20), math.radians(160))
            rr = r * rng.uniform(0.5, 0.97)
            waves[min(2, k // 30)].append(((rr * math.cos(a), 0, rr * math.sin(a)), (r * 0.035, 0.01, r * 0.035), 0))
        for k, dots in enumerate(waves):
            obj = multi_box(ctx, f"{name}.blips{k}", dots, [blip])
            parent(obj, holder)
            obj.location = (0.0, face - 0.01, 0.0)
            appear = start + k * 1.1
            if appear > 0:
                obj.hide_render = True
                key(obj, "hide_render", 1)
                obj.hide_render = False
                key(obj, "hide_render", ctx.frame(appear))
    elif kind == "count":
        ink = ctx.palette.emissive(f"{name} digits", "count_amber", strength * 2.0)
        caption = text(ctx, f"{name}.label", label, h * 0.11, ink, (0, face, h * 0.3), (math.pi / 2, 0, 0), weight=0.004)
        parent(caption, holder)
        times = [float(t) for t, _ in counts] + [1e9]
        for i, (t, body) in enumerate(counts):
            digits = text(ctx, f"{name}.n{i}", str(body), h * 0.3, ink, (0, face, -h * 0.08), (math.pi / 2, 0, 0), weight=0.01)
            parent(digits, holder)
            digits.hide_render = True
            key(digits, "hide_render", 1)
            if float(t) > 0:
                key(digits, "hide_render", ctx.frame(t) - 1)
            digits.hide_render = False
            key(digits, "hide_render", max(1, ctx.frame(t)))
            if times[i + 1] < 1e8:
                digits.hide_render = True
                key(digits, "hide_render", ctx.frame(times[i + 1]))
    elif kind == "map":
        line = ctx.palette.emissive(f"{name} lines", "map_line", strength * 1.4)
        red = ctx.palette.emissive(f"{name} red", "warning_red", strength * 2.0)
        outline = [((0, 0, h * 0.35), (w * 0.8, 0.01, 0.012), 0), ((0, 0, -h * 0.35), (w * 0.8, 0.01, 0.012), 0), ((-w * 0.4, 0, 0), (0.012, 0.01, h * 0.7), 0), ((w * 0.4, 0, 0), (0.012, 0.01, h * 0.7), 0)]
        outline += [((rng.uniform(-w * 0.3, w * 0.3), 0, rng.uniform(-h * 0.25, h * 0.25)), (w * rng.uniform(0.04, 0.1), 0.01, h * rng.uniform(0.04, 0.08)), 0) for _ in range(14)]
        base = multi_box(ctx, f"{name}.base", outline, [line])
        parent(base, holder)
        base.location = (0.0, face, 0.0)
        mass = []
        for _ in range(90):
            mass.append(((rng.uniform(-w * 0.48, w * 0.48), 0, rng.uniform(h * 0.36, h * 0.48)), (w * 0.03, 0.01, h * 0.03), 0))
        red_obj = multi_box(ctx, f"{name}.threat", mass, [red])
        parent(red_obj, holder)
        red_obj.location = (0.0, face - 0.01, 0.0)
        key(red_obj, "location", 1, (0.0, face - 0.01, 0.0))
        key(red_obj, "location", ctx.frames, (0.0, face - 0.01, -h * 0.1))
    elif kind == "lost":
        ink = ctx.palette.emissive(f"{name} text", "white", strength * 1.5)
        words = text(ctx, f"{name}.text", "SIGNAL LOST", h * 0.16, ink, (0, face, 0), (math.pi / 2, 0, 0), weight=0.006)
        parent(words, holder)
    elif kind == "feed":
        dark = ctx.mat("console_grey", roughness=0.9)
        shapes = [((rng.uniform(-w * 0.4, w * 0.4), 0, rng.uniform(-h * 0.3, h * 0.1)), (w * rng.uniform(0.05, 0.2), 0.01, h * rng.uniform(0.1, 0.3)), 0) for _ in range(8)]
        feed = multi_box(ctx, f"{name}.feed", shapes, [dark])
        parent(feed, holder)
        feed.location = (0.0, face, 0.0)
    ctx.tag("screens", panel)
    return holder


def console(ctx, name, loc, rot=0.0, screens=("thermal",), start=0.0, counts=()):
    """A desk with one or two monitors facing an operator on its local -Y side."""
    x, y, z = loc
    holder = empty(ctx, name, (x, y, z), (0.0, 0.0, rot))
    desk = multi_box(ctx, f"{name}.desk", [((0, 0, 0.74), (1.8, 0.9, 0.06), 0), ((0, 0.3, 0.37), (1.7, 0.08, 0.74), 1), ((0, -0.15, 0.78), (0.6, 0.2, 0.03), 1)], [ctx.mat("console_grey", roughness=0.6), ctx.mat("black", roughness=0.7)])
    parent(desk, holder)
    for i, kind in enumerate(screens):
        offset = (i - (len(screens) - 1) / 2) * 0.82
        s = screen(ctx, f"{name}.s{i}", (0, 0, 0), (0.76, 0.46), kind, start=start, counts=counts)
        parent(s, holder)
        s.location = (offset, 0.2, 1.12)
    return holder


def blast_door(ctx, name, loc, rot=0.0, close_at=None, closed=False, width=3.2, height=3.0):
    """A heavy steel door that slides shut along local X across an opening in a wall along X."""
    x, y, z = loc
    holder = empty(ctx, name, (x, y, z), (0.0, 0.0, rot))
    frame_boxes = [((sx * (width / 2 + 0.3), 0, height / 2 + 0.1), (0.6, 0.7, height + 0.2), k % 2) for k, sx in enumerate((-1, 1))]
    frame_boxes += [((0, 0, height + 0.35), (width + 1.2, 0.7, 0.5), 1)]
    frame_boxes += [((-width / 2 - 0.3 + 0.3 * (k % 2), -0.36, 0.3 + k * 0.6), (0.62, 0.02, 0.3), k % 2) for k in range(5)]
    frame_obj = multi_box(ctx, f"{name}.frame", frame_boxes, [ctx.mat("hazard_yellow", roughness=0.6), ctx.mat("hazard_black", roughness=0.6)])
    parent(frame_obj, holder)
    slab = multi_box(ctx, f"{name}.slab", [((0, 0, height / 2), (width, 0.45, height), 0), ((0, -0.24, height / 2), (width * 0.8, 0.04, height * 0.8), 1), ((width * 0.38, -0.27, height / 2), (0.12, 0.08, 0.6), 1)], [ctx.mat("steel_mil", roughness=0.5, metallic=0.5), ctx.mat("army_dark", roughness=0.6)])
    parent(slab, holder)
    open_x = width + 0.4
    if closed:
        slab.location = (0.0, 0.0, 0.0)
    elif close_at is None:
        slab.location = (open_x, 0.0, 0.0)
    else:
        f0 = ctx.frame(close_at)
        key(slab, "location", 1, (open_x, 0.0, 0.0))
        key(slab, "location", f0, (open_x, 0.0, 0.0))
        key(slab, "location", f0 + round(1.6 * ctx.fps), (0.0, 0.0, 0.0))
        set_interp(slab, "SINE", "EASE_IN_OUT")
    beacon(ctx, f"{name}.beacon", (x, y - 0.4, z + height + 0.6), "emergency_red", rate=1.0, start=0.0 if close_at is None else max(0.0, close_at - 0.6))
    return holder


def generator(ctx, name, loc, rot=0.0, struggle=None):
    """A diesel generator set: housing, radiator, exhaust and a panel of status lamps. `struggle`
    (start, end) shakes it harder as it labours."""
    x, y, z = loc
    holder = empty(ctx, name, (x, y, z), (0.0, 0.0, rot))
    body = multi_box(ctx, f"{name}.body", [((0, 0, 1.0), (2.4, 5.0, 2.0), 0), ((0, 2.55, 1.0), (2.2, 0.1, 1.7), 1), ((0.6, -1.5, 2.6), (0.3, 0.3, 1.4), 1), ((-1.25, 0.0, 1.3), (0.1, 1.2, 0.8), 1), ((0, 0, 0.1), (2.8, 5.4, 0.2), 1)], [ctx.mat("army_green", roughness=0.7), ctx.mat("army_dark", roughness=0.6)], bevel=0.04)
    parent(body, holder)
    lamps = multi_box(ctx, f"{name}.lamps", [((-1.31, -0.3 + k * 0.2, 1.45), (0.02, 0.1, 0.1), k % 2) for k in range(4)], [ctx.palette.emissive(f"{name} green lamps", "radar_green", 4.0), ctx.palette.emissive(f"{name} amber lamps", "count_amber", 4.0)])
    parent(lamps, holder)
    key(body, "location", 1, (0.0, 0.0, 0.0))
    add_noise(body, "location", 0.004, 1, ctx.frames, scale=1.5)
    if struggle:
        add_noise(body, "location", 0.02, ctx.frame(struggle[0]), ctx.frame(struggle[1]), scale=2.0)
    return holder


def ammo_crate(ctx, name, loc, rot=0.0, magazines=2):
    x, y, z = loc
    boxes = [((0, 0, 0.18), (0.9, 0.45, 0.36), 0), ((0, 0.32, 0.5), (0.9, 0.06, 0.45), 0), ((0, 0, 0.37), (0.84, 0.39, 0.02), 1)]
    boxes += [((-0.3 + k * 0.16, -0.05, 0.42), (0.08, 0.14, 0.12), 2) for k in range(magazines)]
    obj = multi_box(ctx, name, boxes, [ctx.mat("army_green", roughness=0.8), ctx.mat("black", roughness=0.8), ctx.mat("army_dark", roughness=0.5)], (x, y, z), (0, 0, rot), bevel=0.01)
    text(ctx, f"{name}.stencil", "5.56 MM", 0.07, ctx.mat("hazard_yellow"), (0.0, -0.231, 0.2), (math.pi / 2, 0, 0)).parent = obj
    return obj
