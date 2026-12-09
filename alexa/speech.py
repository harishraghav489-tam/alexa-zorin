"""Offline, bounded single-utterance capture and speech playback via PipeWire."""

from collections import deque
from contextlib import contextmanager
from functools import cached_property
import os
from pathlib import Path
import select
import subprocess
import time

import numpy as np


MODELS = Path.home() / ".local/share/alexa-zorin/models"
WHISPER = MODELS / "whisper-base.en"
VOICE = MODELS / "piper/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
RATE = 16000
FRAME = 512
ACK = "Yeah, I'm here."


@contextmanager
def microphone():
    with subprocess.Popen(["/usr/bin/pw-record", "--rate", str(RATE), "--channels", "1",
                           "--format", "s16", "-"], stdout=subprocess.PIPE) as mic:
        try:
            yield mic.stdout
        finally:
            mic.terminate()
            try:
                mic.wait(timeout=2)
            except subprocess.TimeoutExpired:
                mic.kill()


class Utterance:
    """At 32 ms/frame, keep 256 ms of onset and stop after 800 ms of quiet."""
    def __init__(self):
        self.pre = deque(maxlen=8)
        self.frames = []
        self.voiced = 0
        self.quiet = 0

    def add(self, frame, probability):
        if probability >= 0.5:
            if not self.frames:
                self.frames.extend(self.pre)
            self.voiced += 1
            self.quiet = 0
        elif not self.frames:
            self.pre.append(frame)
            return False
        else:
            self.quiet += 1
        self.frames.append(frame)
        if self.quiet >= 25 and self.voiced < 4:
            self.frames.clear()
            self.pre.clear()
            self.voiced = self.quiet = 0
            return False
        return self.quiet >= 25

    def audio(self):
        if self.voiced < 4:
            raise ValueError("No speech detected. Try the microphone again.")
        return np.concatenate(self.frames)


class CommandDetector:
    def __init__(self):
        from faster_whisper.vad import get_vad_model
        self.session = get_vad_model().session
        self.reset()

    def reset(self):
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros_like(self.h)
        self.context = np.zeros(64, dtype=np.float32)
        self.utterance = Utterance()

    def feed(self, pcm):
        frame = pcm.astype(np.float32) / 32768
        samples = np.concatenate((self.context, frame)).reshape(1, -1)
        prob, self.h, self.c = self.session.run(None, {"input": samples, "h": self.h, "c": self.c})
        self.context = frame[-64:]
        return self.utterance.add(frame, prob.item()) or len(self.utterance.frames) >= 562


def capture(cancelled):
    detector = CommandDetector()
    buffer = bytearray()
    start = time.monotonic()
    with microphone() as stream:
        while time.monotonic() - start < 18:
            if cancelled():
                raise RuntimeError("Recording stopped.")
            if not detector.utterance.frames and time.monotonic() - start > 6:
                break
            if not select.select([stream], [], [], 0.2)[0]:
                continue
            data = os.read(stream.fileno(), 8192)
            if not data:
                raise RuntimeError("Microphone stream ended. Check the default PipeWire input.")
            buffer.extend(data)
            while len(buffer) >= FRAME * 2:
                frame = np.frombuffer(bytes(buffer[:FRAME * 2]), dtype="<i2")
                del buffer[:FRAME * 2]
                if detector.feed(frame):
                    return detector.utterance.audio()
    return detector.utterance.audio()


class Speech:
    @cached_property
    def voice(self):
        from piper import PiperVoice
        if not VOICE.is_file():
            raise ValueError(f"Piper voice is missing: {VOICE}")
        return PiperVoice.load(str(VOICE))

    @cached_property
    def recognizer(self):
        from faster_whisper import WhisperModel
        if not WHISPER.is_dir():
            raise ValueError(f"Whisper model is missing: {WHISPER}")
        return WhisperModel(str(WHISPER), device="cpu", compute_type="int8",
                            cpu_threads=4, local_files_only=True)

    def speak(self, text):
        pcm = b"".join(chunk.audio_int16_bytes for chunk in self.voice.synthesize(text[:450]))
        subprocess.run(["/usr/bin/pw-play", "--rate", str(self.voice.config.sample_rate),
                        "--channels", "1", "--format", "s16", "-"], input=pcm,
                       timeout=60, check=True)

    def transcribe(self, audio):
        segments, _ = self.recognizer.transcribe(audio, language="en", beam_size=1,
                                                  condition_on_previous_text=False)
        text = " ".join(segment.text.strip() for segment in segments).strip()
        if not text:
            raise ValueError("No words recognized. Try again.")
        return text
