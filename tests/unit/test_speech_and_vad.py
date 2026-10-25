import numpy as np
import pytest

from setshine.voice.audio_utils import level_from_rms, resample
from setshine.voice.speech_text import SpeechSegmenter, clean_for_speech, detect_language
from setshine.voice.vad import (
    FRAME_SAMPLES,
    BargeInDetector,
    Endpointer,
    EnergyVAD,
    SpeechDiscarded,
    SpeechEnded,
    SpeechStarted,
)
from tests.fakes import silence, speech_like


def segment(text: str, step: int = 4) -> list[str]:
    seg = SpeechSegmenter()
    out = []
    for i in range(0, len(text), step):
        out += seg.feed(text[i : i + step])
    out += seg.flush()
    return [c.text for c in out]


def test_first_chunk_is_short_for_quick_speech() -> None:
    chunks = segment(
        "Sure, I can help with that, and here is a longer explanation of the details. Next."
    )
    assert len(chunks[0]) <= 60
    assert " ".join(chunks).replace("  ", " ").startswith("Sure,")


def test_abbreviations_and_decimals_do_not_split() -> None:
    chunks = segment("Okay then. Dr. Smith measured 3.5 percent, e.g. a small gain. Done here.")
    joined = " | ".join(chunks)
    assert "Dr. Smith" in joined and "3.5 percent" in joined and "e.g. a small" in joined
    assert not any(c.endswith(("Dr.", "3.", "e.g.")) for c in chunks)


def test_code_blocks_are_not_read_aloud() -> None:
    chunks = segment("Here it is.\n```python\nprint('secret code')\n```\nThat prints a line.")
    assert "I've put the code on screen." in chunks
    assert not any("secret code" in c for c in chunks)
    assert chunks[-1] == "That prints a line."


def test_markdown_is_cleaned() -> None:
    assert clean_for_speech("**Bold** and `x` see [docs](https://a.b)") == "Bold and x see docs"
    assert clean_for_speech("# Title") == "Title"
    assert "http" not in clean_for_speech("visit https://example.com/path now")


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("Hello there", "en"),
        ("नमस्ते, आप कैसे हैं?", "hi"),
        ("AI एक ऐसा computer system है", "hi"),
        ("12345", "en"),
    ],
)
def test_language_detection(text: str, lang: str) -> None:
    assert detect_language(text) == lang


def test_hindi_danda_ends_sentences() -> None:
    chunks = segment("यह पहला वाक्य है। यह दूसरा वाक्य है।")
    assert len(chunks) == 2


def test_resample_and_level() -> None:
    x = np.sin(np.linspace(0, 100, 24_000)).astype(np.float32)
    assert len(resample(x, 24_000, 16_000)) == 16_000
    assert level_from_rms(0.0) == 0.0 and 0 < level_from_rms(0.05) < 1


# ───────── VAD and endpointing


def frames(audio: np.ndarray) -> list[np.ndarray]:
    return [
        audio[i : i + FRAME_SAMPLES]
        for i in range(0, len(audio) - FRAME_SAMPLES + 1, FRAME_SAMPLES)
    ]


def test_energy_vad_separates_speech_from_silence() -> None:
    vad = EnergyVAD()
    quiet = [vad.probability(f) for f in frames(silence(1.0))]
    loud = [vad.probability(f) for f in frames(speech_like(1.0))]
    assert max(quiet) < 0.5 < np.mean(loud)


def test_endpointer_emits_start_then_utterance() -> None:
    vad, ep = EnergyVAD(), Endpointer(end_silence_s=0.4)
    events = [
        ep.process(f, vad.probability(f))
        for f in frames(np.concatenate([silence(0.5), speech_like(1.0), silence(0.8)]))
    ]
    kinds = [type(e) for e in events if e is not None]
    assert kinds == [SpeechStarted, SpeechEnded]
    ended = next(e for e in events if isinstance(e, SpeechEnded))
    assert 0.8 < len(ended.audio) / 16_000 < 1.6  # speech plus pre-roll and a short tail


def test_endpointer_discards_blips() -> None:
    vad, ep = EnergyVAD(), Endpointer(end_silence_s=0.3, min_speech_s=0.5)
    audio = np.concatenate([silence(0.5), speech_like(0.15), silence(0.6)])
    events = [ep.process(f, vad.probability(f)) for f in frames(audio)]
    assert any(isinstance(e, SpeechDiscarded) for e in events)


def test_endpointer_caps_utterance_length() -> None:
    vad, ep = EnergyVAD(), Endpointer(max_utterance_s=1.0)
    events = [
        ep.process(f, vad.probability(f))
        for f in frames(np.concatenate([silence(0.3), speech_like(3.0)]))
    ]
    assert any(isinstance(e, SpeechEnded) for e in events)


def test_barge_in_ignores_loudspeaker_echo_but_catches_the_user() -> None:
    det = BargeInDetector(min_speech_s=0.3, sensitivity=0.5)
    echo = speech_like(2.0, amplitude=0.05)
    # The VAD calls the echo speech; the playback level explains it.
    assert not any(det.process(f, 0.95, playback=0.2) for f in frames(echo))
    user = speech_like(1.0, amplitude=0.4)
    assert any(
        det.process(f + e, 0.95, playback=0.2)
        for f, e in zip(frames(user), frames(echo), strict=False)
    )
    assert det.captured  # the interrupting words are kept


def test_barge_in_learns_echo_during_warm_up_without_playback_level() -> None:
    det = BargeInDetector(min_speech_s=0.3, sensitivity=0.5)
    assert not any(det.process(f, 0.95) for f in frames(speech_like(2.0, amplitude=0.05)))


def test_barge_in_with_headphones_triggers_quickly() -> None:
    det = BargeInDetector(min_speech_s=0.3, sensitivity=0.5)
    quiet = [det.process(f, 0.05, playback=0.3) for f in frames(silence(0.5))]
    assert not any(quiet)
    hits = [det.process(f, 0.95, playback=0.3) for f in frames(speech_like(1.0, amplitude=0.3))]
    assert any(hits) and hits.index(True) * 0.032 < 0.5


def test_pauses_in_playback_do_not_look_like_interruptions() -> None:
    det = BargeInDetector(min_speech_s=0.3, sensitivity=0.5)
    for f in frames(speech_like(1.0, amplitude=0.05)):
        det.process(f, 0.95, playback=0.2)
    # Between sentences the speaker goes quiet and so does the echo.
    assert not any(det.process(f, 0.1, playback=0.0) for f in frames(silence(0.6)))
