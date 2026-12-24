"""Sound of the band: the microphone, the metronome and loops that play on two devices by one clock."""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable

import numpy as np
import sounddevice

from .base import log
from .i18n import Text
from .options import opt
from .sound import find_call_device

RATE = 48_000
BLOCK = 480
KEEP_SECONDS = 75                # how many last seconds of the microphone to keep

# Returns the sound of a time span: (time of the first sample, count, whether it is for the call) -> stereo
Mixer = Callable[[float, int, bool], np.ndarray]


def _wasapi() -> dict | None:
    return next((api for api in sounddevice.query_hostapis() if api["name"] == "Windows WASAPI"), None)


def microphones() -> list[str]:
    """Microphone names, except the output of the cable itself."""
    api = _wasapi()
    names = [sounddevice.query_devices(n)["name"] for n in (api["devices"] if api else [])
             if sounddevice.query_devices(n)["max_input_channels"] > 0]
    return [name for name in names if "cable" not in name.lower()]


def _find_microphone() -> int | None:
    api = _wasapi()
    if api is None:
        return None
    inputs = [n for n in api["devices"] if sounddevice.query_devices(n)["max_input_channels"] > 0]
    wanted = opt["sound.mic"].strip().lower()
    if wanted:
        return next((n for n in inputs if wanted in sounddevice.query_devices(n)["name"].lower()), None)
    default = api["default_input_device"]
    # The cable output used as a microphone would echo forever.
    usable = [n for n in inputs if "cable" not in sounddevice.query_devices(n)["name"].lower()]
    return default if default in usable else (usable[0] if usable else None)


class _Speaker:
    """One playback device. Follows the common clock of the app."""

    def __init__(self, device: int, mixer: Mixer, for_call: bool) -> None:
        self._mixer = mixer
        self._for_call = for_call
        self._next: float | None = None          # the time the next sample is computed for
        info = sounddevice.query_devices(device)
        self._stream = sounddevice.OutputStream(
            samplerate=RATE, blocksize=BLOCK, device=device, channels=min(2, info["max_output_channels"]),
            dtype="float32", latency=0.05, callback=self._play, extra_settings=sounddevice.WasapiSettings(auto_convert=True))
        self._stream.start()
        self.name: str = info["name"]

    def _play(self, out: np.ndarray, frames: int, clock, _status) -> None:
        delay = clock.outputBufferDacTime - clock.currentTime
        heard = time.perf_counter() + (delay if 0.0 < delay < 0.5 else self._stream.latency)
        if self._next is None or abs(self._next - heard) > 0.02:     # drifted away from the clock: catch up
            self._next = heard
        else:
            self._next += (heard - self._next) * 0.01
        try:
            sound = self._mixer(self._next, frames, self._for_call)
            out[:] = sound if out.shape[1] == 2 else sound.mean(axis=1, keepdims=True)
        except Exception:
            out[:] = 0.0
            log.exception("Audio mixing failed")
        self._next += frames / RATE

    def close(self) -> None:
        self._stream.stop()
        self._stream.close()


class AudioHub:
    """Opens the devices only while they are needed."""

    def __init__(self) -> None:
        self.level = 0.0                         # microphone loudness, 0 to 1
        self.mic_name = ""
        self._ring = np.zeros(RATE * KEEP_SECONDS, np.float32)
        self._written = 0
        self._offset: float | None = None        # time of sample number 0
        self._mic: sounddevice.InputStream | None = None
        self._speakers: list[_Speaker] = []
        self._lock = threading.Lock()

    # ── Microphone ──

    @property
    def listening(self) -> bool:
        return self._mic is not None

    def open_mic(self) -> None:
        with self._lock:
            if self._mic is not None:
                return
            device = _find_microphone()
            if device is None:
                raise RuntimeError(Text("error.microphone"))
            info = sounddevice.query_devices(device)
            self._written, self._offset = 0, None
            stream = sounddevice.InputStream(
                samplerate=RATE, blocksize=BLOCK, device=device, channels=min(2, info["max_input_channels"]),
                dtype="float32", latency="low", callback=self._hear,
                extra_settings=sounddevice.WasapiSettings(auto_convert=True))
            stream.start()
            self._mic, self.mic_name = stream, info["name"]
            log.info("Microphone: %s", self.mic_name)

    def close_mic(self) -> None:
        with self._lock:
            stream, self._mic = self._mic, None
        if stream is not None:
            stream.stop()
            stream.close()
        self.level = 0.0

    def _hear(self, data: np.ndarray, frames: int, clock, _status) -> None:
        age = clock.currentTime - clock.inputBufferAdcTime
        stream = self._mic
        latency = stream.latency if stream is not None else 0.02
        first = time.perf_counter() - (age if 0.0 < age < 0.5 else latency + frames / RATE)
        offset = first - self._written / RATE
        if self._offset is None or abs(offset - self._offset) > 0.05:
            self._offset = offset
        else:
            self._offset += (offset - self._offset) * 0.02           # smooths the clock jitter
        mono = data.mean(axis=1)
        start = self._written % len(self._ring)
        tail = min(frames, len(self._ring) - start)
        self._ring[start:start + tail] = mono[:tail]
        self._ring[:frames - tail] = mono[tail:]
        self._written += frames
        loud = float(np.sqrt(np.mean(mono * mono)))
        shown = min(max((20 * math.log10(loud + 1e-6) + 50) / 40, 0.0), 1.0)    # from -50 to -10 dB
        self.level += (shown - self.level) * (0.5 if shown > self.level else 0.12)

    def heard_until(self) -> float:
        """The time up to which the microphone is already recorded."""
        return self._offset + self._written / RATE if self._offset is not None else -math.inf

    def take(self, start: float, count: int) -> np.ndarray:
        """The microphone recording from the time start. What is not there yet, or no longer, stays silent."""
        result = np.zeros(count, np.float32)
        if self._offset is None:
            return result
        first = int(round((start - self._offset) * RATE))
        low = max(first, self._written - len(self._ring), 0)
        high = min(first + count, self._written)
        if high > low:
            index = np.arange(low, high) % len(self._ring)
            result[low - first:high - first] = self._ring[index]
        return result

    # ── Playback ──

    @property
    def playing(self) -> bool:
        return bool(self._speakers)

    def play(self, mixer: Mixer) -> None:
        if self._speakers:
            return
        api = _wasapi()
        own = api["default_output_device"] if api else -1
        call = find_call_device()
        for device, for_call in ((own, False), (call, True)):
            if device is None or device < 0 or (for_call and device == own):
                continue
            try:
                self._speakers.append(_Speaker(device, mixer, for_call))
            except Exception:
                log.exception("Could not open playback (%s)", "call" if for_call else "own")

    def stop(self) -> None:
        speakers, self._speakers = self._speakers, []
        for speaker in speakers:
            try:
                speaker.close()
            except Exception:
                log.exception("Could not close playback")

    def close(self) -> None:
        self.stop()
        self.close_mic()
