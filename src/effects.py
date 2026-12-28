"""Rendering effects computed on top of a finished picture.

There is no 3D model behind the picture, so surface shape is estimated from its brightness. Water and
light effects use where the picture checker saw open water and the light source.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageChops, ImageFilter

ROUGHNESS = 0.55  # 0 is a mirror, 1 is chalk


def noise(height: int, width: int, cells: int, t: float = 0.0, seed: int = 0, octaves: int = 3) -> np.ndarray:
    """Procedural value noise in 0..1, drifting with time."""
    rng = np.random.default_rng(seed)
    total, weight = np.zeros((height, width), np.float32), 0.0
    for octave in range(octaves):
        n, amplitude = cells * 2 ** octave, 0.5 ** octave
        grid = rng.random((n + 1, n + 1), dtype=np.float32)
        y = (np.linspace(0, n, height, dtype=np.float32) + t * (0.35 + 0.2 * octave)) % n
        x = (np.linspace(0, n, width, dtype=np.float32) + t * (0.8 + 0.3 * octave)) % n
        yi, xi = y.astype(int), x.astype(int)
        fy, fx = y - yi, x - xi
        fy, fx = fy * fy * (3 - 2 * fy), (fx * fx * (3 - 2 * fx))[None, :]
        top = grid[yi][:, xi] * (1 - fx) + grid[yi][:, xi + 1] * fx
        bottom = grid[yi + 1][:, xi] * (1 - fx) + grid[yi + 1][:, xi + 1] * fx
        total += amplitude * (top + (bottom - top) * fy[:, None])
        weight += amplitude
    return total / weight


def _blur(array: np.ndarray, radius: float) -> np.ndarray:
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), np.float32)


class Surface:
    """One shot's picture with its still effects applied once and its moving ones ready."""

    def __init__(self, picture: Image.Image, water_top: float | None = None, light: tuple | None = None):
        rgb = np.asarray(picture, np.float32)
        lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
        # ambient occlusion: creases darker than their surroundings are deepened
        occlusion = np.clip(_blur(lum, 14) - lum, 0, 60) / 60
        rgb = rgb * (1 - 0.14 * occlusion[..., None])
        # subsurface scattering: light bleeds red through warm skin-like areas
        skin = ((rgb[..., 0] > rgb[..., 1] * 1.08) & (rgb[..., 1] > rgb[..., 2]) & (lum > 60)).astype(np.float32)
        bleed = np.clip(_blur(rgb[..., 0], 9) - rgb[..., 0], 0, 80)
        rgb[..., 0] += 0.5 * bleed * skin
        self.picture = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
        self.water_top, self.light = water_top, light
        # normal map estimated from brightness
        height = _blur(np.asarray(Image.fromarray(lum.astype(np.uint8)).resize((270, 480)), np.float32), 2.5)
        dy, dx = np.gradient(height / 255 * 9)
        normal = np.dstack([-dx, -dy, np.ones_like(dx)])
        self.normal = normal / np.linalg.norm(normal, axis=2, keepdims=True)

    def relight(self, t: float, base: Image.Image | None = None) -> Image.Image:
        """A slowly moving lamp: diffuse shading plus a highlight whose tightness follows roughness."""
        direction = np.array([np.cos(t * 0.7) * 0.6, -0.55, 0.65], np.float32)
        direction /= np.linalg.norm(direction)
        half = direction + np.array([0, 0, 1], np.float32)
        half /= np.linalg.norm(half)
        diffuse = np.clip(self.normal @ direction, 0, 1)
        shine = np.clip(self.normal @ half, 0, 1) ** (2 / ROUGHNESS ** 4)
        gain = Image.fromarray((np.clip(0.93 + 0.11 * diffuse, 0, 1) * 255).astype(np.uint8))
        glint = Image.fromarray((shine * 16 * (1 - ROUGHNESS)).astype(np.uint8))
        base = base or self.picture
        size = base.size
        lit = ImageChops.multiply(base, Image.merge("RGB", [gain.resize(size, Image.Resampling.BILINEAR)] * 3))
        return ImageChops.add(lit, Image.merge("RGB", [glint.resize(size, Image.Resampling.BILINEAR)] * 3))

    def water(self, image: Image.Image, t: float) -> Image.Image:
        """Flow-mapped planar reflection, blended by Fresnel, with caustics."""
        if self.water_top is None:
            return image
        width, height = image.size
        horizon = int(height * self.water_top)
        rows = height - horizon
        pixels = np.asarray(image, np.float32).copy()
        below = pixels[horizon:]
        flow_x = noise(rows, width, 6, seed=1) - 0.5
        flow_y = noise(rows, width, 6, seed=2) - 0.5
        y, x = np.mgrid[0:rows, 0:width]
        depth = y / max(1, rows - 1)
        source = pixels[:horizon]

        def mirrored(phase: float) -> np.ndarray:
            sx = np.clip(x + flow_x * phase * 70 + np.sin(y * 0.09 + t * 2.2) * (1 + 5 * depth), 0, width - 1)
            sy = np.clip(horizon - 1 - y + flow_y * phase * 40, 0, horizon - 1)
            return source[sy.astype(int), sx.astype(int)]

        first, second = (t * 0.45) % 1.0, (t * 0.45 + 0.5) % 1.0
        blend = abs(1 - 2 * first)
        reflection = mirrored(first - 0.5) * (1 - blend) + mirrored(second - 0.5) * blend
        cos_view = 0.05 + 0.75 * depth  # grazing at the horizon, steeper toward the viewer
        fresnel = 0.02 + 0.98 * (1 - cos_view) ** 5
        weight = (np.clip(fresnel, 0, 0.6) * np.clip(depth * 14, 0, 1))[..., None]
        below = below * (1 - weight) + reflection * weight
        a = noise(rows // 4 + 1, width // 4, 9, t * 0.9, seed=3, octaves=2)
        b = noise(rows // 4 + 1, width // 4, 9, -t * 0.7, seed=4, octaves=2)
        web = np.clip(1 - np.abs(a - b) * 7, 0, 1) ** 3
        web = np.asarray(Image.fromarray((web * 255).astype(np.uint8)).resize((width, rows), Image.Resampling.BILINEAR),
                         np.float32) / 255
        pixels[horizon:] = below + (web * depth * 34)[..., None] * np.array([0.7, 0.9, 1.0], np.float32)
        return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))

    def air(self, frame: Image.Image, t: float) -> Image.Image:
        """Volumetric light shafts from the light source, and drifting procedural mist."""
        small = frame.resize((135, 240), Image.Resampling.BILINEAR)
        rgb = np.asarray(small, np.float32) / 255
        glow = np.zeros_like(rgb)
        if self.light:
            bright = np.clip((rgb.mean(axis=2) - 0.62) / 0.38, 0, 1)[..., None] * rgb
            seed = Image.fromarray((bright * 255).astype(np.uint8))
            cx, cy = self.light[0] * 135, self.light[1] * 240
            for step in range(1, 13):
                scale = 1 + 0.055 * step
                copy = seed.transform((135, 240), Image.Transform.AFFINE,
                                      (1 / scale, 0, cx - cx / scale, 0, 1 / scale, cy - cy / scale),
                                      Image.Resampling.BILINEAR)
                glow += np.asarray(copy, np.float32) / 255 * (1 - step / 13)
            glow *= 0.085 * (0.55 + 0.9 * noise(240, 135, 5, t * 0.5, seed=5))[..., None]
        mist = noise(240, 135, 4, t * 0.25, seed=6) * np.clip((np.arange(240) - 140) / 100, 0, 1)[:, None]
        glow += (0.13 * mist)[..., None]
        layer = Image.fromarray((np.clip(glow, 0, 1) * 255).astype(np.uint8)).resize(frame.size, Image.Resampling.BILINEAR)
        return ImageChops.screen(frame, layer)
