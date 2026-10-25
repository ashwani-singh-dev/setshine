"""The assistant: turn-taking across voice and text.

Owns the state machine and makes sure there is exactly one turn at a time.
Everything here runs on the core event loop; audio callbacks only hand frames
and playback events over with ``call_soon_threadsafe``.

Voice path::

    mic frames → VAD → (push-to-talk buffer | endpointer) → STT → engine
    engine text → SpeechSegmenter → TTS worker → speaker (tagged by turn)

Interruption flushes the speaker first (silence within one 20 ms block), then
cancels generation and synthesis. Audio is tagged with its turn id, so chunks
from a cancelled turn are dropped even if they arrive late.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable
from typing import Any, Literal

import numpy as np

from setshine.config.settings import Settings
from setshine.conversation.engine import (
    AssistantDelta,
    ConversationEngine,
    EngineEvent,
    MemoriesUsed,
    Notice,
    StepFinished,
    ToneDetected,
    Turn,
    TurnCompleted,
    TurnFailed,
    UserMessageAdded,
)
from setshine.conversation.session import Session, SessionStore, display_turns
from setshine.conversation.state_machine import State, StateMachine
from setshine.conversation.tone import PACE
from setshine.core.errors import (
    MicrophonePermissionDenied,
    SetshineError,
    SpeechRecognitionError,
    SpeechSynthesisError,
)
from setshine.core.events import EventBus
from setshine.core.types import AudioClip
from setshine.macos import permissions
from setshine.observability.metrics import Metrics
from setshine.persistence.repositories import new_id
from setshine.tools.base import ConfirmationDecision, ConfirmationRequest
from setshine.voice.audio_utils import level_from_rms, rms
from setshine.voice.services import SpeechServices
from setshine.voice.speech_text import SpeechChunk, SpeechSegmenter
from setshine.voice.vad import (
    FRAME_S,
    VAD,
    BargeInDetector,
    Endpointer,
    SpeechDiscarded,
    SpeechEnded,
    SpeechStarted,
)

log = logging.getLogger(__name__)

MAX_TEXT_CHARS = 20_000
FRAME_QUEUE = 256  # ~8 s of audio; older frames are dropped if the loop falls behind
LEVEL_INTERVAL_S = 0.05
# Close the speaker stream after this much silence so it uses no CPU and lets
# Bluetooth headphones sleep; reopening costs a few milliseconds.
SPEAKER_IDLE_CLOSE_S = 5.0
# Hands-free: begin transcribing once this much silence follows speech, before
# the endpoint is certain. Cancelled if the user keeps talking.
SPECULATIVE_SILENCE_S = 0.3
CancelReason = Literal["interrupted", "stopped", "superseded"]


class Assistant:
    def __init__(
        self,
        *,
        settings: Callable[[], Settings],
        engine: ConversationEngine,
        sessions: SessionStore,
        speech: SpeechServices,
        mic: Any,
        speaker: Any,
        vad_factory: Callable[[], VAD],
        bus: EventBus,
        metrics: Metrics,
    ) -> None:
        self._settings = settings
        self._engine = engine
        self._sessions = sessions
        self._speech = speech
        self._mic = mic
        self._speaker = speaker
        self._vad_factory = vad_factory
        self._bus = bus
        self._metrics = metrics
        self.sm = StateMachine()
        self.sm.on_change(self._publish_state)
        self.session: Session = sessions.new(settings().conversation.mode)

        self._loop: asyncio.AbstractEventLoop | None = None
        self._frames: asyncio.Queue[np.ndarray] = asyncio.Queue(FRAME_QUEUE)
        self._tasks: set[asyncio.Task[Any]] = set()
        self._frame_task: asyncio.Task[None] | None = None
        self._level_task: asyncio.Task[None] | None = None
        self._turn: Turn | None = None
        self._turn_task: asyncio.Task[None] | None = None
        self._stt_task: asyncio.Task[None] | None = None
        self._partial_task: asyncio.Task[None] | None = None
        self._speculative: asyncio.Task[Any] | None = None
        # Set from the frame that detects a barge-in until the old turn is cancelled;
        # frames go straight to the endpointer so no words are lost meanwhile.
        self._barging = False
        self._held_utterance: np.ndarray | None = None
        self._summary_task: asyncio.Task[None] | None = None
        self._pending: dict[str, asyncio.Future[ConfirmationDecision]] = {}

        self._vad: VAD | None = None
        self._endpointer = Endpointer()
        self._barge = BargeInDetector()
        self._ptt_held = False
        self._capture: list[np.ndarray] = []
        self._merge_prefix: np.ndarray | None = None
        self._last_utterance: np.ndarray | None = None
        self._utterance_end_at: float | None = None
        self._mic_level = 0.0
        self._muted = False
        self._mic_test = False
        self._zero_frames = 0
        self._silence_warned = False
        self._last_stt_latency = 0.0

        # Spoken-output bookkeeping for the current turn.
        self._chunks: list[str] = []
        self._step_start = 0
        self._played = -1
        self._finished = -1
        self._enqueued = -1
        self._drained = asyncio.Event()
        self._first_audio_logged = False

    # ============================================================ lifecycle

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._speaker.on_event = self._playback_event_threadsafe
        self._apply_vad_settings(self._settings())
        self._frame_task = asyncio.create_task(self._frame_loop(), name="frames")
        self._level_task = asyncio.create_task(self._level_loop(), name="levels")
        if self._settings().voice.talk_mode == "hands_free":
            await self._open_mic_safely()

    async def shutdown(self) -> None:
        await self._cancel_turn("stopped")
        for task in (
            self._stt_task,
            self._partial_task,
            self._summary_task,
            self._frame_task,
            self._level_task,
            *self._tasks,
        ):
            if task and not task.done():
                task.cancel()
        self._mic.stop()
        self._speaker.flush()
        self._speaker.close()

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def mic_active(self) -> bool:
        return bool(self._mic.active)

    def snapshot(self) -> dict[str, Any]:
        s = self._settings()
        return {
            "state": self.sm.state.value,
            "conversationId": self.session.id,
            "conversationTitle": self.session.title,
            "turns": display_turns(self.session),
            "talkMode": s.voice.talk_mode,
            "muted": self._muted,
            "micActive": self.mic_active,
            "turnActive": self._turn_task is not None and not self._turn_task.done(),
        }

    # ============================================================ settings

    async def apply_settings(self, old: Settings, new: Settings) -> None:
        if (old.voice.vad, old.voice.interruption) != (new.voice.vad, new.voice.interruption):
            self._apply_vad_settings(new)
        if old.voice.output_device != new.voice.output_device:
            self._speaker.flush()
            self._speaker.close()
            self._speaker.device = new.voice.output_device
        mic_changed = old.voice.input_device != new.voice.input_device
        mode_changed = old.voice.talk_mode != new.voice.talk_mode
        if mic_changed and self._mic.active:
            self._mic.stop()
        if (
            new.voice.talk_mode == "hands_free"
            and (mode_changed or mic_changed)
            and not self._muted
        ):
            await self._open_mic_safely()
        elif mode_changed and new.voice.talk_mode == "push_to_talk" and not self._ptt_held:
            self._mic.stop()
            self._endpointer.reset()
            if self.sm.state == State.LISTENING:
                self.sm.to(State.IDLE)
        self._bus.publish("mic", active=self.mic_active, muted=self._muted)

    def _apply_vad_settings(self, s: Settings) -> None:
        vad = s.voice.vad
        self._endpointer = Endpointer(
            min_speech_s=vad.min_speech_s,
            end_silence_s=vad.end_silence_s,
            max_utterance_s=vad.max_utterance_s,
        )
        self._barge = BargeInDetector(min_speech_s=vad.barge_in_s, sensitivity=vad.sensitivity)
        self._speaker.device = s.voice.output_device

    # ============================================================ public API

    async def submit_text(self, text: str) -> str | None:
        text = text.strip()
        if not text:
            return None
        if len(text) > MAX_TEXT_CHARS:
            raise SetshineError(
                "That message is too long.",
                reason=f"Messages are limited to {MAX_TEXT_CHARS:,} characters.",
                code="message_too_long",
            )
        if self._ptt_held:
            self._ptt_held = False
            self._capture = []
        await self._cancel_stt()
        return await self._start_turn(text, "text")

    async def retry(self) -> str | None:
        """Regenerate the reply to the last user message without duplicating it."""
        await self._cancel_turn("superseded")
        last_user = self.session.last_user()
        if last_user is None:
            return None
        index = self.session.messages.index(last_user)
        for msg in list(self.session.messages[index + 1 :]):
            self._sessions.remove(self.session, msg.id)
        return await self._start_turn(None, last_user.origin)

    async def ptt_press(self) -> None:
        """⌥Space or the mic button pressed.

        Push-to-talk: interrupt anything in progress and start listening.
        Hands-free (always listening): interrupt, so the next words are heard.
        """
        if self._settings().voice.talk_mode == "hands_free":
            if self.sm.state in (State.THINKING, State.SPEAKING, State.AWAITING_APPROVAL):
                await self._interrupt("interrupted")
            return
        if self._ptt_held:
            return
        if self._muted:
            self._publish_error(
                SetshineError(
                    "The microphone is muted.",
                    action="Unmute to talk.",
                    code="muted",
                )
            )
            return
        state = self.sm.state
        if state in (State.THINKING, State.SPEAKING, State.AWAITING_APPROVAL):
            await self._interrupt("interrupted")
        await self._cancel_stt()
        self._merge_prefix = None
        if not await self._open_mic_safely():
            return
        self._ptt_held = True
        self._capture = []
        self._endpointer.reset()
        self._enter(State.LISTENING, "Listening… release to send")
        self._bus.publish("transcript", text="", final=False)
        self._start_partials()

    async def ptt_release(self) -> None:
        if not self._ptt_held:
            return
        self._ptt_held = False
        audio = np.concatenate(self._capture) if self._capture else np.zeros(0, np.float32)
        self._capture = []
        if self._settings().voice.talk_mode != "hands_free":
            self._mic.stop()
            self._bus.publish("mic", active=False, muted=self._muted)
        await self._cancel_partials()
        self._handle_utterance(audio)

    async def stop(self) -> None:
        """Esc / Stop: end whatever is happening without starting anything new."""
        if self._ptt_held:
            self._ptt_held = False
            self._capture = []
            if self._settings().voice.talk_mode != "hands_free":
                self._mic.stop()
        await self._cancel_partials()
        await self._cancel_stt()
        if self._turn_task and not self._turn_task.done():
            await self._interrupt("stopped")
        self._endpointer.reset()
        if self.sm.state != State.IDLE:
            self.sm.force_idle()

    async def set_muted(self, muted: bool) -> None:
        self._muted = muted
        if muted:
            if self._ptt_held:
                self._ptt_held = False
                self._capture = []
            self._mic.stop()
            self._endpointer.reset()
            if self.sm.state == State.LISTENING:
                self.sm.to(State.IDLE, "Microphone muted")
        elif self._settings().voice.talk_mode == "hands_free":
            await self._open_mic_safely()
        self._bus.publish("mic", active=self.mic_active, muted=self._muted)

    async def new_conversation(self) -> None:
        await self.stop()
        self.session = self._sessions.new(self._settings().conversation.mode)
        self._bus.publish("conversation", **self.snapshot())

    async def open_conversation(self, conversation_id: str) -> None:
        await self.stop()
        self.session = self._sessions.load(conversation_id)
        self._bus.publish("conversation", **self.snapshot())

    async def play_preview(self, clip: AudioClip) -> None:
        """Play a voice sample from Settings. Never talks over a reply."""
        if self._turn_task and not self._turn_task.done():
            raise SetshineError(
                "Setshine is answering right now.",
                action="Try the preview again in a moment.",
                code="busy",
            )
        self._speaker.set_tag("preview")
        self._speaker.play(clip, tag="preview")

    async def start_mic_test(self) -> bool:
        """Open the microphone for a level meter only; frames are not kept."""
        self._mic_test = True
        if not await self._open_mic_safely():
            self._mic_test = False
            return False
        return True

    async def stop_mic_test(self) -> None:
        if not self._mic_test:
            return
        self._mic_test = False
        if self._settings().voice.talk_mode != "hands_free" and not self._ptt_held:
            self._mic.stop()
            self._bus.publish("mic", active=False, muted=self._muted)

    def respond_confirmation(self, request_id: str, approved: bool, remember: bool) -> bool:
        fut = self._pending.get(request_id)
        if fut is None or fut.done():
            return False
        fut.set_result(ConfirmationDecision(approved, remember))
        return True

    # ============================================================ microphone

    async def _open_mic_safely(self) -> bool:
        if self._mic.active:
            return True
        grant = permissions.microphone_status()
        if grant == "not-determined":
            grant = await permissions.request_microphone()
        if grant == "denied":
            self._publish_error(
                MicrophonePermissionDenied(
                    "Setshine can't hear you.",
                    reason="Microphone access is off for this app.",
                    action="Open Privacy settings",
                    action_id="open_mic_settings",
                )
            )
            return False
        try:
            self._mic.start(self._frame_threadsafe, self._settings().voice.input_device)
        except SetshineError as exc:
            self._publish_error(exc)
            return False
        self._vad = self._vad_factory()
        self._zero_frames = 0
        self._silence_warned = False
        self._bus.publish("mic", active=True, muted=self._muted)
        return True

    def _frame_threadsafe(self, frame: np.ndarray) -> None:
        loop = self._loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._enqueue_frame, frame)

    def _enqueue_frame(self, frame: np.ndarray) -> None:
        if self._frames.full():
            with contextlib.suppress(asyncio.QueueEmpty):
                self._frames.get_nowait()
            self._metrics.increment("audio_frames_dropped")
        self._frames.put_nowait(frame)

    async def _frame_loop(self) -> None:
        while True:
            frame = await self._frames.get()
            try:
                self._on_frame(frame)
            except Exception:
                log.exception("frame handling failed")

    def _on_frame(self, frame: np.ndarray) -> None:
        level = rms(frame)
        self._mic_level = level_from_rms(level)
        self._check_silent_mic(level)
        if self._ptt_held:
            self._capture.append(frame)
            max_frames = int(self._settings().voice.vad.max_utterance_s / FRAME_S)
            if len(self._capture) > max_frames:
                self._capture.pop(0)
            return
        s = self._settings()
        if s.voice.talk_mode != "hands_free" or self._muted or self._vad is None:
            return
        prob = self._vad.probability(frame)
        state = self.sm.state
        listening_states = (
            State.IDLE,
            State.INTERRUPTED,
            State.ERROR,
            State.LISTENING,
            State.TRANSCRIBING,
        )
        if self._barging or state in listening_states:
            event = self._endpointer.process(frame, prob)
            if self._barging:
                if isinstance(event, SpeechEnded):
                    self._held_utterance = event.audio  # handled once the interruption completes
                return
            if isinstance(event, SpeechStarted):
                if state == State.TRANSCRIBING and self._last_utterance is not None:
                    # The user paused and carried on: treat it as one utterance.
                    self._merge_prefix = self._last_utterance
                    self._spawn(self._cancel_stt())
                self._enter(State.LISTENING, "Listening…")
                self._bus.publish("transcript", text="", final=False)
                self._start_partials()
            elif isinstance(event, SpeechEnded):
                self._spawn(self._cancel_partials())
                speculative, self._speculative = self._speculative, None
                self._handle_utterance(event.audio, speculative=speculative)
            elif isinstance(event, SpeechDiscarded) and state == State.LISTENING:
                self._spawn(self._cancel_partials())
                self._drop_speculative()
                self.sm.to(State.IDLE)
            elif self._endpointer.in_speech:
                self._update_speculative()
        elif state in (State.THINKING, State.SPEAKING) and s.voice.interruption == "speech":
            playback = self._speaker.level if self._speaker.busy else 0.0
            if self._barge.process(frame, prob, playback=playback):
                self._barging = True
                self._held_utterance = None
                self._endpointer.begin_with(self._barge.captured[-round(0.6 / FRAME_S) :])
                self._spawn(self._barge_in())

    def _update_speculative(self) -> None:
        silence_s = self._endpointer.trailing_silence_s
        if silence_s == 0.0:
            self._drop_speculative()  # still talking
        elif (
            silence_s >= SPECULATIVE_SILENCE_S
            and self._speculative is None
            and self._merge_prefix is None
        ):
            frames = self._endpointer.frames
            if len(frames) * FRAME_S < self._settings().voice.vad.min_speech_s:
                return
            clip = AudioClip(np.concatenate(frames).astype(np.float32), 16_000)
            language = (
                None
                if self._settings().voice.language == "auto"
                else self._settings().voice.language
            )
            self._speculative = asyncio.create_task(
                self._speech.stt().transcribe(clip, language=language), name="stt-speculative"
            )

    def _drop_speculative(self) -> None:
        task, self._speculative = self._speculative, None
        if task is not None and not task.done():
            task.cancel()

    def _check_silent_mic(self, level: float) -> None:
        if self._silence_warned:
            return
        if level == 0.0:
            self._zero_frames += 1
            if self._zero_frames * FRAME_S >= 2.0:
                self._silence_warned = True
                self._bus.publish(
                    "notice",
                    tone="warning",
                    text="The microphone is sending only silence. macOS may be blocking it for this "
                    "app, or another app is using it.",
                    actionId="open_mic_settings",
                )
        else:
            self._zero_frames = 0
            self._silence_warned = True  # real audio arrived; stop checking

    async def _barge_in(self) -> None:
        try:
            if self.sm.state in (State.THINKING, State.SPEAKING):
                await self._interrupt("interrupted")
        finally:
            self._barging = False
        self._enter(State.LISTENING, "Listening…")
        self._bus.publish("transcript", text="", final=False)
        held, self._held_utterance = self._held_utterance, None
        if held is not None:
            self._handle_utterance(held)
        else:
            self._start_partials()

    # ============================================================ transcription

    def _handle_utterance(
        self, audio: np.ndarray, *, speculative: asyncio.Task[Any] | None = None
    ) -> None:
        s = self._settings()
        if self._merge_prefix is not None:
            gap = np.zeros(int(0.15 * 16_000), np.float32)
            audio = np.concatenate([self._merge_prefix, gap, audio])
            self._merge_prefix = None
            if speculative is not None:
                speculative.cancel()  # it saw only the second half
                speculative = None
        clip = AudioClip(audio.astype(np.float32), 16_000)
        if clip.duration_s < s.voice.vad.min_speech_s or clip.rms() < 0.002:
            if speculative is not None:
                speculative.cancel()
            self._enter(State.IDLE, "I didn't catch that.")
            self._bus.publish("transcript", text="", final=True)
            return
        self._utterance_end_at = time.monotonic()
        self._last_utterance = audio
        self._enter(State.TRANSCRIBING, "Transcribing…")
        self._stt_task = asyncio.create_task(
            self._transcribe_and_reply(clip, speculative), name="stt"
        )

    async def _transcribe_and_reply(
        self, clip: AudioClip, speculative: asyncio.Task[Any] | None = None
    ) -> None:
        s = self._settings()
        language = None if s.voice.language == "auto" else s.voice.language
        try:
            if speculative is not None:
                # Started during the trailing silence; the speech it saw is identical.
                transcript = await speculative
                self._metrics.increment("stt_speculative_hits")
            else:
                transcript = await self._speech.stt().transcribe(clip, language=language)
        except asyncio.CancelledError:
            if speculative is not None and not speculative.done():
                speculative.cancel()
            raise
        except SpeechRecognitionError as exc:
            self._publish_error(exc)
            return
        self._last_stt_latency = transcript.latency_s
        self._metrics.record("stt_latency", transcript.latency_s * 1000)
        text = transcript.text.strip()
        self._bus.publish("transcript", text=text, final=True, language=transcript.language)
        if not text:
            self._enter(State.IDLE, "I didn't catch that.")
            return
        self._last_utterance = None
        await self._start_turn(text, "voice")

    def _start_partials(self) -> None:
        s = self._settings()
        # Partials compete with the final pass for the GPU; skip them when the
        # engine is too slow for them to keep up.
        if not s.voice.partial_transcripts or self._last_stt_latency > 0.9:
            return
        if self._partial_task is None or self._partial_task.done():
            self._partial_task = asyncio.create_task(self._partial_loop(), name="partials")

    async def _partial_loop(self) -> None:
        language = (
            None if self._settings().voice.language == "auto" else self._settings().voice.language
        )
        while self.sm.state == State.LISTENING:
            await asyncio.sleep(1.0)
            frames = self._capture if self._ptt_held else self._endpointer.frames
            if len(frames) * FRAME_S < 1.0:
                continue
            clip = AudioClip(np.concatenate(frames).astype(np.float32), 16_000)
            try:
                transcript = await self._speech.stt().transcribe(clip, language=language)
            except SpeechRecognitionError:
                return
            self._last_stt_latency = transcript.latency_s
            if self.sm.state == State.LISTENING and transcript.text:
                self._bus.publish("transcript", text=transcript.text, final=False)
            if transcript.latency_s > 0.9:
                return

    async def _cancel_partials(self) -> None:
        task, self._partial_task = self._partial_task, None
        if task and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    async def _cancel_stt(self) -> None:
        task, self._stt_task = self._stt_task, None
        if task and not task.done() and task is not asyncio.current_task():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    # ============================================================ turns

    async def _start_turn(self, text: str | None, origin: Literal["voice", "text"]) -> str:
        await self._cancel_turn("superseded")
        if self._summary_task and not self._summary_task.done():
            self._summary_task.cancel()
        s = self._settings()
        speak = origin == "voice" and s.voice.spoken_replies
        turn = Turn(id=new_id("turn"), origin=origin, speak=speak)
        self._turn = turn
        self._reset_speech_tracking()
        self._speaker.set_tag(turn.id)
        self._barge.reset()
        self._endpointer.reset()
        self._enter(State.THINKING, "Thinking…")
        self._bus.publish("turn_started", turnId=turn.id, origin=origin, speak=speak)
        self._turn_task = asyncio.create_task(self._run_turn(turn, text), name=f"turn-{turn.id}")
        return turn.id

    def _reset_speech_tracking(self) -> None:
        self._chunks = []
        self._step_start = 0
        self._played = -1
        self._finished = -1
        self._enqueued = -1
        self._drained = asyncio.Event()
        self._drained.set()
        self._first_audio_logged = False

    async def _run_turn(self, turn: Turn, text: str | None) -> None:
        segmenter = SpeechSegmenter() if turn.speak else None
        tts_queue: asyncio.Queue[SpeechChunk | None] | None = (
            asyncio.Queue(64) if turn.speak else None
        )
        tts_task = (
            asyncio.create_task(self._tts_worker(turn, tts_queue), name="tts")
            if tts_queue is not None
            else None
        )
        failed: SetshineError | None = None

        async def enqueue(chunks: list[SpeechChunk]) -> None:
            if tts_queue is None:
                return
            for chunk in chunks:
                await tts_queue.put(chunk)

        async def emit(event: EngineEvent) -> None:
            nonlocal failed
            if isinstance(event, UserMessageAdded):
                m = event.message
                self._bus.publish(
                    "user_message",
                    id=m.id,
                    turnId=m.turn_id,
                    text=m.content,
                    origin=m.origin,
                    createdAt=m.created_at,
                )
            elif isinstance(event, AssistantDelta):
                self._bus.publish("assistant_delta", turnId=event.turn_id, text=event.text)
                if segmenter is not None:
                    await enqueue(segmenter.feed(event.text))
            elif isinstance(event, StepFinished):
                if segmenter is not None:
                    await enqueue(segmenter.flush())
                self._step_start = len(self._chunks)
                if self.sm.state == State.AWAITING_APPROVAL:
                    self.sm.to(State.THINKING, "Thinking…")
            elif isinstance(event, Notice):
                self._bus.publish("notice", tone="info", text=event.text)
            elif isinstance(event, ToneDetected):
                self._bus.publish("tone", turnId=event.turn_id, tone=event.tone)
            elif isinstance(event, MemoriesUsed):
                self._bus.publish(
                    "memories_used", memories=[{"id": i, "text": t} for i, t in event.memories]
                )
            elif isinstance(event, TurnFailed):
                failed = event.error
            elif isinstance(event, TurnCompleted):
                pass

        try:
            await self._engine.run_turn(self.session, turn, text, confirm=self._confirm, emit=emit)
            if segmenter is not None:
                await enqueue(segmenter.flush())
            if tts_queue is not None and tts_task is not None:
                await tts_queue.put(None)
                await tts_task
                await self._wait_for_playback()
        except asyncio.CancelledError:
            if tts_task and not tts_task.done():
                tts_task.cancel()
            prefix = turn.text[: len(turn.text) - len(turn.step_text)]
            shown = turn.spoken_text if turn.spoken_text is not None else turn.step_text
            self._bus.publish(
                "turn_done",
                turnId=turn.id,
                status=turn.cancel_reason or "stopped",
                text=(prefix + shown).strip(),
            )
            raise
        if failed is not None:
            if tts_task and not tts_task.done():
                tts_task.cancel()
            self._speaker.flush()
            self._bus.publish("turn_done", turnId=turn.id, status="failed", text=turn.text)
            self._publish_error(failed, turn_id=turn.id)
            return
        self._bus.publish(
            "turn_done",
            turnId=turn.id,
            status=turn.status,
            text=turn.text,
            model=turn.model,
            provider=turn.provider_id,
            tone=turn.tone,
        )
        if self._turn is turn:
            self._turn = None
            self._enter(State.IDLE)
        if turn.dropped_messages:
            self._summary_task = asyncio.create_task(self._summarize_later(turn.dropped_messages))

    async def _tts_worker(self, turn: Turn, queue: asyncio.Queue[SpeechChunk | None]) -> None:
        provider = self._speech.tts()
        first = True
        while True:
            chunk = await queue.get()
            if chunk is None:
                return
            index = len(self._chunks)
            self._chunks.append(chunk.text)
            started = time.monotonic()
            voice = self._speech.voice_for(provider, chunk.language)
            # The reply's tone nudges the pace; cloud voices also get the tone itself.
            rate = self._settings().voice.speech_rate * PACE.get(turn.tone or "", 1.0)
            try:
                clip = await provider.synthesize(
                    chunk.text, voice=voice, speed=rate, tone=turn.tone
                )
            except SpeechSynthesisError as exc:
                if provider.id != "system":
                    # Keep talking with the built-in voice rather than going silent.
                    self._bus.publish(
                        "notice", tone="warning", text=f"{exc.title} Using the macOS voice for now."
                    )
                    provider = self._speech.system
                    try:
                        clip = await provider.synthesize(
                            chunk.text,
                            voice=self._speech.voice_for(provider, chunk.language),
                            speed=rate,
                            tone=turn.tone,
                        )
                    except SpeechSynthesisError as exc2:
                        self._publish_error(exc2)
                        return
                else:
                    self._publish_error(exc)
                    return
            if first:
                self._metrics.record("tts_latency", (time.monotonic() - started) * 1000)
                first = False
            if self._turn is not turn:
                return
            self._enqueued = index
            self._drained.clear()
            try:
                self._speaker.play(clip, tag=turn.id, index=index)
            except SetshineError as exc:
                self._publish_error(exc)
                return

    async def _wait_for_playback(self) -> None:
        if self._enqueued < 0:
            return
        remaining = sum(len(c) for c in self._chunks) / 8 + 10  # generous upper bound in seconds
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self._drained.wait(), remaining)

    def _playback_event_threadsafe(self, event: tuple[str, str, int]) -> None:
        loop = self._loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._on_playback_event, event)

    def _on_playback_event(self, event: tuple[str, str, int]) -> None:
        kind, tag, index = event
        turn = self._turn
        if turn is None or tag != turn.id:
            return
        if kind == "started":
            self._played = max(self._played, index)
            if not self._first_audio_logged:
                self._first_audio_logged = True
                if self._utterance_end_at is not None and turn.origin == "voice":
                    self._metrics.record(
                        "first_audio", (time.monotonic() - self._utterance_end_at) * 1000
                    )
            if self.sm.state == State.THINKING:
                self.sm.to(State.SPEAKING, self._speaking_detail())
        elif kind == "finished":
            self._finished = max(self._finished, index)
            if self._finished >= self._enqueued:
                self._drained.set()
                if self.sm.state == State.SPEAKING and not self._turn_done(turn):
                    self.sm.to(State.THINKING, "Thinking…")

    def _speaking_detail(self) -> str:
        v = self._settings().voice
        # Voice interruption needs an open microphone: hands-free mode only.
        if v.talk_mode == "hands_free" and v.interruption == "speech":
            return "Speaking · talk any time to interrupt"
        return "Speaking · press ⌥Space or Esc to interrupt"

    def _turn_done(self, turn: Turn) -> bool:
        return turn.status not in ("streaming",)

    async def _interrupt(self, reason: CancelReason) -> None:
        started = time.monotonic()
        # Silence first: nothing from the old reply may be heard after this line.
        self._speaker.set_tag(None)
        self._speaker.flush()
        turn = self._turn
        if turn is not None and turn.speak:
            played = (
                self._chunks[self._step_start : self._played + 1]
                if self._played >= self._step_start
                else []
            )
            turn.spoken_text = " ".join(played)
        await self._cancel_turn(reason)
        self._metrics.record("interrupt_latency", (time.monotonic() - started) * 1000)
        if reason == "interrupted":
            self._enter(State.INTERRUPTED, "Interrupted — go ahead")
        elif self.sm.state != State.IDLE:
            self.sm.force_idle()

    async def _cancel_turn(self, reason: CancelReason) -> None:
        task, turn = self._turn_task, self._turn
        self._turn_task = None
        self._turn = None
        for fut in self._pending.values():
            if not fut.done():
                fut.set_result(ConfirmationDecision(False))
        if task is None or task.done():
            return
        if turn is not None:
            turn.cancel_reason = reason
        self._speaker.set_tag(None)
        self._speaker.flush()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await asyncio.wait_for(task, 3.0)

    async def _summarize_later(self, dropped: int) -> None:
        await asyncio.sleep(8.0)  # only while the conversation is idle
        if self.sm.state != State.IDLE:
            return
        try:
            await self._engine.summarize_if_needed(self.session, dropped)
        except SetshineError as exc:
            log.info("summary skipped: %s", exc.code)

    # ============================================================ approvals

    async def _confirm(self, request: ConfirmationRequest) -> ConfirmationDecision:
        assert self._loop is not None
        fut: asyncio.Future[ConfirmationDecision] = self._loop.create_future()
        self._pending[request.id] = fut
        self._enter(State.AWAITING_APPROVAL, "Waiting for your approval")
        self._bus.publish(
            "approval_request",
            id=request.id,
            tool=request.tool,
            action=request.action,
            target=request.target,
            explanation=request.explanation,
            sensitive=request.sensitive,
            warning=request.warning,
            systemPermission=request.system_permission,
            canRemember=request.can_remember,
            rememberLabel=request.remember_label,
        )
        try:
            return await fut
        finally:
            self._pending.pop(request.id, None)
            self._bus.publish("approval_closed", id=request.id)
            if self.sm.state == State.AWAITING_APPROVAL:
                self.sm.to(State.THINKING, "Thinking…")

    # ============================================================ helpers

    def _enter(self, state: State, detail: str | None = None) -> None:
        if self.sm.can(state):
            self.sm.to(state, detail)
        else:
            # Recover rather than wedge: go through IDLE.
            log.debug("forcing %s via idle from %s", state, self.sm.state)
            self.sm.force_idle()
            if state != State.IDLE:
                self.sm.to(state, detail)

    def _publish_state(self, previous: State, current: State, detail: str | None) -> None:
        self._bus.publish("state", state=current.value, previous=previous.value, detail=detail)

    def _publish_error(self, error: SetshineError, turn_id: str | None = None) -> None:
        self._bus.publish("error", turnId=turn_id, **error.to_payload())
        self._enter(State.ERROR, error.title)

    def _spawn(self, coro: Any) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _level_loop(self) -> None:
        last: tuple[float, float] = (-1.0, -1.0)
        idle_since = time.monotonic()
        while True:
            await asyncio.sleep(LEVEL_INTERVAL_S)
            busy = self._speaker.busy
            if busy:
                idle_since = time.monotonic()
            elif time.monotonic() - idle_since > SPEAKER_IDLE_CLOSE_S:
                self._speaker.close_if_idle()
                idle_since = time.monotonic()
            mic = self._mic_level if self._mic.active else 0.0
            playback = level_from_rms(self._speaker.level) if busy else 0.0
            current = (round(mic, 3), round(playback, 3))
            if current != last:
                last = current
                self._bus.publish("level", mic=current[0], playback=current[1])
