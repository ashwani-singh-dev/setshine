"""Check the microphone and speaker. Nothing is recorded or saved.

    uv run python scripts/diagnose_audio.py [--seconds 3] [--device NAME] [--play-tone]

Opens the chosen microphone briefly and reports its level (so you can see
whether macOS is delivering real audio or only silence), dropped buffers and
the sample rate in use. ``--play-tone`` plays a short, quiet tone on the
default output so you can confirm the speaker path.
"""

from __future__ import annotations

import argparse
import threading
import time

import numpy as np

from setshine.core.types import AudioClip
from setshine.macos import permissions
from setshine.providers.audio.sounddevice_io import MicrophoneInput, SpeakerOutput, list_devices
from setshine.voice.audio_utils import rms


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument("--device", default=None)
    parser.add_argument("--play-tone", action="store_true")
    args = parser.parse_args()

    devices = list_devices()
    print(
        "Inputs: ",
        ", ".join(d["name"] + (" (default)" if d["default"] else "") for d in devices["inputs"]),
    )
    print(
        "Outputs:",
        ", ".join(d["name"] + (" (default)" if d["default"] else "") for d in devices["outputs"]),
    )
    print("Microphone permission:", permissions.microphone_status())

    levels: list[float] = []
    lock = threading.Lock()
    mic = MicrophoneInput()

    def on_frame(frame: np.ndarray) -> None:
        with lock:
            levels.append(rms(frame))

    print(f"\nListening for {args.seconds:.0f} s — say something…")
    mic.start(on_frame, args.device)
    time.sleep(args.seconds)
    mic.stop()
    with lock:
        data = np.array(levels)
    if len(data) == 0:
        print("No audio frames arrived. The device may be busy or unavailable.")
        return 1
    zeros = float(np.mean(data == 0.0))
    print(f"Device: {mic.device_name} · frames: {len(data)} · overflows: {mic.overflows}")
    print(f"Level RMS: median {np.median(data):.4f}, peak {data.max():.4f}")
    if zeros > 0.95:
        print(
            "Only digital silence arrived: macOS is probably blocking microphone access for this app."
        )
    elif data.max() < 0.01:
        print(
            "Very quiet: check the input level in System Settings › Sound, or choose another microphone."
        )
    else:
        print("The microphone works.")

    if args.play_tone:
        speaker = SpeakerOutput()
        t = np.arange(int(0.6 * 24_000)) / 24_000
        tone = (0.08 * np.sin(2 * np.pi * 440 * t) * np.minimum(1, (0.6 - t) * 20)).astype(
            np.float32
        )
        speaker.set_tag("diagnose")
        speaker.play(AudioClip(tone, 24_000), tag="diagnose")
        time.sleep(0.9)
        speaker.close()
        print("Played a short tone on the default speaker.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
