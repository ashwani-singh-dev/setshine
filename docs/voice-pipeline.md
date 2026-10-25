# Voice pipeline

```
mic (PortAudio, 16 kHz, 512-sample frames)
  → bounded frame queue → VAD (Silero, energy fallback)
      push-to-talk: buffer while held
      hands-free:   Endpointer (start / end / discard) ─┐
      while Setshine talks: BargeInDetector ────────────┤
  → whisper.cpp (speculative start in hands-free) ◄─────┘
  → ConversationEngine (streaming)
  → SpeechSegmenter (speakable chunks, language per chunk)
  → TTS worker (Kokoro / macOS voice)
  → SpeakerOutput (24 kHz, 20 ms blocks, tagged by turn)
```

## Capture

- `providers/audio/sounddevice_io.MicrophoneInput` opens the device by **name**, since indexes change when devices connect. It asks for 16 kHz; if the device refuses, it opens at the native rate and resamples.
- **Push-to-talk** opens the mic on press and closes it on release. **Hands-free** keeps it open, shows the macOS orange indicator, and can be muted at any time; muting closes the stream rather than discarding frames.
- **Permission.** Setshine reads the microphone grant with AVFoundation, asks macOS to show its own prompt only when the grant is undecided and you start talking, and links to System Settings when it's denied. A stream that delivers two seconds of exact zeros raises a warning, because that's what macOS sends when access is blocked.
- **Bluetooth headsets.** Using a headset's mic switches it to a low-quality call profile. Settings › Voice warns about this and suggests the Mac's built-in mic.

## Voice activity detection and endpointing

- **Silero VAD v5** (MIT, 2.3 MB, ONNX) when installed; otherwise an adaptive energy detector with a noise floor that rises slowly and falls fast.
- **Endpointer** (hands-free): speech starts after three speech frames (about 96 ms), keeping 0.32 s of pre-roll so the first syllable isn't lost. The utterance ends after `end_silence_s` of silence (0.75 s by default). Blips shorter than `min_speech_s` are discarded, and utterances are capped at 45 s.
- **Speculative transcription.** Once 0.3 s of silence follows speech, whisper starts on the audio so far. If you keep talking, that run is cancelled; if the endpoint confirms, its result is reused. This hides about 0.45 s of recognition time.
- **Pause and continue.** If you start speaking again while the previous utterance is still being transcribed, the two are merged into one.

## Speech recognition

whisper.cpp (`whisper-cli`, Metal) runs once per utterance. The utterance is written to a private temporary WAV (mode 0600) that's deleted when the run ends, and the result is read as JSON. Decoding is greedy (beam 1): in our measurement this cut decoder time from about 390 ms to 50–150 ms, with near-identical transcripts. Non-speech tokens are suppressed, and common hallucinations on near-silence ("Thank you.", "[Music]") are dropped.

The recognition **language** setting is the main trade-off:

| Setting | Measured (5 s utterance) | Notes |
|---|---|---|
| Auto-detect | ~3.0 s | Detects English or Hindi each time. whisper.cpp runs the encoder twice. |
| English | 1.7–1.9 s | Hindi speech is translated or transliterated |
| Hindi / Hinglish | ~1.7 s | English words may come out in Devanagari |

Auto-detect is the default because you speak all three. The encoder of large-v3-turbo (32 layers over a fixed 30 s window) costs about 1.2 s per pass on the M4 GPU. A reduced audio context made turbo's output unusable, so it isn't used.

## Generation and speech planning

- **Prompting.** Voice turns add a "spoken aloud" style to the system prompt: short sentences, no markdown, and code goes in fenced blocks shown on screen.
- **Segmenting.** `voice/speech_text.SpeechSegmenter` releases a chunk as soon as it's speakable. The **first** chunk may end at a clause or before a conjunction (*and, because, which…*, or *और, क्योंकि, कि…*), and at the latest after about 60 characters, because Kokoro's cost grows with text length (0.39 s for a clause, 1.1 s for a long sentence). Later chunks end at sentence boundaries (`. ! ? ।`) or are split at clauses past 150 characters. "Dr.", "e.g." and "3.5" don't end sentences. Markdown is removed, URLs become "the link on screen", and code blocks become one sentence: "I've put the code on screen."
- **Language per chunk.** A chunk that is at least 20% Devanagari letters is spoken with the Hindi voice (`hf_alpha` by default), otherwise with your main voice (`af_heart`).

## Synthesis and playback

- **Kokoro.** kokoro-onnx 0.6, full-precision weights, on a single CPU worker. CPU measured faster than CoreML for this model. If a chunk fails, Setshine says so and continues with the macOS voice instead of going silent.
- **macOS voice.** `/usr/bin/say` renders to WAV, and reply text goes through a temporary file, never the command line. Setshine's own player plays it, so interruption works the same as with Kokoro.
- **Status copy is honest about interruption.** The status line says "talk any time to interrupt" only in hands-free mode with voice interruption on, the only case where the microphone is listening during a reply. Otherwise it says "press ⌥Space or Esc to interrupt".
- **Playback.** `SpeakerOutput` uses 24 kHz and 20 ms blocks. The output stream closes after 5 s without audio, so it uses no CPU and lets Bluetooth headphones sleep, and it reopens in a few milliseconds. Every segment carries its **turn tag**, and only segments matching the current tag play. On interruption the tag is cleared and the queue is flushed in the same call, so audio synthesised late for an old turn is dropped unheard.

## Turn-taking and interruption

⌥Space works in any app while Setshine runs (a Carbon hot key with press and release; no Accessibility permission). It can be turned off in Settings › Voice, and if another app already owns it, Diagnostics says so and the in-window shortcut still works.

| Trigger | What happens |
|---|---|
| ⌥Space / mic / orb pressed while thinking, speaking or approving (push-to-talk) | Interrupt, then listen at once |
| ⌥Space pressed while Setshine talks (hands-free) | Interrupt. The open mic hears what you say next. This is the only way to interrupt by key when Interruption is "Only with ⌥Space". |
| Esc / Stop | Stop everything and go to idle; the reply is marked *stopped* |
| You talk over Setshine (hands-free, "Interrupt when I speak") | Barge-in: interrupt, then your words become the next utterance |
| New typed message | The previous turn is *superseded* |

Interruption runs in this order:

1. Clear the speaker tag and flush (silence within one 20 ms block; measured < 1 ms of work).
2. Record the text of the chunks actually played.
3. Cancel the generation task, which closes Ollama's HTTP stream, and the TTS worker.
4. Store the reply as `interrupted`, with only the heard text, and mark it for the model as `[interrupted by the user]`.
5. Enter `INTERRUPTED`, then `LISTENING`.

**Barge-in with loudspeakers.** The microphone hears Setshine's own voice, and the VAD calls it speech. `BargeInDetector` models that echo as a learned gain times the recent playback peak, which allows for acoustic and buffer delay. The gain is learned as the 90th percentile of mic-to-playback ratios during the first 0.4 s of each reply (when interruption is disabled), then adapts slowly. A frame counts only if it's speech **and** louder than the echo explains, by a sensitivity-dependent margin; 0.35 s of such frames triggers. Frames from the moment of detection go straight to the endpointer, so the interrupting words aren't lost while the old turn is cancelled.

**Limitations.** On a MacBook the speakers sit next to the microphones, and there's no acoustic echo cancellation yet (planned: macOS voice-processing I/O). With loudspeakers, speak clearly louder than the reply, use headphones, or set Interruption to "Only with ⌥Space".

## Latency budget

Measured on the M4 with real models and speech fed from a recording (see `tests/integration`):

| Stage | Time |
|---|---|
| Endpoint wait (hands-free) | 0.75 s after you stop; speculative STT overlaps the last 0.45 s |
| Speech recognition | 1.6–1.9 s (fixed language) · ~3.0 s (auto) |
| First token | 0.5–0.75 s (conversation prompt with tools) |
| First phrase complete | ~0.4–0.8 s at 22 tokens/s |
| First chunk synthesis | 0.4–0.8 s |
| **End of speech → first audio** | **2.9–3.1 s** (fixed English) |

To go faster: fix the recognition language (saves about 1.2 s), choose "Whisper small" (faster, less accurate in Hindi), or use `qwen3.5:4b`.
