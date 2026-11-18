"""Environments for "Operation Raptor: The Day The Base Fell": a hypothetical 24 hours in which one
million velociraptors overrun a classified US military installation in the Nevada desert.

One base layout serves every exterior shot, so the gate, the motor pool, the hangars, the runway
and the command bunker stay where they were in the last shot. Coordinates are metres: the base is
centred on the origin, the desert the raptors come from lies to the north (+Y), the main gate is on
the north fence at (0, 260) and the command bunker at (0, -20). Raptors, soldiers, convoys and
helicopters are environment flags, so a shot's whole cast is built here. Timed flags are seconds
from the start of the shot; `thermal: true` re-shades any shot as a white-hot thermal picture."""

from __future__ import annotations

import math

from mathutils import Vector

import bpy

from studio.assets import buildings, la, military, props, raptors, terrain, vehicles, wind
from studio.assets.meshes import merged_boxes
from studio.blender import environments_vegas as vegas
from studio.blender.primitives import box, ico, key, multi_box, set_interp

HALF = (340.0, 260.0)  # inner fence half-extents
GATE = (0.0, 260.0)
GATE_WIDTH = 16.0
BUNKER = (0.0, -20.0)
DEPOT = (-130.0, 172.0)  # motor pool centre; vehicles parked in rows along X
HANGARS = ((120.0, 80.0), (185.0, 80.0), (250.0, 80.0))  # doors face the apron to the south
APRON = (185.0, 28.0)
RUNWAY_Y = -140.0
HELIPAD = (-75.0, -95.0)
RADAR = (60.0, -200.0)
LINE_Y = 247.0  # the defensive line just inside the north fence
NORTH_RIDGES = ((0.0, 1500.0, 2600.0, 90.0, 0.0), (-1500.0, 1150.0, 1700.0, 150.0, 25.0), (1600.0, 1300.0, 1900.0, 130.0, -20.0))


# ----- the desert and the base -------------------------------------------------------------------
def _desert(ctx, spec, flat=((-430.0, -340.0, 430.0, 340.0, 140.0),)):
    rng = ctx.rng
    terrain.ground(ctx, "ground", (9000, 9000), (90, 90), amplitude=float(spec.get("dunes", 1.0)), seed=7, material=vegas.desert_material(ctx), flat=list(flat), noise_scale=0.003)
    vegas.mountain_ring(ctx, radius=3600.0, height=560.0, seed=5)
    for i, (cx, cy, length, height, rot) in enumerate(NORTH_RIDGES):
        vegas.ridge(ctx, f"ridge{i}", (cx, cy), length, 520.0, height, rot, 20 + i)
    for i in range(int(spec.get("trees", 26))):
        x, y = rng.uniform(-1200, 1200), rng.uniform(-900, 1200)
        if abs(x) > HALF[0] + 40 or abs(y) > HALF[1] + 40:
            vegas.joshua_tree(ctx, f"joshua{i}", (x, y, 0.0), 1.0)
    for i in range(10):
        x, y = rng.uniform(-1400, 1400), rng.uniform(320, 1300)
        vegas.scrub(ctx, f"scrub{i}", (x, y), 80.0, 40, avoid_x=0.0)


def _perimeter(ctx, spec, lit, damage, focus):
    (hx, hy), gx, gw = HALF, GATE[0], GATE_WIDTH / 2
    down = [(0.12, 0.2), (0.62, 0.7)] if damage >= 2 else []
    for ring, (ox, oy) in (("inner", (hx, hy)), ("outer", (hx + 8.0, hy + 8.0))):
        military.fence(ctx, f"fence_{ring}_nw", (-ox, oy), (gx - gw - (8.0 if ring == "outer" else 0.0), oy), down=down)
        military.fence(ctx, f"fence_{ring}_ne", (gx + gw + (8.0 if ring == "outer" else 0.0), oy), (ox, oy), down=down)
        military.fence(ctx, f"fence_{ring}_s", (-ox, -oy), (ox, -oy))
        military.fence(ctx, f"fence_{ring}_w", (-ox, -oy), (-ox, oy))
        military.fence(ctx, f"fence_{ring}_e", (ox, -oy), (ox, oy))
    gate = spec.get("gate", "fallen" if damage >= 1 else "closed")
    military.gate(ctx, "gate", (GATE[0], GATE[1], 0.0), GATE_WIDTH, fall_at=gate.get("fall_at") if isinstance(gate, dict) else None, fallen=gate == "fallen")
    near = 300.0
    towers = [(-hx, hy), (hx, hy), (-hx, -hy), (hx, -hy), (-14.0, hy + 4.0), (14.0, hy + 4.0), (-170.0, hy + 4.0), (170.0, hy + 4.0), (0.0, -hy - 4.0)]
    for i, (tx, ty) in enumerate(towers):
        close = (Vector((tx, ty)) - focus).length < near
        military.guard_tower(ctx, f"tower{i}", (tx, ty, 0.0), 8.0, 0.0, searchlight=True, target=(tx + (60.0 if tx < 0 else -60.0) * 0.4, ty + 70.0, 0.0) if ty > 0 else None, lit=lit and close and ty > 0, beam_alpha=float(spec.get("tower_beams", 0.0)))
    if spec.get("floodlights", lit):
        for i, fx in enumerate(x for x in range(-240, 241, 60) if x):  # none in front of the gate
            close = (Vector((fx, 252.0)) - focus).length < near
            military.floodlight(ctx, f"flood{i}", (float(fx), 252.0, 0.0), (float(fx), 330.0, 0.0), on=True, energy=float(spec.get("flood_energy", 45000.0 if spec.get("dawn") else 120000.0)) if close else 0.0, beam_alpha=float(spec.get("beams", 0.0)) if close else 0.0)
    if not spec.get("no_line"):
        for i, (x0, x1) in enumerate(((-150.0, -24.0), (24.0, 150.0))):
            military.sandbags(ctx, f"line{i}", (x0, LINE_Y), (x1, LINE_Y), 1.1)
        for i, x in enumerate((-90.0, 90.0)):
            for k, (dx, dy) in enumerate(((-3.0, 0.0), (3.0, 0.0))):
                military.sandbags(ctx, f"nest{i}{k}", (x + dx, LINE_Y - 1.5), (x + dx, LINE_Y - 6.0), 1.3)


def _layout(ctx, spec, lit, damage):
    rng = ctx.rng
    props.road(ctx, "gate_road", (0.0, 262.0), (0.0, 0.0), 10.0, 0.03, lines=True)
    props.road(ctx, "ring_road", (-320.0, 115.0), (320.0, 115.0), 9.0, 0.035, lines=True)
    props.road(ctx, "south_road", (-320.0, -60.0), (320.0, -60.0), 9.0, 0.035, lines=True)
    merged_boxes(ctx, "apron", [((APRON[0], APRON[1], 0.05), (230.0, 70.0, 0.1), 0), ((-75.0, -95.0, 0.05), (60.0, 40.0, 0.1), 0)], [ctx.mat("apron", roughness=0.85)])
    military.runway(ctx, "runway", (0.0, RUNWAY_Y), 660.0, 45.0, lit=lit and not spec.get("lights_off"))
    military.bunker(ctx, "bunker", (BUNKER[0], BUNKER[1], 0.0), math.pi, lit=lit or bool(spec.get("bunker_lit")), emergency=bool(spec.get("emergency")))
    ctx.anchor("bunker", (BUNKER[0], BUNKER[1] + 15.0, 3.0))
    for i, (x, y) in enumerate(HANGARS):
        military.hangar(ctx, f"hangar{i}", (x, y, 0.0), (52.0, 44.0, 16.0), 0.0, door_open=0.5 if i == 1 and not damage else 0.0, damage=min(2, damage + (1 if damage and i == 1 else 0)) if damage else 0, lit=lit and not damage)
    if spec.get("aircraft", True):
        military.transport(ctx, "transport", (200.0, 20.0, 0.0), math.radians(200))
        for i, x in enumerate((105.0, 135.0)):
            military.fighter(ctx, f"jet{i}", (x, 26.0, 0.0), math.radians(180 + (12 if i else -8)))
    for i in range(5):
        military.barracks(ctx, f"barracks{i}", (-255.0, -175.0 + i * 44.0, 0.0), math.pi / 2, lit=lit and not spec.get("lights_off"))
    military.radar(ctx, "radar", (RADAR[0], RADAR[1], 0.0), spin=float(spec.get("radar_spin", 0.25)))
    military.mast(ctx, "mast", (-30.0, -70.0, 0.0), 42.0, lit=lit)
    buildings.water_tower(ctx, "water_tower", (-150.0, -60.0, 0.0), height=24.0, radius=5.0)
    for i, x in enumerate((265.0, 290.0)):
        buildings.storage_tank(ctx, f"fuel{i}", (x, -70.0, 0.0), 9.0, 10.0, "white")
    if spec.get("approach_road"):
        props.road(ctx, "approach_road", (0.0, -2600.0), (0.0, -272.0), 10.0, 0.05, lines=True)
    for i in range(int(spec.get("parked_helis", 2))):
        military.helicopter(ctx, f"parked_heli{i}", (HELIPAD[0] - 12.0 + i * 24.0, HELIPAD[1], 0.0), math.radians(90), searchlight=False, lit=lit, spinning=bool(spec.get("rotors")))
    for i in range(int(spec.get("containers", 10))):
        props.container(ctx, f"container{i}", (rng.uniform(40.0, 110.0), rng.uniform(150.0, 210.0), 0.0), rng.choice((0.0, math.pi / 2)), rng.choice(("army_green", "army_tan", "rust")))


def _depot(ctx, spec, lit, damage):
    """The motor pool: parked rows, or (damage) vehicles abandoned at odd angles, doors open."""
    rng = ctx.rng
    state = spec.get("depot", ("parked", "abandoned", "burnt")[min(2, damage)])
    merged_boxes(ctx, "depot_pad", [((DEPOT[0], DEPOT[1], 0.05), (150.0, 70.0, 0.1), 0)], [ctx.mat("apron", roughness=0.9)])
    kinds = (military.humvee, military.mrap, military.army_truck, military.humvee)
    for row in range(4):
        for col in range(9):
            x = DEPOT[0] - 64.0 + col * 16.0
            y = DEPOT[1] - 24.0 + row * 16.0
            rot, doors = 0.0, False
            if state != "parked":
                x += rng.uniform(-5.0, 5.0)
                y += rng.uniform(-4.0, 4.0)
                rot = rng.uniform(-1.2, 1.2)
                doors = rng.random() < 0.5
            make = kinds[(row + col) % len(kinds)]
            burnt = state == "burnt" and rng.random() < 0.4
            name = f"depot{row}{col}"
            if make is military.humvee:
                make(ctx, name, (x, y, 0.1), rot, lit=False, doors_open=doors, burnt=burnt)
            else:
                make(ctx, name, (x, y, 0.1), rot, burnt=burnt)
    ctx.anchor("depot", (DEPOT[0], DEPOT[1], 2.0))


def _scatter_vehicles(ctx, spec):
    """Abandoned vehicles on the roads across the base (`abandoned`: count)."""
    rng = ctx.rng
    spots = [(rng.uniform(-6.0, 6.0), rng.uniform(20.0, 240.0)) for _ in range(4)] + [(rng.uniform(-280.0, 280.0), 115.0 + rng.uniform(-5.0, 5.0)) for _ in range(5)] + [(rng.uniform(-200.0, 280.0), -60.0 + rng.uniform(-5.0, 5.0)) for _ in range(4)]
    for i, (x, y) in enumerate(spots[: int(spec.get("abandoned", 0))]):
        burnt = int(spec.get("damage", 0)) >= 2 and i % 2 == 0
        if i % 3 == 2:
            military.mrap(ctx, f"stray{i}", (x, y, 0.1), rng.uniform(0, math.tau), burnt=burnt)
        else:
            military.humvee(ctx, f"stray{i}", (x, y, 0.1), rng.uniform(0, math.tau), doors_open=not burnt, burnt=burnt)


def _wreckage(ctx, spec, damage):
    rng = ctx.rng
    smoke = int(spec.get("smoke", (0, 4, 9)[min(2, damage)]))
    spots = [(-130.0, 172.0), (185.0, 90.0), (250.0, 85.0), (-255.0, -80.0), (40.0, 175.0), (270.0, -70.0), (-60.0, 230.0), (120.0, 90.0), (0.0, 255.0)]
    for i in range(min(smoke, len(spots))):
        x, y = spots[i]
        smoke_column(ctx, f"smoke{i}", (x + rng.uniform(-8, 8), y + rng.uniform(-8, 8), 1.0), height=rng.uniform(150.0, 260.0), width=rng.uniform(0.9, 1.4), dark=i % 3 != 2)
    for i in range(int(spec.get("fires", (0, 2, 4)[min(2, damage)]))):
        x, y = spots[i]
        la.wind_fire(ctx, f"fire{i}", (x + rng.uniform(-6, 6), y + rng.uniform(-6, 6), 0.0), size=rng.uniform(3.0, 5.0), lean=0.25, light=bool(spec.get("fire_light", True)))
    for i, blaze in enumerate(spec.get("blazes") or []):
        la.wind_fire(ctx, f"blaze{i}", (float(blaze[0]), float(blaze[1]), 0.0), size=float(blaze[2]) if len(blaze) > 2 else 3.0, lean=0.25)
    if damage >= 1:
        debris = [((rng.uniform(-300, 300), rng.uniform(-200, 250), 0.15), (rng.uniform(0.6, 2.2), rng.uniform(0.6, 2.2), rng.uniform(0.1, 0.5)), rng.randrange(3)) for _ in range(180 * damage)]
        merged_boxes(ctx, "debris", debris, [ctx.mat("charred", roughness=0.95), ctx.mat("steel_mil", roughness=0.6), ctx.mat("concrete_dark", roughness=0.9)])


def smoke_column(ctx, name, base, height=200.0, width=1.0, drift=(-0.5, 0.15), dark=True, levels=14):
    """A billowing column of smoke from a burning wreck: clusters of loose, translucent puffs that
    widen, thin out and drift with height, rolling slowly upwards."""
    rng = ctx.rng
    x, y, z = base
    core = ctx.palette.make(f"{name} core", ctx.palette.colour("smoke" if dark else "smoke_light"), roughness=1.0, alpha=0.55)
    edge = ctx.palette.make(f"{name} edge", ctx.palette.colour("smoke_light" if dark else "smoke_pale"), roughness=1.0, alpha=0.3)
    objs = []
    for i in range(levels):
        t = i / max(1, levels - 1)
        r = (6.0 + 24.0 * t) * width
        cx, cy, cz = x + drift[0] * height * t * t, y + drift[1] * height * t * t, z + height * t
        for k in range(2 if t < 0.35 else 3):
            px, py = cx + rng.uniform(-r, r) * 0.8, cy + rng.uniform(-r, r) * 0.8
            pz = cz + rng.uniform(-r, r) * 0.35
            puff = ico(ctx, f"{name}.{i}.{k}", r * rng.uniform(0.6, 1.0), (px, py, pz), core if rng.random() < 0.75 - 0.6 * t else edge, subdiv=2, scale=(rng.uniform(0.9, 1.5), rng.uniform(0.9, 1.5), rng.uniform(0.6, 1.0)), smooth=True)
            puff.visible_shadow = False
            key(puff, "location", 1)
            puff.location.z += height * 0.04 * ctx.duration / 5.0
            puff.location.x += drift[0] * 6.0 * ctx.duration / 5.0
            key(puff, "location", ctx.frames)
            set_interp(puff, "LINEAR")
            ctx.tag("smoke", puff)
            objs.append(puff)
    return objs


def _dust_trail(ctx, name, root, extent):
    """A low, thin haze of kicked-up sand trailing a running pack (keyed in the pack's own space)."""
    rng = ctx.rng
    w, d = extent
    material = ctx.palette.make(f"{name} sand", ctx.palette.colour("desert_sand"), roughness=1.0, alpha=0.1)
    for k in range(8):
        r = rng.uniform(0.035, 0.07) * w
        puff = ico(ctx, f"{name}.{k}", r, (rng.uniform(-w * 0.45, w * 0.45), -d * rng.uniform(0.3, 0.8), r * 0.25), material, subdiv=2, scale=(1.6, 1.0, 0.35), smooth=True)
        puff.visible_shadow = False
        puff.parent = root


# ----- the cast: soldiers, raptors, vehicles, helicopters ---------------------------------------
def _line_spots(line, count, face, rng, z=0.0, jitter=0.6):
    (x0, y0), (x1, y1) = line
    return [(x0 + (x1 - x0) * (k + 0.5) / count + rng.uniform(-jitter, jitter), y0 + (y1 - y0) * (k + 0.5) / count + rng.uniform(-jitter * 0.5, jitter * 0.5), face + rng.uniform(-8, 8), z) for k in range(count)]


def _cast(ctx, spec, night):
    rng = ctx.rng
    for i, squad in enumerate(spec.get("soldiers") or []):
        if "line" in squad:
            spots = _line_spots(squad["line"], int(squad.get("count", 6)), float(squad.get("face", 0.0)), rng, float(squad.get("z", 0.0)))
        else:
            spots = [tuple(s) for s in squad["spots"]]
        action = squad.get("action", "ready")
        for k, spot in enumerate(spots):
            x, y, face = spot[:3]
            z = spot[3] if len(spot) > 3 else 0.0
            what = action if isinstance(action, str) else action[k % len(action)]
            start = float(squad.get("start", 0.0)) + rng.uniform(0.0, float(squad.get("stagger", 0.5)))
            path = None
            if what in ("run", "walk") and squad.get("to"):
                tx, ty = squad["to"]
                jitter = float(squad.get("jitter", 2.0))
                path = [[x, y], [tx + rng.uniform(-jitter, jitter), ty + rng.uniform(-jitter, jitter)]]
            military.soldier(ctx, f"sq{i}_{k}", (x, y, z), face, what, start, path=path, speed=squad.get("speed"), fire_to=squad.get("fire_to"))
    for i, pack in enumerate(spec.get("raptors") or []):
        raptors.spawn(ctx, {"id": f"pack{i}", **pack})
    for i, herd in enumerate(spec.get("hordes") or []):
        root = raptors.horde(ctx, f"horde{i}", int(herd.get("count", 600)), herd["centre"], tuple(herd.get("extent", (160.0, 80.0))), path=herd.get("path"), start=float(herd.get("start", 0.0)), end=herd.get("end"), groups=int(herd.get("groups", 8)), speed=herd.get("speed"), eyes=bool(herd.get("eyes", night)), facing=herd.get("facing"), scale=float(herd.get("scale", 1.0)))
        if herd.get("dust"):
            _dust_trail(ctx, f"horde{i}.dust", root, tuple(herd.get("extent", (160.0, 80.0))))
    for i, ring in enumerate(spec.get("rings") or []):
        raptors.ring(ctx, f"ring{i}", ring["centre"], float(ring["radius"]), int(ring.get("count", 200)), spread=float(ring.get("spread", 8.0)), spin=float(ring.get("spin", 0.03)), eyes=bool(ring.get("eyes", night)), z=float(ring.get("z", 0.0)))
    for i, rest in enumerate(spec.get("resting") or []):
        x, y, w, d = rest["area"]
        points = [(x + rng.uniform(-w / 2, w / 2), y + rng.uniform(-d / 2, d / 2), float(rest.get("z", 0.0))) for _ in range(int(rest.get("count", 40)))]
        raptors.resting(ctx, f"resting{i}", points)
    for i, spot in enumerate(spec.get("perched") or []):
        raptors.spawn(ctx, {"id": f"perch{i}", "at": spot[:3], "face": spot[3] if len(spot) > 3 else rng.uniform(0, 360), "action": "idle", **({"screech_at": spot[4]} if len(spot) > 4 else {})})
    for i, jump in enumerate(spec.get("leaps") or []):
        raptors.spawn(ctx, {"id": f"leap{i}", "at": jump["at"], "action": "leap", "target": jump["target"], "start": float(jump.get("start", 0.5)), "height": float(jump.get("height", 1.8))})
    if spec.get("eyes"):
        x, y, w, d = spec["eyes"]["area"]
        points = [(x + rng.uniform(-w / 2, w / 2), y + rng.uniform(-d / 2, d / 2), rng.uniform(1.3, 1.6)) for _ in range(int(spec["eyes"].get("count", 120)))]
        raptors.eyes(ctx, "eyes", points, strength=float(spec["eyes"].get("strength", 12.0)), size=float(spec["eyes"].get("size", 0.09)))
    convoy = spec.get("convoy")
    if convoy:
        path = [Vector((p[0], p[1], 0.1)) for p in convoy["path"]]
        direction = (path[1] - path[0]).normalized()
        gap = float(convoy.get("gap", 18.0))
        for k in range(int(convoy.get("count", 4))):
            first = path[0] - direction * gap * k
            maker = military.mrap if k % 2 == 0 else military.humvee
            root = maker(ctx, f"convoy{k}", tuple(first), 0.0, lit=bool(convoy.get("lit", night)))
            vehicles.drive(ctx, root, [tuple(first)] + [tuple(p) for p in path[1:]], float(convoy.get("start", 0.0)), speed=float(convoy.get("speed", 10.0)), z=0.1)
    for i, heli in enumerate(spec.get("helis") or []):
        root = military.helicopter(ctx, f"heli{i}", tuple(heli["path"][0]), searchlight=bool(heli.get("searchlight", night)), lit=True)
        if len(heli["path"]) > 1:
            vehicles.drive(ctx, root, heli["path"], float(heli.get("start", 0.0)), speed=float(heli.get("speed", 30.0)))
    makers = {"humvee": military.humvee, "mrap": military.mrap, "truck": military.army_truck}
    for i, car in enumerate(spec.get("vehicles") or []):
        x, y = car["at"]
        extra = {"doors_open": bool(car.get("doors"))} if car.get("kind", "humvee") == "humvee" else {}
        makers[car.get("kind", "humvee")](ctx, f"vehicle{i}", (x, y, 0.1), math.radians(float(car.get("rot", 0.0))), burnt=bool(car.get("burnt")), **extra)
    for i, wall in enumerate(spec.get("sandbags") or []):
        x0, y0, x1, y1 = wall[:4]
        military.sandbags(ctx, f"bags{i}", (x0, y0), (x1, y1), 1.1, z=wall[4] if len(wall) > 4 else 0.0)
    for fall in spec.get("topple") or []:
        target = ctx.collection.objects.get(fall["object"])
        if target is not None:
            wind.topple(ctx, target, float(fall["at"]), float(fall.get("duration", 1.6)), float(fall.get("angle", -80.0)), int(fall.get("axis", 1)))
    for i, beacon in enumerate(spec.get("beacons") or []):
        military.beacon(ctx, f"beacon{i}", tuple(beacon), "emergency_red", rate=1.0, start=float(spec.get("alert_at", 0.0)))


def raptor_base(ctx, spec):
    """The installation. Flags: night, dawn, damage (0 intact, 1 overrun, 2 devastated), gate
    (closed, fallen, {fall_at}), floodlights, beams, focus [x, y] (only lights near it cast light),
    depot (parked, abandoned, burnt), abandoned (stray vehicles), smoke, fires, emergency (red
    bunker windows), bunker_lit, lights_off, rotors, alert_at with beacons [[x, y, z]...], and the
    cast: soldiers, raptors, hordes, rings, resting, perched, leaps, eyes, convoy, helis; thermal."""
    night, dawn = bool(spec.get("night")), bool(spec.get("dawn"))
    damage = int(spec.get("damage", 0))
    lit = (night or dawn) and not spec.get("lights_off")
    focus = Vector(spec.get("focus", (0.0, 230.0)))
    _desert(ctx, spec, flat=((-430.0, -340.0, 430.0, 340.0, 140.0), (-60.0, -2700.0, 60.0, -300.0, 80.0)) if spec.get("approach_road") else ((-430.0, -340.0, 430.0, 340.0, 140.0),))
    _perimeter(ctx, spec, lit, damage, focus)
    _layout(ctx, spec, lit, damage)
    _depot(ctx, spec, lit, damage)
    _scatter_vehicles(ctx, spec)
    _wreckage(ctx, spec, damage)
    _cast(ctx, spec, night)
    ctx.anchor("gate", (GATE[0], GATE[1], 2.0))
    if spec.get("thermal"):
        _thermal(ctx)
    return None


# ----- inside ----------------------------------------------------------------------------------
def _power(ctx, objects, materials, schedule, full):
    """Key lights and emissive materials to a schedule of [seconds, level] pairs (level 0-1)."""
    schedule = schedule or [[0.0, 1.0]]
    for obj in objects:
        for t, level in schedule:
            key(obj.data, "energy", ctx.frame(t), full[obj.name] * float(level))
        set_interp(obj.data, "LINEAR")
    for material, strength in materials:
        socket = material.node_tree.nodes["Emission"].inputs["Strength"]
        for t, level in schedule:
            socket.default_value = strength * float(level)
            socket.keyframe_insert("default_value", frame=ctx.frame(t))


def _room(ctx, name, size, wall="bunker_wall", floor="bunker_floor", ceiling="bunker_ceiling", far_wall=True):
    w, d, h = size
    boxes = [((0, 0, -0.1), (w, d, 0.2), 0), ((0, 0, h + 0.1), (w, d, 0.2), 2), ((-w / 2 - 0.1, 0, h / 2), (0.2, d, h), 1), ((w / 2 + 0.1, 0, h / 2), (0.2, d, h), 1), ((0, -d / 2 - 0.1, h / 2), (w, 0.2, h), 1)]
    if far_wall:
        boxes.append(((0, d / 2 + 0.1, h / 2), (w, 0.2, h), 1))
    merged_boxes(ctx, name, boxes, [ctx.mat(floor, roughness=0.8), ctx.mat(wall, roughness=0.85), ctx.mat(ceiling, roughness=0.9)])


def _ceiling_lights(ctx, name, size, rows, cols, energy, colour=(0.85, 0.92, 1.0)):
    w, d, h = size
    panel = ctx.palette.emissive(f"{name} panels", "lamp_cool", 4.0)
    boxes, lights, full = [], [], {}
    for r in range(rows):
        for c in range(cols):
            x, y = -w / 2 + w * (c + 0.5) / cols, -d / 2 + d * (r + 0.5) / rows
            boxes.append(((x, y, h - 0.03), (1.6, 0.5, 0.04), 0))
            lamp = military.light(ctx, f"{name}.l{r}{c}", "AREA", (x, y, h - 0.1), energy, colour, size=1.4, tag="room_lights")
            lamp.rotation_euler = (0.0, 0.0, 0.0)
            lights.append(lamp)
            full[lamp.name] = energy
    multi_box(ctx, name, boxes, [panel])
    return lights, [(panel, 4.0)], full


def _emergency(ctx, name, spots, schedule):
    red = ctx.palette.emissive(f"{name} red", "emergency_red", 8.0)
    lights, full = [], {}
    boxes = []
    for i, (x, y, z) in enumerate(spots):
        boxes.append(((x, y, z), (0.5, 0.2, 0.18), 0))
        lamp = military.light(ctx, f"{name}.{i}", "POINT", (x, y, z - 0.3), 260.0, (1.0, 0.1, 0.05), size=0.3, tag="emergency_lights")
        lights.append(lamp)
        full[lamp.name] = 260.0
    multi_box(ctx, name, boxes, [red])
    _power(ctx, lights, [(red, 8.0)], schedule or [[0.0, 0.0]], full)


def _command(ctx, spec):
    rng = ctx.rng
    size = (26.0, 18.0, 4.2)
    _room(ctx, "ops", size)
    lights, mats, full = _ceiling_lights(ctx, "ops_lights", size, 3, 4, float(spec.get("light_energy", 220.0)))
    _power(ctx, lights, mats, spec.get("power"), full)
    _emergency(ctx, "ops_emergency", [(-12.8, y, 3.6) for y in (-5.0, 3.0)] + [(12.8, y, 3.6) for y in (-5.0, 3.0)] + [(x, 8.8, 3.7) for x in (-8.0, 8.0)], spec.get("emergency"))
    counts = spec.get("counts") or [[0.0, "1,240"]]
    wall = spec.get("wall", ["map", "count", "thermal"])
    for i, kind in enumerate(wall):
        military.screen(ctx, f"wall{i}", (-8.2 + i * 8.2, 8.85, 2.3), (7.4, 3.6), kind, start=float(spec.get("blips_at", 0.0)), counts=counts, strength=float(spec.get("screen_strength", 2.2)))
    kinds = spec.get("consoles", ["thermal", "radar", "feed", "thermal", "radar", "map"])
    seats = []
    for row, y in enumerate((-4.5, 0.0, 4.0)):
        for col, x in enumerate((-8.0, -2.7, 2.7, 8.0)):
            screens = (kinds[(row * 4 + col) % len(kinds)], kinds[(row * 4 + col + 1) % len(kinds)])
            military.console(ctx, f"console{row}{col}", (x, y, 0.0), 0.0, screens, start=float(spec.get("blips_at", 0.0)), counts=counts)
            box(ctx, f"chair{row}{col}", (0.55, 0.55, 0.5), (x, y - 1.0, 0.25), ctx.mat("black", roughness=0.7))
            seats.append((x, y - 1.05))
    for i, (x, y) in enumerate(seats[: int(spec.get("operators", 10))]):
        military.soldier(ctx, f"op{i}", (x, y, 0.0), 0.0, "operate", armed=False)
    for i, spot in enumerate(spec.get("officers", [[0.0, 6.6, 180.0]])):
        military.soldier(ctx, f"officer{i}", (spot[0], spot[1], 0.0), spot[2], spot[3] if len(spot) > 3 else "look_around", float(spot[4]) if len(spot) > 4 else 0.5, armed=False)
    for i in range(int(spec.get("exhausted", 0))):
        x = -11.5 + i * 2.2 + rng.uniform(-0.3, 0.3)
        military.soldier(ctx, f"tired{i}", (x, -8.3, 0.0), 0.0, "sit")
    if spec.get("alert"):
        for i, (x, y) in enumerate(((-12.6, 0.0), (12.6, 0.0), (0.0, -8.7))):
            military.beacon(ctx, f"ops_beacon{i}", (x, y, 3.8), "emergency_red", rate=1.0, start=float(spec.get("alert_at", 0.0)))
    if spec.get("supplies"):
        for i in range(6):
            props.jerrycan(ctx, f"water{i}", (8.0 + i * 0.5, -8.2, 0.0), "jerrycan")
        box(ctx, "rations", (1.2, 0.6, 0.3), (10.5, -7.8, 0.15), ctx.mat("ration", roughness=0.9))
    ctx.anchor("wall", (0.0, 8.8, 2.3))


def _corridor(ctx, spec):
    rng = ctx.rng
    size = (3.6, 32.0, 3.2)
    _room(ctx, "corridor", size)
    pipes = [((sx * 1.6, 0, 2.7 + k * 0.18), (0.12, 32.0, 0.12), 0) for sx in (-1, 1) for k in range(2)]
    pipes += [((sx * 1.75, y, 1.2), (0.08, 0.5, 2.0), 1) for sx in (-1, 1) for y in range(-14, 15, 6)]
    multi_box(ctx, "pipes", pipes, [ctx.mat("steel_mil", roughness=0.5, metallic=0.4), ctx.mat("army_dark", roughness=0.6)])
    lights, mats, full = _ceiling_lights(ctx, "corridor_lights", size, 6, 1, float(spec.get("light_energy", 120.0)))
    _power(ctx, lights, mats, spec.get("power"), full)
    _emergency(ctx, "corridor_emergency", [(sx * 1.7, y, 2.6) for sx in (-1, 1) for y in (-10.0, 0.0, 10.0)], spec.get("emergency"))
    military.blast_door(ctx, "blast_door", (0.0, 14.2, 0.0), 0.0, close_at=spec.get("close_at"), closed=bool(spec.get("closed")))
    box(ctx, "outside", (3.4, 0.2, 3.0), (0.0, 16.4, 1.5), ctx.palette.emissive("outside light", spec.get("outside", "outside_day"), 2.5))
    for i, squad in enumerate(spec.get("runners") or []):
        for k in range(int(squad.get("count", 4))):
            x = rng.uniform(-1.1, 1.1)
            y = float(squad.get("from", 15.5)) + k * 1.4
            military.soldier(ctx, f"runner{i}_{k}", (x, y, 0.0), 180.0, "run", float(squad.get("start", 0.0)) + k * 0.35, path=[[x, y], [x * 0.6, float(squad.get("to", -8.0)) - k * 1.2]], speed=3.8)
    for i in range(int(spec.get("exhausted", 0))):
        side = -1 if i % 2 == 0 else 1
        military.soldier(ctx, f"tired{i}", (side * 1.25, -10.0 + i * 2.6, 0.0), 90.0 * -side, "sit")
    if spec.get("supplies"):
        for i in range(4):
            props.jerrycan(ctx, f"water{i}", (1.45 * (-1 if i % 2 else 1), -11.2 + i * 0.45, 0.0), "jerrycan", math.pi / 2)
        box(ctx, "rations", (0.6, 0.4, 0.25), (-1.4, -6.0, 0.13), ctx.mat("ration", roughness=0.9))
    if spec.get("bang_at") is not None:
        door = ctx.collection.objects.get("blast_door.slab")
        f0 = ctx.frame(spec["bang_at"])
        for k, t in enumerate((0, 6, 9, 20)):
            key(door, "location", f0 + t, (0.0, 0.0 if k % 2 == 0 else 0.06, 0.0))
    ctx.anchor("door", (0.0, 14.2, 1.6))


def _generator_room(ctx, spec):
    size = (14.0, 10.0, 4.6)
    _room(ctx, "plant", size, wall="concrete_mil", floor="bunker_floor")
    lights, mats, full = _ceiling_lights(ctx, "plant_lights", size, 2, 3, float(spec.get("light_energy", 160.0)), (1.0, 0.85, 0.6))
    _power(ctx, lights, mats, spec.get("power"), full)
    _emergency(ctx, "plant_emergency", [(-6.8, 0.0, 3.8), (6.8, 0.0, 3.8)], spec.get("emergency"))
    struggle = spec.get("struggle")
    for i, x in enumerate((-3.2, 3.2)):
        military.generator(ctx, f"gen{i}", (x, 0.5, 0.0), 0.0, tuple(struggle) if struggle else None)
    panels = [((x, 4.85, 1.6), (1.2, 0.2, 1.8), 0) for x in (-5.5, -4.0, 4.0, 5.5)]
    multi_box(ctx, "panels", panels, [ctx.mat("console_grey", roughness=0.6)])
    for i, x in enumerate((-5.5, -4.0, 4.0, 5.5)):
        military.screen(ctx, f"meter{i}", (x, 4.73, 1.9), (0.8, 0.5), "count", counts=[[0.0, f"{64 - i * 9}%"], [float(struggle[0]) + 0.5 if struggle else 99.0, f"{21 - i * 4}%"]], strength=1.6, label="LOAD")
    cables = [((0, y, 0.06), (11.0, 0.12, 0.12), 0) for y in (-3.0, -2.6)]
    multi_box(ctx, "cables", cables, [ctx.mat("black", roughness=0.7)])
    ctx.anchor("generators", (0.0, 0.5, 1.4))


def _position(ctx, spec):
    """A defensive position: an office in a hangar block with a sandbagged window onto daylight."""
    rng = ctx.rng
    size = (9.0, 7.0, 3.2)
    _room(ctx, "office", size, wall="hangar_grey", floor="bunker_floor", ceiling="hangar_grey", far_wall=False)
    merged_boxes(ctx, "window_wall", [((-3.25, 3.6, 1.6), (2.5, 0.25, 3.2), 0), ((3.25, 3.6, 1.6), (2.5, 0.25, 3.2), 0), ((0, 3.6, 0.5), (4.0, 0.25, 1.0), 0), ((0, 3.6, 2.85), (4.0, 0.25, 0.7), 0)], [ctx.mat("hangar_grey", roughness=0.85)])
    box(ctx, "daylight", (40.0, 0.2, 14.0), (0.0, 30.0, 3.0), ctx.palette.emissive("daylight", "outside_day", float(spec.get("daylight", 1.6))))
    merged_boxes(ctx, "yard", [((0.0, 16.0, -0.05), (40.0, 25.0, 0.1), 0)], [ctx.mat("apron", roughness=0.9)])
    military.light(ctx, "sun_in", "AREA", (0.0, 3.0, 2.0), float(spec.get("window_light", 500.0)), (1.0, 0.92, 0.78), size=3.5).rotation_euler = (math.radians(-90), 0.0, 0.0)
    military.sandbags(ctx, "sill", (-2.0, 3.25), (2.0, 3.25), 1.2)
    lights, mats, full = _ceiling_lights(ctx, "office_lights", size, 1, 2, float(spec.get("light_energy", 60.0)))
    _power(ctx, lights, mats, spec.get("power"), full)
    for i, (x, face) in enumerate(((-1.1, 0.0), (0.9, 6.0))):
        military.soldier(ctx, f"guard{i}", (x, 2.6, 0.0), face, spec.get("guard_action", "fire"), 0.2 + i * 0.3, fire_to=spec.get("fire_to"))
    military.ammo_crate(ctx, "crate", (1.8, -1.2, 0.0), math.radians(15), magazines=int(spec.get("magazines", 2)))
    military.ammo_crate(ctx, "crate_empty", (-2.6, -2.2, 0.0), math.radians(-20), magazines=0)
    brass = [((rng.uniform(-3.0, 3.0), rng.uniform(0.0, 3.0), 0.01), (0.012, 0.045, 0.012), 0) for _ in range(140)]
    merged_boxes(ctx, "casings", brass, [ctx.mat("brass", roughness=0.35, metallic=0.9)])
    for i, (x, y) in enumerate(spec.get("outside_raptors", [])):
        raptors.spawn(ctx, {"id": f"out{i}", "at": (x, y, 0.0), "action": "prowl", "path": [[x, y], [x + 8.0, y + 1.0]], "start": 0.2 * i})
    ctx.anchor("crate", (1.8, -1.2, 0.5))


def raptor_interior(ctx, spec):
    """Inside the command bunker. kind: command (the operations room: consoles, wall displays, operators,
    officers; counts, blips_at, alert, exhausted, supplies), corridor (blast door with close_at, runners,
    exhausted, bang_at), generator (struggle [start, end]) or position (a sandbagged window, soldiers
    firing, an ammo crate running low). Every kind takes power and emergency schedules of [t, level]."""
    builders = {"command": _command, "corridor": _corridor, "generator": _generator_room, "position": _position}
    builders[spec.get("kind", "command")](ctx, spec)
    if spec.get("thermal"):
        _thermal(ctx)
    return None


# ----- beyond the fence ------------------------------------------------------------------------
def _distant_base(ctx, centre, lit=True, beams=True):
    """The base on the horizon at night: a rectangle of perimeter lights, floodlight glows, dark blocks."""
    cx, cy = centre
    lamps = ctx.palette.emissive("distant lamps", "lamp_white", 30.0 if lit else 0.0)
    boxes = [((cx + x, cy + HALF[1], 2.0), (1.6, 1.6, 1.6), 0) for x in range(-300, 301, 20)]
    boxes += [((cx + sx * HALF[0], cy + y, 2.0), (1.6, 1.6, 1.6), 0) for sx in (-1, 1) for y in range(-240, 241, 40)]
    boxes += [((cx + x, cy + RUNWAY_Y + sy * 23, 0.6), (1.0, 1.0, 1.0), 0) for x in range(-320, 321, 40) for sy in (-1, 1)]
    merged_boxes(ctx, "distant_lights", boxes, [lamps])
    blocks = [((cx + x, cy + y, h / 2), (w, d, h), 0) for (x, y, w, d, h) in ((0, -20, 44, 28, 9), (120, 80, 52, 44, 19), (185, 80, 52, 44, 19), (250, 80, 52, 44, 19), (-255, -90, 10, 200, 4), (-130, 172, 150, 70, 3))]
    merged_boxes(ctx, "distant_blocks", blocks, [ctx.mat("army_dark", roughness=0.9)])
    if lit and beams:
        for i, x in enumerate((-180.0, -60.0, 60.0, 180.0)):
            military.beam(ctx, f"distant_beam{i}", (cx + x, cy + HALF[1], 14.0), (cx + x * 1.3, cy + HALF[1] + 400.0, 160.0), radius=40.0, alpha=0.05)
    ctx.tag("base_lights", lamps)


def raptor_desert(ctx, spec):
    """The open desert north of the base. Flags: night, base_at [x, y] (the lit base on the horizon),
    sensor [x, y, facing] (a camera mast in the foreground), silhouettes {from, to, count, z,
    action} (raptors along a ridge line), road [[x, y]...], the cast (raptors, hordes, convoy, helis,
    eyes), city_glow [x, y] (a city's light dome far off) and thermal."""
    rng = ctx.rng
    night = bool(spec.get("night"))
    road = spec.get("road")
    _desert(ctx, spec, flat=((-60.0, -6000.0, 60.0, 6000.0, 80.0),) if road else ((-430.0, -340.0, 430.0, 340.0, 140.0),))
    if road:
        for i in range(len(road) - 1):
            props.road(ctx, f"road{i}", tuple(road[i]), tuple(road[i + 1]), 9.0, 0.05, lines=True)
    if spec.get("base_at"):
        _distant_base(ctx, spec["base_at"], lit=bool(spec.get("base_lit", night)))
    sensor = spec.get("sensor")
    if sensor:
        x, y, face = sensor
        multi_box(ctx, "sensor", [((0, 0, 3.0), (0.25, 0.25, 6.0), 0), ((0, 0.25, 6.0), (0.7, 0.9, 0.55), 1), ((0, 0.72, 6.0), (0.45, 0.06, 0.4), 2), ((0, 0, 6.7), (0.05, 0.05, 1.4), 0), ((0, 0, 0.4), (1.4, 1.4, 0.8), 1)], [ctx.mat("steel_mil", roughness=0.5), ctx.mat("army_dark", roughness=0.6), ctx.mat("glass_mil", roughness=0.1)], (x, y, 0.0), (0, 0, math.radians(face)))
        military.beacon(ctx, "sensor_light", (x, y, 7.45), "beacon_red", rate=0.6, strength=6.0, lamp=0.0)
    line = spec.get("silhouettes")
    if line:
        (x0, y0), (x1, y1) = line["from"], line["to"]
        z = float(line.get("z", 0.0))
        for k in range(int(line.get("count", 12))):
            u = (k + rng.uniform(0.2, 0.8)) / int(line.get("count", 12))
            raptors.spawn(ctx, {"id": f"ridge{k}", "at": (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + rng.uniform(-3, 3), z), "face": float(line.get("face", 180.0)) + rng.uniform(-30, 30), "action": line.get("action", "idle"), **({"screech_at": float(line["screech_at"]) + rng.uniform(0, 1.5)} if line.get("screech_at") is not None and k % 4 == 0 else {})})
    glow = spec.get("city_glow")
    if glow:
        dome = military.glow_material("city glow", (1.0, 0.55, 0.28), 0.7, 0.12)
        obj = ico(ctx, "city_glow", 1.0, (glow[0], glow[1], 0.0), dome, subdiv=3, smooth=True)
        obj.scale = (1500.0, 400.0, 170.0)
        obj.visible_shadow = False
        lamps = [((glow[0] + rng.uniform(-900, 900), glow[1] + rng.uniform(-150, 150), rng.uniform(2.0, 60.0)), (5.0, 5.0, 5.0), 0) for _ in range(160)]
        merged_boxes(ctx, "city_lights", lamps, [ctx.palette.emissive("city lamps", "lamp_warm", 20.0)])
    _cast(ctx, spec, night)
    if spec.get("thermal"):
        _thermal(ctx)
    return None


# ----- the thermal camera ----------------------------------------------------------------------
def _thermal(ctx):
    """Re-shade the shot as a white-hot thermal picture: raptors and soldiers glow, engines and lit
    rooms are warm, ground and buildings cold purple; every light and the haze go out."""
    hot = ctx.palette.emissive("thermal hot", "thermal_hot", 7.0)
    warm = ctx.palette.emissive("thermal warm", "thermal_warm", 2.5)
    cold = ctx.palette.emissive("thermal cold", "thermal_cold", 1.0)
    ground = _thermal_ground(ctx)
    hot_objs = {o.name for o in ctx.tagged("raptor") + ctx.tagged("soldier") + ctx.tagged("eyes")}
    warm_objs = {o.name for o in ctx.tagged("vehicles") + ctx.tagged("bunker") + ctx.tagged("muzzle")}
    for obj in ctx.scene.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
            continue
        if obj.name.startswith("Haze") or obj.name.endswith(".beam") or "beam" in obj.name:
            obj.hide_render = True
            continue
        if obj.type not in ("MESH", "FONT", "CURVE"):
            continue
        if obj.name in hot_objs:
            material = hot
        elif obj.name in warm_objs:
            material = warm
        elif obj.name == "ground" or obj.name.startswith(("ridge", "range", "joshua", "scrub", "road")):
            material = ground
        else:
            material = cold
        if not obj.data.materials:
            obj.data.materials.append(material)
        for i in range(len(obj.data.materials)):
            obj.data.materials[i] = material
    strength = getattr(ctx, "world_strength", None)
    if strength is not None:
        strength.default_value = 0.0


def _thermal_ground(ctx):
    """Cold ground with blotches of retained warmth, so the field is not a flat colour."""
    material = bpy.data.materials.new("thermal ground")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    coords = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.006
    noise.inputs["Detail"].default_value = 5.0
    links.new(coords.outputs["Object"], noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (*ctx.palette.colour("thermal_cold"), 1.0)
    ramp.color_ramp.elements[1].position = 0.7
    ramp.color_ramp.elements[1].color = (*ctx.palette.colour("thermal_ground"), 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs[0])
    emit = nodes.new("ShaderNodeEmission")
    links.new(ramp.outputs[0], emit.inputs["Color"])
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(emit.outputs[0], out.inputs["Surface"])
    return material


BUILDERS = {"raptor_base": raptor_base, "raptor_interior": raptor_interior, "raptor_desert": raptor_desert}
FOG_EXTENT = {"raptor_base": (2400, 2400, 400), "raptor_interior": (0, 0, 0), "raptor_desert": (6000, 6000, 600)}


def build(ctx, spec):
    return BUILDERS[spec["type"]](ctx, spec)
