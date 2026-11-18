"""Low-poly velociraptors: rigged animals for close shots (run, prowl, walk, idle, screech, leap,
fall, lie), merged silhouettes for distant packs and rings of raptors circling a building, and
eye-shine for night shots.

A raptor faces local +Y; its root's rotation Z is the heading. Every part is tagged 'raptor'."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from mathutils import Vector

from studio.blender.primitives import add_noise, empty, key, multi_box, parent, set_interp
from studio.core.motion import heading, polyline_length, unwrap

GAITS = {
    # period (s), leg swing (deg), body bob (m), body pitch (deg), speed (m/s), head pitch (deg)
    "walk": dict(period=0.95, swing=26.0, bob=0.03, pitch=2.0, speed=1.8, head=0.0),
    "prowl": dict(period=1.3, swing=20.0, bob=0.02, pitch=1.5, speed=1.1, head=-12.0),
    "run": dict(period=0.44, swing=52.0, bob=0.07, pitch=5.0, speed=11.0, head=6.0),
}
HIP = 1.02  # body height above the feet
REST = (0.0, 0.0, 0.0)


@dataclass
class Raptor:
    id: str
    root: object
    body: object
    head: object
    jaw: object
    tail: list
    legs: dict
    arms: dict


def _materials(ctx):
    return [ctx.mat("raptor_skin", roughness=0.85), ctx.mat("raptor_stripe", roughness=0.85), ctx.mat("raptor_belly", roughness=0.9), ctx.mat("raptor_claw", roughness=0.5), ctx.palette.emissive("raptor eye", "raptor_eye", 1.5), ctx.mat("raptor_mouth", roughness=0.6)]


def build(ctx, spec):
    rng = ctx.rng
    rid = str(spec["id"])
    s = float(spec.get("scale", 1.0)) * rng.uniform(0.92, 1.08)
    mats = _materials(ctx)
    at = list(spec.get("at", (0.0, 0.0)))
    root = empty(ctx, rid, (float(at[0]), float(at[1]), float(at[2]) if len(at) > 2 else 0.0))
    root.rotation_euler = (0.0, 0.0, math.radians(float(spec.get("face", 0.0))))
    root.scale = (s, s, s)
    boxes = [((0, 0.0, 0.0), (0.46, 1.15, 0.52), 0), ((0, 0.52, 0.05), (0.40, 0.42, 0.50), 0), ((0, -0.05, -0.22), (0.36, 0.95, 0.12), 2)]
    boxes += [((0, -0.42 + k * 0.2, 0.265), (0.48, 0.06, 0.04), 1) for k in range(5)]
    boxes += [((side * 0.235, -0.32 + k * 0.2, 0.06), (0.02, 0.06, 0.30), 1) for side in (-1, 1) for k in range(4)]
    body = multi_box(ctx, f"{rid}.body", boxes, mats, bevel=0.04)
    body.location = (0.0, 0.0, HIP)
    parent(body, root)
    head_boxes = [((0, 0.04, 0.10), (0.22, 0.26, 0.30), 0), ((0, 0.14, 0.32), (0.19, 0.22, 0.24), 0), ((0, 0.32, 0.46), (0.25, 0.34, 0.22), 0), ((0, 0.60, 0.42), (0.17, 0.34, 0.14), 0), ((0, 0.18, 0.06), (0.16, 0.2, 0.16), 2)]
    head_boxes += [((side * 0.115, 0.36, 0.55), (0.05, 0.14, 0.04), 1) for side in (-1, 1)]
    head_boxes += [((side * 0.128, 0.34, 0.49), (0.02, 0.06, 0.05), 4) for side in (-1, 1)]
    head_boxes += [((0, 0.62, 0.345), (0.15, 0.30, 0.03), 5)]
    head = multi_box(ctx, f"{rid}.head", head_boxes, mats, bevel=0.03)
    head.location = (0.0, 0.68, 0.10)
    parent(head, body)
    jaw = multi_box(ctx, f"{rid}.jaw", [((0, 0.16, -0.03), (0.15, 0.34, 0.07), 2), ((0, 0.16, 0.012), (0.12, 0.30, 0.02), 5)], mats, bevel=0.015)
    jaw.location = (0.0, 0.42, 0.37)
    parent(jaw, head)
    tail, holder, y0 = [], body, -0.55
    for k, (width, length) in enumerate(((0.30, 0.75), (0.20, 0.80), (0.11, 0.85))):
        segment = multi_box(ctx, f"{rid}.tail{k}", [((0, -length / 2, 0), (width, length, width * 0.95), 0), ((0, -length * 0.5, width * 0.5), (width * 1.02, 0.06, 0.03), 1)], mats, bevel=0.02)
        segment.location = (0.0, y0, 0.06 if k == 0 else 0.0)
        parent(segment, holder)
        tail.append(segment)
        holder, y0 = segment, -length
    legs = {}
    for name, x in (("l", 0.21), ("r", -0.21)):
        leg = multi_box(ctx, f"{rid}.leg_{name}", [((0, 0.06, -0.22), (0.20, 0.34, 0.48), 0), ((0, -0.06, -0.58), (0.12, 0.15, 0.38), 0), ((0, -0.01, -0.85), (0.09, 0.10, 0.22), 0), ((0, 0.10, -0.97), (0.15, 0.32, 0.06), 0), ((0, 0.07, -0.89), (0.035, 0.10, 0.13), 3)], mats, bevel=0.02)
        leg.location = (x, -0.02, -0.02)
        parent(leg, body)
        legs[name] = leg
    arms = {}
    for name, x in (("l", 0.17), ("r", -0.17)):
        arm = multi_box(ctx, f"{rid}.arm_{name}", [((0, 0.06, -0.12), (0.07, 0.10, 0.28), 0), ((0, 0.14, -0.26), (0.06, 0.12, 0.05), 3)], mats, bevel=0.015)
        arm.location = (x, 0.62, -0.02)
        arm.rotation_euler = (math.radians(35), 0.0, 0.0)
        parent(arm, body)
        arms[name] = arm
    for obj in (root, body, head, jaw, *tail, *legs.values(), *arms.values()):
        ctx.tag("raptor", obj)
    raptor = Raptor(rid, root, body, head, jaw, tail, legs, arms)
    ctx.objects[rid] = root
    return raptor


def _cycle(ctx, r, f0, f1, gait):
    g = GAITS[gait]
    period = g["period"] * ctx.fps
    step = max(2, round(period / 6))
    swing, pitch = math.radians(g["swing"]), math.radians(g["pitch"])
    lean = math.radians(-4.0 if gait == "run" else 0.0)
    f = f0
    while f <= f1 + step:
        t = (f - f0) / period
        for name, phase in (("l", 0.0), ("r", 0.5)):
            key(r.legs[name], "rotation_euler", f, (swing * math.sin(math.tau * (t - phase)), 0.0, 0.0))
        bob = math.sin(math.tau * 2 * t)
        key(r.body, "location", f, (0.0, 0.0, HIP + g["bob"] * bob))
        key(r.body, "rotation_euler", f, (lean + pitch * bob * 0.5, 0.0, 0.0))
        key(r.head, "rotation_euler", f, (math.radians(g["head"]) - pitch * bob * 0.5, 0.0, 0.0))  # the head stays level as the body bobs
        for k, segment in enumerate(r.tail):
            key(segment, "rotation_euler", f, (math.radians(3.0) * math.sin(math.tau * 2 * t + k), 0.0, math.radians(5.0 + 3.0 * k) * math.sin(math.tau * t - 0.6 * k)))
        f += step
    for part in (*r.legs.values(), r.body, r.head, *r.tail):
        set_interp(part, "SINE", "EASE_IN_OUT")


def _idle(ctx, r, seed, head=True, start=1):
    rng = random.Random(seed)
    f = start
    while f <= ctx.frames + 10:
        t = (f - 1) / ctx.fps
        key(r.body, "location", f, (0.0, 0.0, HIP + 0.012 * math.sin(math.tau * t / 1.8 + seed)))
        for k, segment in enumerate(r.tail):
            key(segment, "rotation_euler", f, (0.0, 0.0, math.radians(8.0 + 4.0 * k) * math.sin(math.tau * t / 2.6 + seed - 0.7 * k)))
        f += 10
    set_interp(r.body, "SINE", "EASE_IN_OUT")
    for segment in r.tail:
        set_interp(segment, "SINE", "EASE_IN_OUT")
    if not head:
        return
    # bird-like head snaps: hold a pose, then turn sharply to the next
    f, pose = 1 + rng.randrange(20), REST
    key(r.head, "rotation_euler", 1, pose)
    while f < ctx.frames:
        key(r.head, "rotation_euler", f, pose)
        pose = (math.radians(rng.uniform(-10.0, 12.0)), 0.0, math.radians(rng.uniform(-35.0, 35.0)))
        key(r.head, "rotation_euler", f + 4, pose)
        f += rng.randint(14, 40)
    set_interp(r.head, "QUAD", "EASE_OUT")


def screech(ctx, r, start, hold=0.8):
    """Head up, jaw wide, hold, close (the call itself is a separate 'screech' sfx cue)."""
    f0 = ctx.frame(start)
    up, hold_end, close = f0 + round(0.2 * ctx.fps), f0 + round((0.2 + hold) * ctx.fps), f0 + round((0.6 + hold) * ctx.fps)
    for frame, head_x, jaw_x in ((f0, 0.0, 0.0), (up, 30.0, -40.0), (hold_end, 26.0, -36.0), (close, 0.0, 0.0)):
        key(r.head, "rotation_euler", frame, (math.radians(head_x), 0.0, 0.0))
        key(r.jaw, "rotation_euler", frame, (math.radians(jaw_x), 0.0, 0.0))
    add_noise(r.head, "rotation_euler", 0.03, up, hold_end, scale=1.5)
    set_interp(r.jaw, "QUAD", "EASE_OUT")


def lie(ctx, r):
    """Resting: belly on the ground, legs folded under, tail and head low."""
    key(r.body, "location", 1, (0.0, 0.0, 0.34))
    for leg in r.legs.values():
        key(leg, "rotation_euler", 1, (math.radians(82), 0.0, 0.0))
    key(r.head, "rotation_euler", 1, (math.radians(-18), 0.0, 0.0))
    for k, segment in enumerate(r.tail):
        key(segment, "rotation_euler", 1, (math.radians(-6 if k == 0 else 0), 0.0, math.radians(12.0 * (k + 1))))


def fall(ctx, r, f0, side=1.0):
    """Tumble onto one side and lie still (the first wave falling at the fence)."""
    loc, rz = r.root.location.copy(), r.root.rotation_euler.z
    forward = Vector((-math.sin(rz), math.cos(rz), 0.0))
    key(r.root, "rotation_euler", f0, (0.0, 0.0, rz))
    key(r.root, "rotation_euler", f0 + 12, (0.0, math.radians(84.0 * side), rz))
    key(r.root, "location", f0, loc)
    key(r.root, "location", f0 + 12, loc + forward * 1.6 + Vector((0.0, 0.0, 0.18)))
    for leg in r.legs.values():
        key(leg, "rotation_euler", f0 + 12, (math.radians(30.0), 0.0, 0.0))
    set_interp(r.root, "QUAD", "EASE_OUT")


def leap(ctx, r, start, target, height=1.8, duration=0.7):
    """Crouch, spring onto `target` (x, y, z) in an arc and land there."""
    f0 = ctx.frame(start)
    f1 = f0 + max(4, round(duration * ctx.fps))
    p0, p1 = r.root.location.copy(), Vector(target)
    rz = unwrap(r.root.rotation_euler.z, heading(p0, p1))
    key(r.root, "rotation_euler", max(1, f0 - 6), (0.0, 0.0, rz))
    key(r.body, "location", max(1, f0 - 6), (0.0, 0.0, HIP))
    key(r.body, "location", f0, (0.0, 0.0, HIP - 0.25))
    key(r.body, "location", f0 + 3, (0.0, 0.0, HIP))
    steps = 6
    for k in range(steps + 1):
        u = k / steps
        key(r.root, "location", f0 + round((f1 - f0) * u), p0.lerp(p1, u) + Vector((0.0, 0.0, height * 4.0 * u * (1.0 - u))))
    for leg in r.legs.values():
        key(leg, "rotation_euler", f0, (math.radians(-20.0), 0.0, 0.0))
        key(leg, "rotation_euler", f0 + 4, (math.radians(-45.0), 0.0, 0.0))
        key(leg, "rotation_euler", f1, (0.0, 0.0, 0.0))
    for arm in r.arms.values():
        key(arm, "rotation_euler", f0 + 4, (math.radians(80.0), 0.0, 0.0))
        key(arm, "rotation_euler", f1 + 6, (math.radians(35.0), 0.0, 0.0))
    set_interp(r.root, "LINEAR", path="location")


def move_along(ctx, r, path, f0, f1, gait, face_at=None):
    points = [Vector((float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else r.root.location.z)) for p in path]
    total = polyline_length(points)
    previous = r.root.rotation_euler.z
    travelled = 0.0
    key(r.root, "location", max(1, f0 - 1), points[0])
    for i, point in enumerate(points):
        if i:
            travelled += (points[i] - points[i - 1]).length
        frame = f0 + round((f1 - f0) * (travelled / total if total else 0.0))
        key(r.root, "location", frame, point)
        if i < len(points) - 1:
            previous = unwrap(previous, heading(point, points[i + 1]))
            key(r.root, "rotation_euler", max(1, frame - 2), (0.0, 0.0, r.root.rotation_euler.z))
            key(r.root, "rotation_euler", frame + 3, (0.0, 0.0, previous))
    if face_at:
        key(r.root, "rotation_euler", f1 + 6, (0.0, 0.0, unwrap(previous, heading(points[-1], (float(face_at[0]), float(face_at[1]), 0.0)))))
    set_interp(r.root, "LINEAR", path="location")
    set_interp(r.root, "SINE", "EASE_IN_OUT", path="rotation_euler")
    _cycle(ctx, r, f0, min(f1, ctx.frames + 10), gait)


def animate(ctx, r, spec):
    action = spec.get("action", "idle")
    f0 = ctx.frame(spec.get("start", 0.0))
    seed = sum(map(ord, r.id)) % 97
    if action in GAITS:
        speed = float(spec.get("speed", GAITS[action]["speed"]))
        loc = r.root.location
        path = spec.get("path") or [[loc.x, loc.y], [loc.x, loc.y + speed * ctx.duration]]
        f1 = f0 + max(2, round(polyline_length(path) / speed * ctx.fps))  # a path longer than the shot runs on past its end
        move_along(ctx, r, path, f0, f1, action, spec.get("face_at"))
        if spec.get("fall"):
            fall(ctx, r, f1, 1.0 if seed % 2 else -1.0)
        elif f1 < ctx.frames:
            _idle(ctx, r, seed, head=False, start=f1 + 4)
    elif action == "lie":
        lie(ctx, r)
    elif action == "leap":
        _idle(ctx, r, seed, head=False)
        leap(ctx, r, float(spec.get("start", 0.0)), spec["target"], float(spec.get("height", 1.8)))
    else:
        if spec.get("face_at"):
            r.root.rotation_euler.z = heading(r.root.location, spec["face_at"])
        _idle(ctx, r, seed, head=spec.get("screech_at") is None)
    if spec.get("screech_at") is not None:
        screech(ctx, r, float(spec["screech_at"]), float(spec.get("hold", 0.8)))


def spawn(ctx, spec):
    """One raptor, or a pack (spec has `count` and `area` [x, y, w, d]) running `to` a point.
    `fall` (0-1) is the share of a running pack that falls before reaching it."""
    if "count" not in spec:
        r = build(ctx, spec)
        animate(ctx, r, spec)
        return [r]
    rng = ctx.rng
    x, y, w, d = spec["area"]
    out = []
    for i in range(int(spec["count"])):
        sub = {k: v for k, v in spec.items() if k not in ("count", "area", "to", "jitter", "stagger", "fall", "screech_chance")}
        sub["id"] = f"{spec['id']}_{i:02d}"
        px, py = x + rng.uniform(-w / 2, w / 2), y + rng.uniform(-d / 2, d / 2)
        sub["at"] = (px, py, float(spec.get("z", 0.0)))
        sub["start"] = float(spec.get("start", 0.0)) + rng.uniform(0.0, float(spec.get("stagger", 0.6)))
        to = spec.get("to")
        action = spec.get("action", "run")
        jitter = float(spec.get("jitter", 3.0))
        if action in GAITS and to:
            end = [to[0] + (px - x) * 0.4 + rng.uniform(-jitter, jitter), to[1] + (py - y) * 0.4 + rng.uniform(-jitter, jitter)]
            if rng.random() < float(spec.get("fall", 0.0)):
                share = rng.uniform(0.35, 0.8)
                end = [px + (end[0] - px) * share, py + (end[1] - py) * share]
                sub["fall"] = True
            sub["path"] = [[px, py], end]
        elif to:
            sub["face_at"] = [to[0] + rng.uniform(-2, 2), to[1] + rng.uniform(-2, 2)]
        elif action in GAITS:
            sub["face"] = float(spec.get("face", 0.0)) + rng.uniform(-8, 8)
        else:
            sub["face"] = float(spec.get("face", rng.uniform(0, 360))) + rng.uniform(-40, 40)
        if spec.get("screech_chance") and rng.random() < float(spec["screech_chance"]):
            sub["screech_at"] = float(spec.get("start", 0.0)) + rng.uniform(0.3, 2.5)
        out.extend(spawn(ctx, sub))
    return out


def _silhouette(rng, ox, oy, oz, s, eyes=False):
    stride = rng.uniform(-0.3, 0.3)
    boxes = [((ox, oy, oz + HIP * s), (0.44 * s, 1.2 * s, 0.5 * s), 0), ((ox, oy + 0.85 * s, oz + 1.35 * s), (0.22 * s, 0.55 * s, 0.28 * s), 0), ((ox, oy + 1.15 * s, oz + 1.42 * s), (0.16 * s, 0.35 * s, 0.14 * s), 0), ((ox, oy - 1.3 * s, oz + 1.06 * s), (0.20 * s, 1.6 * s, 0.18 * s), 0)]
    boxes += [((ox + side * 0.17 * s, oy + side * stride * s, oz + 0.5 * s), (0.13 * s, 0.22 * s, 0.95 * s), 0) for side in (-1, 1)]
    if eyes:
        boxes += [((ox + side * 0.1 * s, oy + 1.0 * s, oz + 1.5 * s), (0.16 * s, 0.1 * s, 0.12 * s), 1) for side in (-1, 1)]
    return boxes


def _materials_flat(ctx, name, eyes):
    mats = [ctx.mat("raptor_skin", roughness=0.85)]
    if eyes:
        mats.append(ctx.palette.emissive(f"{name} eyeshine", (1.0, 0.75, 0.2), 40.0))
    return mats


def horde(ctx, name, count, centre, extent=(160.0, 80.0), path=None, start=0.0, end=None, groups=8, z=0.0, facing=None, speed=None, eyes=False, scale=1.0):
    """Thousands of raptors as a few merged meshes sweeping along `path` (local +Y faces the travel).
    eyes=True adds eye-shine so the pack reads at night."""
    rng = ctx.rng
    mats = _materials_flat(ctx, name, eyes)
    root = empty(ctx, name, (centre[0], centre[1], z))
    if path and len(path) > 1:
        root.rotation_euler.z = heading(path[0], path[1])
    elif facing is not None:
        root.rotation_euler.z = math.radians(facing)
    w, d = extent
    per = max(1, count // groups)
    for g in range(groups):
        gx, gy = rng.uniform(-w * 0.35, w * 0.35), rng.uniform(-d * 0.35, d * 0.35)
        boxes = []
        for _ in range(per):
            boxes += _silhouette(rng, gx + rng.gauss(0.0, w * 0.09), gy + rng.gauss(0.0, d * 0.09), 0.0, scale * rng.uniform(0.88, 1.1), eyes)
        group = multi_box(ctx, f"{name}.g{g}", boxes, mats)
        parent(group, root)
        key(group, "location", 1, (0.0, 0.0, 0.0))
        add_noise(group, "location", 1.2, 1, ctx.frames, scale=10.0, phase=g * 2.1)
        ctx.tag("horde", group)
        ctx.tag("raptor", group)
    if path:
        points = [Vector((p[0], p[1], z)) for p in path]
        f0 = ctx.frame(start)
        total = polyline_length(points)
        f1 = f0 + round(total / speed * ctx.fps) if speed else (ctx.frame(end) if end is not None else ctx.frames)
        travelled = 0.0
        key(root, "location", 1, points[0])
        for i, point in enumerate(points):
            if i:
                travelled += (points[i] - points[i - 1]).length
            key(root, "location", f0 + round((f1 - f0) * (travelled / total if total else 0.0)), point)
        set_interp(root, "LINEAR", path="location")
    ctx.objects[name] = root
    return root


def ring(ctx, name, centre, radius, count, spread=6.0, spin=0.05, eyes=False, z=0.0, scale=1.0):
    """Raptors circling a point (a building under siege): a merged ring that turns slowly, each
    animal facing along the circle. `spin` is turns per second."""
    rng = ctx.rng
    mats = _materials_flat(ctx, name, eyes)
    root = empty(ctx, name, (centre[0], centre[1], z))
    boxes = []
    for _ in range(count):
        a = rng.uniform(0.0, math.tau)
        rr = radius + rng.uniform(-spread / 2, spread / 2)
        ox, oy = rr * math.cos(a), rr * math.sin(a)
        # axis-aligned boxes cannot rotate, so each animal faces the nearest of +-X / +-Y along the circle
        tangent = (-math.sin(a), math.cos(a))
        local = _silhouette(rng, 0.0, 0.0, 0.0, scale * rng.uniform(0.88, 1.1), eyes)
        for (bx, by, bz), (sx, sy, sz), index in local:
            if abs(tangent[0]) > abs(tangent[1]):
                sign = 1.0 if tangent[0] > 0 else -1.0
                boxes.append(((ox + by * sign, oy + bx, bz), (sy, sx, sz), index))
            else:
                sign = 1.0 if tangent[1] > 0 else -1.0
                boxes.append(((ox + bx, oy + by * sign, bz), (sx, sy, sz), index))
    obj = multi_box(ctx, f"{name}.ring", boxes, mats)
    parent(obj, root)
    key(root, "rotation_euler", 1, (0.0, 0.0, 0.0))
    key(root, "rotation_euler", ctx.frames, (0.0, 0.0, math.tau * spin * ctx.frames / ctx.fps))
    set_interp(root, "LINEAR", path="rotation_euler")
    add_noise(obj, "location", 0.4, 1, ctx.frames, scale=8.0)
    ctx.tag("raptor", obj)
    ctx.tag("horde", obj)
    ctx.objects[name] = root
    return root


def resting(ctx, name, points, scale=1.0):
    """Static lying raptors (merged) at world points (tag: raptor)."""
    rng = ctx.rng
    boxes = []
    for x, y, z in points:
        s = scale * rng.uniform(0.9, 1.1)
        if rng.random() < 0.5:
            boxes += [((x, y, z + 0.32 * s), (0.44 * s, 1.2 * s, 0.42 * s), 0), ((x, y + 0.9 * s, z + 0.4 * s), (0.2 * s, 0.7 * s, 0.22 * s), 0), ((x + 0.5 * s, y - 1.2 * s, z + 0.12 * s), (0.18 * s, 1.5 * s, 0.16 * s), 0)]
        else:
            boxes += [((x, y, z + 0.32 * s), (1.2 * s, 0.44 * s, 0.42 * s), 0), ((x + 0.9 * s, y, z + 0.4 * s), (0.7 * s, 0.2 * s, 0.22 * s), 0), ((x - 1.2 * s, y + 0.5 * s, z + 0.12 * s), (1.5 * s, 0.18 * s, 0.16 * s), 0)]
    obj = multi_box(ctx, name, boxes, [ctx.mat("raptor_skin", roughness=0.85)])
    ctx.tag("raptor", obj)
    return obj


def eyes(ctx, name, points, strength=9.0, size=0.07):
    """Pairs of eye-shine dots for night shots (tag: eyes)."""
    glow = ctx.palette.emissive(f"{name} eyeshine", (1.0, 0.75, 0.2), strength)
    boxes = []
    for x, y, z in points:
        for side in (-1, 1):
            boxes.append(((x + side * size * 1.4, y, z), (size, size, size * 0.7), 0))
    obj = multi_box(ctx, name, boxes, [glow])
    ctx.tag("eyes", obj)
    return obj
