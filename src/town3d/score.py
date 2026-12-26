"""Original background music and sound effects, synthesised so nothing is borrowed."""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

RATE = 44100
BEAT = 60 / 108
MUSIC_DIR = Path(__file__).resolve().parents[2] / "assets/music"
rng = np.random.default_rng(12)


def _t(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def _hz(note: int) -> float:
    return 440 * 2 ** ((note - 69) / 12)


def _pluck(note: int, length: float = 0.5) -> np.ndarray:
    """A soft mallet, like a marimba."""
    t, f = _t(length), _hz(note)
    tone = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 22)
    return tone * np.exp(-t * 7.5) * np.minimum(1, t * 400)


def _pad(note: int, length: float) -> np.ndarray:
    t, f = _t(length), _hz(note)
    tone = np.sin(2 * np.pi * f * t) + np.sin(2 * np.pi * f * 1.004 * t) + 0.3 * np.sin(2 * np.pi * f * 2 * t)
    return tone / 2.3 * np.minimum(1, t / 0.5) * np.minimum(1, (length - t) / 0.4)


def _noise(length: float, smooth: int = 1) -> np.ndarray:
    n = rng.uniform(-1, 1, int(length * RATE))
    return np.convolve(n, np.ones(smooth) / smooth, mode="same") if smooth > 1 else n


def _sweep(f0: float, f1: float, length: float) -> np.ndarray:
    f = f0 * (f1 / f0) ** (_t(length) / length)
    return np.sin(2 * np.pi * np.cumsum(f) / RATE)


def _mix(target: np.ndarray, sound: np.ndarray, at: float, gain: float = 1.0) -> None:
    start = int(at * RATE)
    if start >= len(target) or start < 0:
        return
    end = min(len(target), start + len(sound))
    target[start:end] += sound[: end - start] * gain


# mood: chords (midi notes), the pattern of chord tones per half beat, drum level
MOODS = {
    "bright": (((60, 64, 67), (65, 69, 72), (67, 71, 74), (65, 69, 72)), (0, 2, 1, 2, 0, 1, 2, 1), 1.0),
    "wonder": (((60, 64, 71), (57, 60, 67), (65, 69, 76), (67, 71, 74)), (0, 1, 2, 3, 2, 1, 3, 2), 0.5),
    "mystery": (((57, 60, 64), (53, 57, 60), (55, 58, 62), (52, 56, 59)), (0, None, 2, None, 1, None, None, 2), 0.3),
    "tense": (((45, 48, 52), (45, 48, 52), (44, 48, 51), (43, 46, 50)), (0, 0, 2, 0, 0, 1, 0, 0), 0.8),
}


def music(mood: str, length: float, offset: float = 0.0) -> np.ndarray:
    """`length` seconds of a mood, on a beat grid shared with its neighbours."""
    chords, pattern, drums = MOODS.get(mood, MOODS["wonder"])
    out = np.zeros(int((length + 1.0) * RATE))
    step = BEAT / 2
    first = int(np.ceil(offset / step - 1e-6))
    index = first
    while index * step < offset + length:
        at = index * step - offset
        chord = chords[(index // 8) % len(chords)]
        tone = pattern[index % 8]
        if tone is not None:
            note = chord[tone % len(chord)] + (12 if tone >= len(chord) else 0)
            _mix(out, _pluck(note + 12, 0.55), at, 0.5 if mood != "tense" else 0.35)
        if index % 8 == 0 or index == first:
            _mix(out, _pad(chord[0] - 12, step * (8 - index % 8)), at, 0.32)
            _mix(out, _pad(chord[2], step * (8 - index % 8)), at, 0.12)
        if index % 4 == 0:
            _mix(out, _sweep(120, 45, 0.16) * np.exp(-_t(0.16) * 24), at, 0.5 * drums)
        if index % 2 == 1 and mood in ("bright", "wonder"):
            _mix(out, np.diff(_noise(0.05), prepend=0) * np.exp(-_t(0.05) * 90), at, 0.12 * drums)
        if mood == "tense":
            _mix(out, np.sin(2 * np.pi * 2200 * _t(0.025)) * np.exp(-_t(0.025) * 160), at, 0.13)
        index += 1
    return out[: int(length * RATE)]


def effect(name: str) -> np.ndarray:
    if name == "whoosh":
        t = _t(0.42)
        return _noise(0.42, 24) * np.sin(np.pi * t / 0.42) ** 2 * 1.9
    if name == "pop":
        return _sweep(380, 920, 0.11) * np.exp(-_t(0.11) * 30)
    if name in ("ding", "sparkle"):
        out = np.zeros(int(1.0 * RATE))
        for i, note in enumerate((88, 92, 95, 100) if name == "sparkle" else (88, 95)):
            _mix(out, _pluck(note, 0.7), i * 0.07, 0.6)
        return out
    if name == "magic":
        out = np.zeros(int(1.3 * RATE))
        for i, note in enumerate((72, 76, 79, 83, 84, 88, 91, 96)):
            _mix(out, _pluck(note, 0.6), i * 0.065, 0.55)
        return out
    if name == "boom":
        t = _t(1.1)
        return (_sweep(130, 32, 1.1) + _noise(1.1, 60) * np.exp(-t * 6) * 2) * np.exp(-t * 3.2) * 1.2
    if name == "knock":
        out = np.zeros(int(0.8 * RATE))
        for at in (0.0, 0.2, 0.4):
            _mix(out, (_sweep(230, 110, 0.12) + _noise(0.12, 8)) * np.exp(-_t(0.12) * 45), at, 1.2)
        return out
    if name == "roar":
        t = _t(1.2)
        growl = np.sign(np.sin(2 * np.pi * np.cumsum(82 + 26 * np.sin(2 * np.pi * 7 * t)) / RATE))
        smooth = np.convolve(growl + _noise(1.2, 12) * 2.2, np.ones(40) / 40, mode="same")
        return smooth * np.sin(np.pi * t / 1.2) ** 0.7 * 1.1
    if name == "sword":
        t = _t(0.9)
        ring = sum(np.sin(2 * np.pi * f * t) for f in (2093, 3136, 4186)) / 3
        out = ring * np.exp(-t * 6) * 0.6
        _mix(out, effect("whoosh"), 0, 0.5)
        return out
    if name == "riser":
        t = _t(1.3)
        return (_sweep(180, 1400, 1.3) * 0.4 + _noise(1.3, 10)) * (t / 1.3) ** 2
    if name == "crack":
        return _noise(0.25, 3) * np.exp(-_t(0.25) * 22) * 1.3
    if name == "heartbeat":
        out = np.zeros(int(1.0 * RATE))
        for at in (0.0, 0.26):
            _mix(out, _sweep(90, 40, 0.18) * np.exp(-_t(0.18) * 18), at, 1.5)
        return out
    if name == "gasp":
        t = _t(0.35)
        return _noise(0.35, 6) * np.sin(np.pi * t / 0.35) ** 3 * np.linspace(0.3, 1.2, len(t))
    return np.zeros(1)


def _borrowed_track(length: float) -> np.ndarray | None:
    """A music file the account owner added to assets/music (town.mp3, .m4a or .wav) replaces ours."""
    for suffix in ("mp3", "m4a", "wav"):
        path = MUSIC_DIR / f"town.{suffix}"
        if path.exists():
            raw = subprocess.run(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(path), "-t",
                                  f"{length:.2f}", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                                 capture_output=True, check=True).stdout
            return np.frombuffer(raw, np.int16).astype(float) / 32768
    return None


def soundtrack(scenes: list[dict], durations: list[float], destination: Path) -> None:
    """Music that follows each scene's mood, an effect on every cut, and one hush before the twist."""
    total = sum(durations)
    bed = np.zeros(int(total * RATE) + RATE)
    own = _borrowed_track(total)
    if own is not None:
        _mix(bed, own, 0, 0.16)
    at = 0.0
    for i, (scene, duration) in enumerate(zip(scenes, durations)):
        if own is None:
            piece = music(scene.get("music", "wonder"), duration, at)
            fade = min(len(piece) // 4, int(0.04 * RATE))
            if fade:
                piece[:fade] *= np.linspace(0, 1, fade)
                piece[-fade:] *= np.linspace(1, 0, fade)
            _mix(bed, piece, at, 0.11)
        if i:
            _mix(bed, effect("whoosh"), max(0, at - 0.16), 0.07)
        if scene.get("pill"):
            _mix(bed, effect("pop"), at + 0.1, 0.22)
        if scene.get("sfx") not in (None, "none"):
            _mix(bed, effect(scene["sfx"]), at + 0.12, 0.24)
        at += duration
    # one moment of silence, just before the last hook
    hooks = [i for i, s in enumerate(scenes) if s.get("hook") and i > len(scenes) // 2]
    if hooks:
        cut = sum(durations[: hooks[-1]])
        start, end = max(0, int((cut - 0.55) * RATE)), int(cut * RATE)
        bed[start:end] *= 0.04
        _mix(bed, effect("boom"), cut, 0.2)
    bed = np.clip(bed[: int((total + 0.3) * RATE)], -1, 1)
    with wave.open(str(destination), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes((bed * 32767).astype(np.int16).tobytes())
