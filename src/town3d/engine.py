"""Meshes, materials and the bridge to the C renderer (raster.c)."""
from __future__ import annotations

import ctypes
import hashlib
import math
import os
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np

SOURCE = Path(__file__).with_name("raster.c")
F32 = np.float32


class _Frame(ctypes.Structure):
    """Mirrors the Frame struct in raster.c, field for field."""
    _fields_ = [
        ("ntri", ctypes.c_int32), ("nmat", ctypes.c_int32), ("ntex", ctypes.c_int32),
        ("npoint", ctypes.c_int32), ("nsprite", ctypes.c_int32),
        ("verts", ctypes.c_void_p), ("tri_mat", ctypes.c_void_p), ("mats", ctypes.c_void_p),
        ("tex", ctypes.c_void_p), ("tex_size", ctypes.c_void_p),
        ("points", ctypes.c_void_p), ("sprites", ctypes.c_void_p),
        ("cam", ctypes.c_float * 12), ("focal", ctypes.c_float), ("near_z", ctypes.c_float),
        ("sun", ctypes.c_float * 3), ("sun_col", ctypes.c_float * 3), ("sky_col", ctypes.c_float * 3),
        ("ground_col", ctypes.c_float * 3), ("shadow_center", ctypes.c_float * 3),
        ("shadow_radius", ctypes.c_float), ("shadow_strength", ctypes.c_float),
        ("ao_strength", ctypes.c_float), ("ao_radius", ctypes.c_float),
        ("fog_col", ctypes.c_float * 3), ("fog_start", ctypes.c_float), ("fog_end", ctypes.c_float),
    ]


_LIB = None


def library():
    """Compile the renderer once per source version and load it."""
    global _LIB
    if _LIB is None:
        digest = hashlib.sha1(SOURCE.read_bytes()).hexdigest()[:12]
        target = Path(tempfile.gettempdir()) / f"town-raster-{digest}.so"
        if not target.exists():
            part = target.with_name(f"{target.name}.{os.getpid()}")
            subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC",
                            str(SOURCE), "-o", str(part), "-lm"], check=True)
            os.replace(part, target)
        _LIB = ctypes.CDLL(str(target))
        _LIB.render.argtypes = [ctypes.POINTER(_Frame), ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                ctypes.c_void_p, ctypes.c_void_p]
        _LIB.render.restype = None
    return _LIB


# ---------------------------------------------------------------- transforms

def identity() -> np.ndarray:
    return np.eye(4)


def move(x=0.0, y=0.0, z=0.0) -> np.ndarray:
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def scale(x=1.0, y=None, z=None) -> np.ndarray:
    y = x if y is None else y
    z = x if z is None else z
    return np.diag((x, y, z, 1.0))


def rot_x(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array(((1, 0, 0, 0), (0, c, -s, 0), (0, s, c, 0), (0, 0, 0, 1)), float)


def rot_y(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, 0, s, 0), (0, 1, 0, 0), (-s, 0, c, 0), (0, 0, 0, 1)), float)


def rot_z(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0, 0), (s, c, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)), float)


def chain(*matrices: np.ndarray) -> np.ndarray:
    out = np.eye(4)
    for m in matrices:
        out = out @ m
    return out


def align_y(direction) -> np.ndarray:
    """A rotation that turns the +Y axis towards `direction`."""
    d = np.asarray(direction, float)
    d = d / (np.linalg.norm(d) or 1)
    helper = np.array((0.0, 0.0, 1.0)) if abs(d[2]) < 0.9 else np.array((1.0, 0.0, 0.0))
    x = np.cross(d, helper)
    x /= np.linalg.norm(x)
    z = np.cross(x, d)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = x, d, z
    return m


# ---------------------------------------------------------------- meshes
# A mesh is an array of shape (triangles, 3 corners, 8): position, normal, uv.

def _grid(points: np.ndarray, normals: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """Triangles from a (rows, cols) grid of vertices."""
    data = np.concatenate((points, normals, uv), axis=2).astype(F32)
    a, b = data[:-1, :-1], data[:-1, 1:]
    c, d = data[1:, 1:], data[1:, :-1]
    first = np.stack((a, b, c), axis=2).reshape(-1, 3, 8)
    second = np.stack((a, c, d), axis=2).reshape(-1, 3, 8)
    return np.concatenate((first, second))


def _ticks(half: float, radius: float, segments: int) -> np.ndarray:
    angles = np.linspace(0, math.pi / 4, segments + 1)
    edge = (half - radius) + radius * np.tan(angles)
    return np.concatenate((-edge[::-1], edge))


def _rounded_face(half: np.ndarray, radius: float, segments: int, axis: int, sign: int, grow: float = 0.0):
    u_axis, v_axis = [(2, 1), (0, 2), (0, 1)][axis]
    u = _ticks(half[u_axis], radius, segments)
    v = _ticks(half[v_axis], radius, segments)
    uu, vv = np.meshgrid(u, v)
    p = np.zeros(uu.shape + (3,))
    p[..., axis] = sign * half[axis]
    p[..., u_axis], p[..., v_axis] = uu, vv
    core = np.clip(p, -(half - radius), half - radius)
    n = p - core
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    p = core + n * (radius + grow)
    uv = np.stack(((uu + half[u_axis]) / (2 * half[u_axis]), 1 - (vv + half[v_axis]) / (2 * half[v_axis])), axis=2)
    return _grid(p, n, uv)


@lru_cache(maxsize=1024)
def box(w: float, h: float, d: float, radius: float = 0.08, segments: int = 2) -> np.ndarray:
    """A box with rounded edges, centred on the origin."""
    half = np.array((w, h, d), float) / 2
    radius = min(radius, float(half.min()) * 0.98)
    mesh = np.concatenate([_rounded_face(half, radius, segments, axis, sign)
                           for axis in range(3) for sign in (-1, 1)])
    mesh.setflags(write=False)
    return mesh


@lru_cache(maxsize=256)
def panel(w: float, h: float, d: float, radius: float, grow: float = 0.008, segments: int = 3) -> np.ndarray:
    """The front skin of a rounded box, for faces and prints on clothes."""
    half = np.array((w, h, d), float) / 2
    radius = min(radius, float(half.min()) * 0.98)
    mesh = _rounded_face(half, radius, segments, 2, 1, grow)
    mesh.setflags(write=False)
    return mesh


@lru_cache(maxsize=512)
def cylinder(bottom: float, top: float, height: float, sides: int = 20) -> np.ndarray:
    """A cylinder or cone standing on the origin."""
    a = np.linspace(0, 2 * math.pi, sides + 1)
    cos, sin = np.cos(a), np.sin(a)
    slope = (bottom - top) / height if height else 0
    normals = np.stack((cos, np.full_like(cos, slope), sin), axis=1)
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    rows = [np.stack((cos * r, np.full_like(cos, y), sin * r), axis=1) for r, y in ((bottom, 0.0), (top, height))]
    uv = np.stack([np.stack((a / (2 * math.pi), np.full_like(a, v)), axis=1) for v in (1.0, 0.0)])
    parts = [_grid(np.stack(rows), np.stack((normals, normals)), uv)]
    for radius, y, up in ((bottom, 0.0, -1.0), (top, height, 1.0)):
        if radius <= 0:
            continue
        ring = np.stack((cos * radius, np.full_like(cos, y), sin * radius), axis=1)
        centre = np.tile((0.0, y, 0.0), (len(a), 1))
        normal = np.tile((0.0, up, 0.0), (len(a), 1))
        flat = np.stack((0.5 + cos * 0.5, 0.5 + sin * 0.5), axis=1)
        parts.append(_grid(np.stack((centre, ring)), np.stack((normal, normal)),
                           np.stack((np.full_like(flat, 0.5), flat))))
    mesh = np.concatenate(parts)
    mesh.setflags(write=False)
    return mesh


@lru_cache(maxsize=64)
def sphere(rows: int = 14, cols: int = 20) -> np.ndarray:
    """A unit sphere; scale it into balls and ellipsoids."""
    lat = np.linspace(-math.pi / 2, math.pi / 2, rows + 1)
    lon = np.linspace(0, 2 * math.pi, cols + 1)
    ll, tt = np.meshgrid(lon, lat)
    p = np.stack((np.cos(tt) * np.cos(ll), np.sin(tt), np.cos(tt) * np.sin(ll)), axis=2)
    uv = np.stack((ll / (2 * math.pi), 0.5 - tt / math.pi), axis=2)
    mesh = _grid(p, p, uv)
    mesh.setflags(write=False)
    return mesh


@lru_cache(maxsize=64)
def torus(radius: float, tube: float, sides: int = 36, around: int = 10) -> np.ndarray:
    """A ring lying in the XY plane."""
    a = np.linspace(0, 2 * math.pi, sides + 1)
    b = np.linspace(0, 2 * math.pi, around + 1)
    aa, bb = np.meshgrid(a, b)
    n = np.stack((np.cos(bb) * np.cos(aa), np.cos(bb) * np.sin(aa), np.sin(bb)), axis=2)
    centre = np.stack((np.cos(aa) * radius, np.sin(aa) * radius, np.zeros_like(aa)), axis=2)
    uv = np.stack((aa / (2 * math.pi), bb / (2 * math.pi)), axis=2)
    mesh = _grid(centre + n * tube, n, uv)
    mesh.setflags(write=False)
    return mesh


def triangle(a, b, c) -> np.ndarray:
    """One flat triangle."""
    p = np.array((a, b, c), float)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n /= np.linalg.norm(n) or 1
    uv = np.array(((0, 1), (1, 1), (0.5, 0)), float)
    return np.concatenate((p, np.tile(n, (3, 1)), uv), axis=1)[None].astype(F32)


def quad(a, b, c, d) -> np.ndarray:
    """A flat four-sided face: top-left, top-right, bottom-right, bottom-left."""
    p = np.array((a, b, c, d), float)
    n = np.cross(p[3] - p[0], p[1] - p[0])
    n /= np.linalg.norm(n) or 1
    uv = np.array(((0, 0), (1, 0), (1, 1), (0, 1)), float)
    v = np.concatenate((p, np.tile(n, (4, 1)), uv), axis=1).astype(F32)
    return np.stack((v[[0, 1, 2]], v[[0, 2, 3]]))


def gable(w: float, h: float, d: float) -> np.ndarray:
    """A pitched roof: the ridge runs along X, the base sits on y = 0."""
    x, z = w / 2, d / 2
    parts = [
        quad((-x, h, 0), (x, h, 0), (x, 0, z), (-x, 0, z)),
        quad((x, h, 0), (-x, h, 0), (-x, 0, -z), (x, 0, -z)),
        triangle((x, 0, z), (x, 0, -z), (x, h, 0)),
        triangle((-x, 0, -z), (-x, 0, z), (-x, h, 0)),
    ]
    return np.concatenate(parts)


# ---------------------------------------------------------------- materials and batches

def rgb(colour) -> tuple[float, float, float]:
    """Accept '#rrggbb', '#rgb' or a triple."""
    if isinstance(colour, str):
        value = colour.lstrip("#")
        if len(value) == 3:
            value = "".join(ch * 2 for ch in value)
        return tuple(float(int(value[i:i + 2], 16)) for i in (0, 2, 4))
    return tuple(float(v) for v in colour[:3])


class Materials:
    """Every distinct surface used in a film, and the textures they point at."""

    def __init__(self) -> None:
        self.rows: list[tuple] = []
        self.index: dict[tuple, int] = {}
        self.textures: list[np.ndarray] = []
        self.texture_index: dict[object, int] = {}

    def add(self, colour, glow: float = 0.0, texture: int = -1, shine: float = 0.05, cast: bool = True) -> int:
        row = (*rgb(colour), float(glow), float(texture), float(shine), float(cast), 0.0)
        if row not in self.index:
            self.index[row] = len(self.rows)
            self.rows.append(row)
        return self.index[row]

    def texture(self, key, make) -> int:
        """Register the picture `make()` draws, once per key."""
        if key not in self.texture_index:
            self.texture_index[key] = len(self.textures)
            self.textures.append(np.ascontiguousarray(np.asarray(make().convert("RGB"), dtype=np.uint8)))
        return self.texture_index[key]

    def picture(self, key, make, glow: float = 0.0, shine: float = 0.03, cast: bool = True) -> int:
        return self.add((255, 255, 255), glow, self.texture(key, make), shine, cast)


class Batch:
    """A bag of positioned meshes that becomes one vertex array."""

    def __init__(self) -> None:
        self.verts: list[np.ndarray] = []
        self.mats: list[np.ndarray] = []

    def add(self, mesh: np.ndarray, material: int, matrix: np.ndarray | None = None) -> None:
        if matrix is not None:
            linear = matrix[:3, :3]
            out = np.empty_like(mesh)
            out[..., :3] = mesh[..., :3] @ linear.T.astype(F32) + matrix[:3, 3].astype(F32)
            try:
                normal = np.linalg.inv(linear)
            except np.linalg.LinAlgError:
                return  # squashed flat: nothing to see
            n = mesh[..., 3:6] @ normal.astype(F32)
            out[..., 3:6] = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
            out[..., 6:] = mesh[..., 6:]
            mesh = out
        self.verts.append(mesh)
        self.mats.append(np.full(len(mesh), material, np.int32))

    def extend(self, other: "Batch", matrix: np.ndarray | None = None) -> None:
        for mesh, mats in zip(other.verts, other.mats):
            if matrix is None:
                self.verts.append(mesh)
                self.mats.append(mats)
            else:
                self.add(mesh, int(mats[0]), matrix)

    def arrays(self) -> tuple[np.ndarray, np.ndarray]:
        if not self.verts:
            return np.zeros((0, 3, 8), F32), np.zeros(0, np.int32)
        return np.concatenate(self.verts).astype(F32), np.concatenate(self.mats).astype(np.int32)


class Camera:
    """A pinhole camera looking from `eye` to `target`, with a vertical field of view in degrees."""

    def __init__(self, eye, target, fov: float = 32.0, roll: float = 0.0) -> None:
        self.eye = np.asarray(eye, float)
        forward = np.asarray(target, float) - self.eye
        forward /= np.linalg.norm(forward) or 1
        right = np.cross(forward, (0.0, 1.0, 0.0))
        right /= np.linalg.norm(right) or 1
        up = np.cross(right, forward)
        if roll:
            right, up = (right * math.cos(roll) + up * math.sin(roll),
                         up * math.cos(roll) - right * math.sin(roll))
        self.right, self.up, self.forward, self.fov = right, up, forward, fov

    def project(self, point, width: int, height: int):
        """Screen position of a world point, or None if it is behind the camera."""
        d = np.asarray(point, float) - self.eye
        z = float(d @ self.forward)
        if z < 0.1:
            return None
        focal = height / 2 / math.tan(math.radians(self.fov) / 2)
        return width / 2 + focal * float(d @ self.right) / z, height / 2 - focal * float(d @ self.up) / z


DEFAULT_LIGHT = {
    "sun": (-0.45, 0.75, 0.6), "sun_col": (0.62, 0.59, 0.54), "sky_col": (0.55, 0.60, 0.70),
    "ground_col": (0.42, 0.40, 0.40), "shadow": 0.75, "ao": 0.85, "ao_radius": 0.55,
    "fog": None, "shadow_center": (0.0, 2.0, 0.0), "shadow_radius": 16.0,
}


def render(batch: Batch, materials: Materials, camera: Camera, background: np.ndarray, light: dict | None = None,
           points=(), sprites=(), supersample: int = 2) -> np.ndarray:
    """Draw one picture the size of `background`."""
    light = {**DEFAULT_LIGHT, **(light or {})}
    height, width = background.shape[:2]
    verts, tri_mat = batch.arrays()
    mats = np.ascontiguousarray(np.array(materials.rows or [(0,) * 8], F32))
    textures = materials.textures
    pointers = (ctypes.c_void_p * max(1, len(textures)))(*[t.ctypes.data for t in textures])
    sizes = np.array([(t.shape[1], t.shape[0]) for t in textures] or [(0, 0)], np.int32)
    lamps = np.ascontiguousarray(np.array(points or [(0,) * 7], F32))
    dots = np.ascontiguousarray(np.array(sprites or [(0,) * 10], F32))
    background = np.ascontiguousarray(background, np.uint8)
    out = np.empty_like(background)

    frame = _Frame()
    frame.ntri, frame.nmat, frame.ntex = len(verts), len(materials.rows), len(textures)
    frame.npoint, frame.nsprite = len(points), len(sprites)
    verts = np.ascontiguousarray(verts)
    tri_mat = np.ascontiguousarray(tri_mat)
    frame.verts, frame.tri_mat, frame.mats = verts.ctypes.data, tri_mat.ctypes.data, mats.ctypes.data
    frame.tex, frame.tex_size = ctypes.cast(pointers, ctypes.c_void_p), sizes.ctypes.data
    frame.points, frame.sprites = lamps.ctypes.data, dots.ctypes.data
    frame.cam[:] = [*camera.right, *camera.up, *camera.forward, *camera.eye]
    frame.focal = height / 2 / math.tan(math.radians(camera.fov) / 2)
    frame.near_z = 0.3
    sun = np.array(light["sun"], float)
    frame.sun[:] = sun / np.linalg.norm(sun)
    frame.sun_col[:] = light["sun_col"]
    frame.sky_col[:] = light["sky_col"]
    frame.ground_col[:] = light["ground_col"]
    frame.shadow_center[:] = light["shadow_center"]
    frame.shadow_radius = light["shadow_radius"]
    frame.shadow_strength = light["shadow"]
    frame.ao_strength, frame.ao_radius = light["ao"], light["ao_radius"]
    if light["fog"]:
        colour, start, end = light["fog"]
        frame.fog_col[:] = rgb(colour)
        frame.fog_start, frame.fog_end = start, end
    else:
        frame.fog_start = frame.fog_end = 0.0
    library().render(ctypes.byref(frame), width, height, supersample,
                     background.ctypes.data, out.ctypes.data)
    return out
