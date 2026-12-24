"""Effect sounds: synthesised by recipes and played for you and for the people on the call."""

from __future__ import annotations

import math
import threading
import wave
import winsound
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import sounddevice

from .base import SOUNDS_DIR, log
from .common import smoothstep
from .effects import SOUNDS, Effect
from .i18n import Text, why
from .options import opt

SOUND_RATE = 44_100
SOUND_TAIL = 0.7                 # s; how long the sound rings after the animation ends


@dataclass(frozen=True)
class Recipe:
    """What a vanishing sound is made of. Reappearing is the same backwards, with the notes in reverse order."""

    wind: float = 0.75                                   # loudness of the noise
    wind_hz: tuple[float, float] = (260.0, 3150.0)       # where its pitch moves from and to
    wind_width: float = 0.8                              # bandwidth in octaves
    grains: int = 380                                    # number of short crackles
    grain_hz: tuple[float, float] = (2500.0, 8500.0)
    grain_level: float = 0.16
    thump: float = 0.55                                  # a thump at the start
    notes: tuple[float, ...] = (1318.5, 987.8, 880.0, 659.3, 493.9)
    note_level: float = 0.17
    note_decay: float = 5.0
    square: bool = False                                 # a harsh "computer" timbre
    tremolo_hz: float = 0.0
    sweep_hz: tuple[float, float] | None = None          # a long tone that changes its pitch
    sweep_level: float = 0.0


RECIPES: dict[str, Recipe] = {
    "ash": Recipe(),
    "fire": Recipe(wind=1.0, wind_hz=(140.0, 700.0), wind_width=1.2, grains=520, grain_hz=(900.0, 5000.0),
                   grain_level=0.30, thump=0.75, notes=(), tremolo_hz=9.0),
    "beam": Recipe(wind=0.25, wind_hz=(1500.0, 6000.0), wind_width=0.6, grains=160, grain_hz=(4000.0, 10000.0),
                   grain_level=0.10, thump=0.25, notes=(523.3, 659.3, 784.0, 1046.5, 1318.5, 1568.0), note_level=0.15,
                   note_decay=2.6, tremolo_hz=14.0, sweep_hz=(220.0, 880.0), sweep_level=0.16),
    "vortex": Recipe(wind=0.95, wind_hz=(1800.0, 120.0), wind_width=0.55, grains=90, grain_level=0.08, thump=0.35,
                     notes=(440.0, 311.1, 220.0), note_level=0.12, note_decay=2.2, tremolo_hz=6.0,
                     sweep_hz=(420.0, 48.0), sweep_level=0.38),
    "digital": Recipe(wind=0.18, wind_hz=(3000.0, 900.0), wind_width=0.5, grains=240, grain_hz=(1200.0, 6000.0),
                      grain_level=0.22, thump=0.30, notes=(1760.0, 1174.7, 1396.9, 880.0, 1046.5, 587.3, 698.5, 440.0),
                      note_level=0.10, note_decay=16.0, square=True),
    "ice": Recipe(wind=0.35, wind_hz=(5000.0, 1500.0), wind_width=0.7, grains=300, grain_hz=(3500.0, 12000.0),
                  grain_level=0.26, thump=0.20, notes=(2637.0, 2093.0, 1760.0, 1568.0, 1318.5, 1046.5), note_level=0.15,
                  note_decay=3.5),
}


def _wind(rng: np.random.Generator, seconds: float, travel: float, recipe: Recipe) -> np.ndarray:
    """Noise through a band filter whose centre moves in time: this is how a gust of wind sounds."""
    size, hop = 1024, 256
    count = int(seconds * SOUND_RATE / hop) + 1
    window = np.hanning(size + 1)[:size]
    frequency = np.maximum(np.fft.rfftfreq(size, 1 / SOUND_RATE), 20.0)
    low, high = recipe.wind_hz
    center = low * (high / low) ** np.minimum(np.arange(count) * hop / SOUND_RATE / travel, 1.0)
    shape = np.exp(-0.5 * (np.log2(frequency[None, :] / center[:, None]) / recipe.wind_width) ** 2)
    chunks = np.fft.irfft(np.fft.rfft(rng.standard_normal((count, size)) * window) * shape, size) * window
    result = np.zeros(count * hop + size)
    for number, chunk in enumerate(chunks):
        result[number * hop:number * hop + size] += chunk
    return result[:int(seconds * SOUND_RATE)] / np.abs(result).max()


def synthesize_sound(kind: str, vanishing: bool, duration: float) -> np.ndarray:
    """Stereo sound for an animation that lasts duration seconds."""
    recipe = RECIPES[kind]
    rng = np.random.default_rng(7)
    seconds = duration + SOUND_TAIL
    total = int(seconds * SOUND_RATE)
    t = np.arange(total) / SOUND_RATE
    progress = t / duration
    sound = np.zeros((total, 2))

    def add(start: float, mono: np.ndarray, pan: float, level: float) -> None:
        begin = max(0, int(start * SOUND_RATE))
        piece = mono[:max(0, total - begin)] * level
        sound[begin:begin + len(piece), 0] += piece * math.cos(pan * math.pi / 2)
        sound[begin:begin + len(piece), 1] += piece * math.sin(pan * math.pi / 2)

    # The noise grows with the wave and fades with the particles.
    gust = smoothstep(0.0, 0.35, progress) * (1.0 - smoothstep(0.45, 1.05, progress))
    if recipe.tremolo_hz:
        gust = gust * (0.72 + 0.28 * np.sin(2 * math.pi * recipe.tremolo_hz * t))
    for pan in (0.15, 0.85):
        add(0.0, _wind(rng, seconds, duration, recipe) * gust, pan, recipe.wind)
    if recipe.sweep_hz:
        low, high = recipe.sweep_hz
        tone = np.sin(2 * math.pi * np.cumsum(low * (high / low) ** np.minimum(progress, 1.0)) / SOUND_RATE)
        add(0.0, tone * gust, 0.5, recipe.sweep_level)

    # Short crackles, densest in the middle of the wave.
    grain_time = np.arange(int(0.012 * SOUND_RATE)) / SOUND_RATE
    for start in rng.beta(2.0, 2.6, recipe.grains) * 0.85 * duration:
        grain = np.sin(2 * math.pi * rng.uniform(*recipe.grain_hz) * grain_time)
        grain *= np.exp(-grain_time * rng.uniform(350, 900))
        add(start, grain, rng.random(), recipe.grain_level * rng.random() ** 2)

    # A soft thump when the wave leaves the hand.
    thump = np.sin(2 * math.pi * np.cumsum(45 + 90 * np.exp(-t * 9)) / SOUND_RATE)
    add(0.0, thump * np.exp(-t * 5.5) * (1 - np.exp(-t * 90)), 0.5, recipe.thump)

    if not vanishing:
        moving = int(duration * SOUND_RATE)
        sound[:moving] = sound[:moving][::-1].copy()
        sound[moving:] = 0.0

    # The notes are even: in the first half when vanishing, in the second when reappearing.
    if recipe.notes:
        notes = recipe.notes if vanishing else recipe.notes[::-1]
        starts = np.linspace(0.04, 0.54, len(notes)) if vanishing else np.linspace(0.46, 0.97, len(notes))
        for number, (note, start) in enumerate(zip(notes, starts, strict=False)):
            ring = np.sin(2 * math.pi * note * t)
            if recipe.square:
                ring = np.tanh(ring * 4.0)
            else:
                ring = ring + 0.35 * np.sin(2 * math.pi * note * 2.756 * t) * np.exp(-t * 6)
            envelope = np.exp(-t * recipe.note_decay) * (1 - np.exp(-t * 400))
            add(start * duration, ring * envelope, 0.2 + 0.6 * number / max(1, len(notes) - 1), recipe.note_level)

    edge = int(0.008 * SOUND_RATE)               # smooth ends, no clicks
    sound[:edge] *= np.linspace(0, 1, edge)[:, None]
    sound[-edge * 10:] *= np.linspace(1, 0, edge * 10)[:, None]
    sound = np.tanh(sound * 1.1)
    return (sound / np.abs(sound).max() * 0.9).astype(np.float32)


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """Reads a PCM .wav (8, 16, 24 or 32 bits) as float32 from -1 to 1."""
    with wave.open(str(path), "rb") as source:
        channels, width, rate = source.getnchannels(), source.getsampwidth(), source.getframerate()
        raw = np.frombuffer(source.readframes(source.getnframes()), np.uint8).reshape(-1, width)
    if width == 1:
        samples = (raw[:, 0].astype(np.float32) - 128.0) / 128.0
    else:
        padded = np.zeros((len(raw), 4), np.uint8)
        padded[:, 4 - width:] = raw
        samples = padded.view("<i4")[:, 0].astype(np.float32) / 2.0 ** 31
    return samples.reshape(-1, channels)[:, :2], rate


def find_call_device() -> int | None:
    """The number of the virtual cable among the Windows playback devices (WASAPI)."""
    wanted = opt["sound.call_device"].strip().lower()
    if not wanted:
        return None
    apis = sounddevice.query_hostapis()
    for number, device in enumerate(sounddevice.query_devices()):
        if (device["max_output_channels"] > 0 and apis[device["hostapi"]]["name"] == "Windows WASAPI"
                and wanted in device["name"].lower()):
            return number
    return None


@dataclass(frozen=True)
class _Clip:
    file: Path                   # for you, through the default Windows device
    samples: np.ndarray          # for the call, through the cable
    rate: int


class EffectSound:
    """Plays twice: for you through the default Windows device and for the call through the virtual cable.

    Windows itself routes the microphone to the cable, the voice does not pass through the app.
    A sound failure never affects the video.
    """

    def __init__(self) -> None:
        self.enabled = opt["sound.on"]
        self._clips: dict[tuple, _Clip | None] = {}
        self._lock = threading.Lock()
        self._call_device: int | None = None

    @property
    def heard_in_call(self) -> bool:
        return self._call_device is not None

    def connect(self) -> None:
        try:
            self._call_device = find_call_device()
        except Exception:
            log.exception("Audio devices could not be listed")
        log.info("Sound in the call: %s", "yes" if self.heard_in_call else "no virtual cable")

    def prepare(self, effect: Effect) -> str | None:
        """Prepares both sounds of an effect in advance. Returns an explanation if a file cannot be read."""
        problems = []
        for vanishing in (True, False):
            try:
                self._clip(effect, vanishing)
            except Exception as error:
                source = effect.sound_vanish if vanishing else effect.sound_appear
                log.warning("Sound %s: %s", source, error)
                problems.append(Text("notice.sound_unreadable", file=Path(source).name, reason=why(error)))
        return problems[0] if problems else None

    def _clip(self, effect: Effect, vanishing: bool) -> _Clip | None:
        source = effect.sound_vanish if vanishing else effect.sound_appear
        if source == "none" or not source:
            return None
        key = (source, vanishing, effect.seconds, opt["sound.volume"], opt["sound.call_volume"])
        with self._lock:
            if key in self._clips:
                return self._clips[key]
            self._clips[key] = None              # do not try a broken file over and over
            volume = opt["sound.call_volume"]
            if source not in SOUNDS:
                samples, rate = read_wav(Path(source))
                clip = _Clip(Path(source), samples * volume, rate)
            else:
                samples = synthesize_sound(source, vanishing, effect.seconds)
                file = SOUNDS_DIR / f"{source}-{'vanish' if vanishing else 'appear'}-{effect.seconds:.1f}.wav"
                SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
                quiet = samples * opt["sound.volume"]
                with wave.open(str(file), "wb") as out:
                    out.setnchannels(2)
                    out.setsampwidth(2)
                    out.setframerate(SOUND_RATE)
                    out.writeframes((quiet * 32767).astype("<i2").tobytes())
                clip = _Clip(file, samples * volume, SOUND_RATE)
            self._clips[key] = clip
            return clip

    def play(self, vanishing: bool, effect: Effect, in_call: bool = True) -> None:
        if not self.enabled:
            return
        try:
            clip = self._clip(effect, vanishing)
        except Exception:
            log.exception("Sound not prepared")
            return
        if clip is None:
            return
        try:
            if opt["sound.volume"] > 0:
                winsound.PlaySound(str(clip.file),
                                   winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except RuntimeError:
            log.exception("Could not play the sound")
        if in_call and self._call_device is not None:
            try:
                sounddevice.play(clip.samples, clip.rate, device=self._call_device,
                                 extra_settings=sounddevice.WasapiSettings(auto_convert=True))
            except Exception:
                log.exception("Could not send the sound to the call")

    def stop(self) -> None:
        try:
            winsound.PlaySound(None, 0)
            if self._call_device is not None:
                sounddevice.stop()
        except Exception:
            log.exception("Could not stop the sound")
