"""Original devotional backing music, synthesised here, so it carries no one else's copyright."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

RATE = 44100
# base note, scale in semitones (a raga's notes), seconds per flute note, drum strength
MOODS = {
    "heroic": (146.83, (0, 2, 4, 7, 9), 0.42, 1.0),       # Bhupali, driving drum
    "devotional": (138.59, (0, 2, 4, 6, 7, 9, 11), 0.7, 0.25),  # Yaman
    "sweet": (164.81, (0, 2, 4, 5, 7, 9, 10), 0.55, 0.35),     # Khamaj
    "solemn": (130.81, (0, 1, 4, 5, 7, 8, 11), 0.85, 0.4),     # Bhairav
}
PHRASE = (0, 1, 2, 4, 3, 2, 1, 0, 2, 3, 4, 6, 5, 4, 2, 1)


def _add(track: np.ndarray, start: float, sound: np.ndarray) -> None:
    first = int(start * RATE)
    if first < len(track):
        sound = sound[: len(track) - first]
        track[first:first + len(sound)] += sound


def _time(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def _tanpura(freq: float) -> np.ndarray:
    t = _time(2.4)
    tone = sum(np.sin(2 * np.pi * freq * k * t + 0.6 * np.sin(2 * np.pi * 0.7 * t)) / k for k in range(1, 9))
    return tone * np.minimum(t / 0.03, 1) * np.exp(-t * 1.3)


def _flute(freq: float, seconds: float, rng) -> np.ndarray:
    t = _time(seconds * 1.15)
    wobble = 0.006 * np.minimum(t / 0.3, 1) * np.sin(2 * np.pi * 5.2 * t)
    phase = 2 * np.pi * freq * np.cumsum(1 + wobble) / RATE
    breath = rng.normal(0, 0.015, len(t))
    envelope = np.minimum(t / 0.09, 1) * np.minimum((t[-1] - t) / 0.2, 1)
    return (np.sin(phase) + 0.25 * np.sin(2 * phase) + 0.08 * np.sin(3 * phase) + breath) * envelope


def _bell(freq: float) -> np.ndarray:
    t = _time(3.0)
    partials = ((1, 1.0, 1.4), (2.76, 0.5, 2.2), (5.4, 0.25, 3.5), (8.9, 0.12, 5))
    return sum(a * np.sin(2 * np.pi * freq * m * t) * np.exp(-t * d) for m, a, d in partials) * np.minimum(t / 0.004, 1)


def _drum(low: bool) -> np.ndarray:
    t = _time(0.35)
    base = 68 if low else 190
    phase = 2 * np.pi * (base * t + (60 if low else 30) * (1 - np.exp(-t * 30)) / 30)
    return np.sin(phase) * np.exp(-t * (11 if low else 22))


def _save(track: np.ndarray, destination: Path) -> None:
    with wave.open(str(destination), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((track * 32767).astype(np.int16).tobytes())


def _horror(seconds: float, accents: list[float]) -> np.ndarray:
    """Low drone, wind and a heartbeat, with a sting on every hook."""
    rng = np.random.default_rng(int(seconds * 1000))
    t = _time(seconds)
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t)
    track = 0.10 * swell * (np.sin(2 * np.pi * 55 * t) + np.sin(2 * np.pi * 58.3 * t) + 0.4 * np.sin(2 * np.pi * 110.7 * t))
    wind = np.convolve(rng.normal(0, 1, len(t)), np.ones(60) / 60, mode="same")
    track += 0.12 * wind * (0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t + 1))
    for beat in np.arange(0.4, seconds, 1.25):
        _add(track, beat, 0.22 * _drum(True))
        _add(track, beat + 0.28, 0.14 * _drum(True))
    for start in accents:
        s = _time(1.6)
        cluster = sum(np.sin(2 * np.pi * f * s * (1 + 0.01 * np.sin(2 * np.pi * 7 * s))) for f in (622, 659, 932))
        _add(track, max(0.0, start - 0.05), 0.09 * cluster * np.exp(-s * 3.2) * np.minimum(s / 0.01, 1))
        _add(track, max(0.0, start - 0.05), 0.5 * _drum(True))
    return track


def music(mood: str, seconds: float, destination: Path, accents: list[float] | None = None) -> None:
    if mood == "silent":
        _save(np.zeros(int(seconds * RATE) + 1), destination)
        return
    if mood == "horror":
        track = _horror(seconds, accents or [])[: int(seconds * RATE) + 1]
        track *= 0.3 / max(1e-6, np.abs(track).max())
        _save(track, destination)
        return
    base, scale, note, drum = MOODS.get(mood, MOODS["devotional"])
    rng = np.random.default_rng(int(seconds * 1000))
    track = np.zeros(int(seconds * RATE) + 1)
    for i, start in enumerate(np.arange(0, seconds, 0.6)):  # drone: Pa, Sa, Sa, low Sa
        _add(track, start, 0.07 * _tanpura(base * (0.75, 1.0, 1.0, 0.5)[i % 4]))
    clock, i = 1.2, 0
    while clock < seconds - 1:
        step = PHRASE[i % len(PHRASE)]
        octave, degree = divmod(step, len(scale))
        length = note * (2 if i % 4 == 3 else 1)
        _add(track, clock, 0.16 * _flute(base * 2 * 2 ** (octave + scale[degree] / 12), length, rng))
        clock, i = clock + length, i + 1
    for start in (0.0, seconds / 2, max(0.0, seconds - 3.2)):
        _add(track, start, 0.14 * _bell(base * 4))
    for beat, start in enumerate(np.arange(1.2, seconds - 0.5, note)):
        _add(track, start, drum * (0.3 if beat % 4 == 0 else 0.12) * _drum(beat % 4 in (0, 3)))
    fade = np.minimum(np.arange(len(track)) / (0.3 * RATE), 1) * np.minimum(np.arange(len(track))[::-1] / RATE, 1)
    track = track * fade
    track *= 0.32 / max(1e-6, np.abs(track).max())
    _save(track, destination)
