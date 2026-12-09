"""Idle-only local wake detection. No wake transcript enters conversation history."""

from collections import deque
from contextlib import ExitStack
import os
import re

import numpy as np
from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from .speech import CommandDetector, FRAME, MODELS, microphone


class PhraseDetector:
    def __init__(self, speech):
        from openwakeword import Model
        models = MODELS / "openwakeword"
        self.model = Model(wakeword_models=[str(models / "alexa_v0.1.onnx")],
                           inference_framework="onnx",
                           melspec_model_path=str(models / "melspectrogram.onnx"),
                           embedding_model_path=str(models / "embedding_model.onnx"))
        self.speech = speech
        self.history = deque(maxlen=32)  # 2.56 seconds at 80 ms per block
        self.reset()

    def reset(self):
        self.history.clear()
        self.model.reset()
        self.trailing = 0
        self.cooldown = 0

    def feed(self, block):
        self.history.append(block)
        score = self.model.predict(block)["alexa_v0.1"]
        if self.cooldown:
            self.cooldown -= 1
        elif self.trailing:
            self.trailing -= 1
            if not self.trailing:
                self.cooldown = 15
                samples = np.concatenate(self.history).astype("float32") / 32768
                segments, _ = self.speech.recognizer.transcribe(
                    samples, language="en", beam_size=1, condition_on_previous_text=False)
                words = re.findall(r"[a-z]+", " ".join(s.text for s in segments).lower())
                return words[-2:] == ["hey", "alexa"]
        elif score >= 0.5:
            self.trailing = 4  # Include the end of the candidate before verifying.
        return False


class WakeMonitor(QObject):
    detected = pyqtSignal()
    failed = pyqtSignal(str)
    utteranceReady = pyqtSignal(object)

    def __init__(self, worker, wait_for_wake=True):
        super().__init__()
        self.worker = worker
        self.detector = None
        self.wait_for_wake = wait_for_wake
        self.resources = ExitStack()
        self.stream = None
        self.pending = bytearray()
        self.disabled = False
        self.timer = QTimer(self)
        self.timer.setInterval(40)
        self.timer.timeout.connect(self.tick)

    @pyqtSlot(bool)
    def arm(self, enabled=True):
        if not enabled:
            self.stop()
            return
        if self.disabled or self.stream is not None:
            return
        try:
            if self.detector is None:
                self.detector = PhraseDetector(self.worker.speech()) if self.wait_for_wake else CommandDetector()
            self.stream = self.resources.enter_context(microphone())
            os.set_blocking(self.stream.fileno(), False)
            self.timer.start()
        except Exception as error:
            self.fail(error)

    @pyqtSlot()
    def stop(self):
        self.timer.stop()
        self.resources.close()
        self.stream = None
        self.pending.clear()
        if self.detector is not None:
            self.detector.reset()

    def fail(self, error):
        self.disabled = True
        self.stop()
        self.failed.emit(f"Wake listener stopped: {error}. Restart wake mode to retry.")

    @pyqtSlot()
    def tick(self):
        try:
            data = os.read(self.stream.fileno(), 8192)
            if not data:
                raise RuntimeError("Microphone stream ended")
            self.pending.extend(data)
            block_bytes = 2560 if self.wait_for_wake else FRAME * 2
            while len(self.pending) >= block_bytes:
                block = np.frombuffer(bytes(self.pending[:block_bytes]), dtype="<i2")
                del self.pending[:block_bytes]
                if self.detector.feed(block):
                    if self.wait_for_wake:
                        self.stop()
                        self.wait_for_wake = False
                        self.detector = None
                        self.detected.emit()
                    else:
                        audio = self.detector.utterance.audio()
                        self.stop()
                        self.utteranceReady.emit(audio)
                    return
        except BlockingIOError:
            pass
        except Exception as error:
            self.fail(error)
