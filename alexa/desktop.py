"""Qt landing window; only the worker accesses the conversation."""

from pathlib import Path
from textwrap import wrap

from PyQt6 import sip
from PyQt6.QtCore import QMetaObject, QObject, Qt, QThread, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtQml import QQmlApplicationEngine

from .memory import Conversation


class Worker(QObject):
    completed = pyqtSignal(str, list)
    status = pyqtSignal(str)
    transcript = pyqtSignal(str)
    rootsChanged = pyqtSignal(list)

    def __init__(self, conversation):
        super().__init__()
        self.conversation = conversation
        self._speech = None

    def speech(self):
        if self._speech is None:
            from .speech import Speech
            self._speech = Speech()
        return self._speech

    @pyqtSlot()
    def dictate(self):
        try:
            from .speech import ACK, capture
            self.status.emit("Speaking acknowledgment…")
            self.speech().speak(ACK)
            if QThread.currentThread().isInterruptionRequested():
                return
            self.status.emit("Listening… Speak now, then pause.")
            audio = capture(QThread.currentThread().isInterruptionRequested)
            self.transcribe(audio)
        except Exception as error:
            self.completed.emit(f"Voice input: {error}", list(map(str, self.conversation.paths)))

    @pyqtSlot(object)
    def transcribe(self, audio):
        try:
            self.status.emit("Transcribing locally…")
            self.transcript.emit(self.speech().transcribe(audio))
            self.completed.emit("Voice instruction sends after 1 second. Edit to restart the timer, or press Escape to cancel.",
                                list(map(str, self.conversation.paths)))
        except Exception as error:
            self.completed.emit(f"Voice input: {error}", list(map(str, self.conversation.paths)))

    @pyqtSlot(str)
    def run(self, instruction):
        self._run(instruction, False)

    @pyqtSlot(str)
    def voiceTurn(self, instruction):
        self._run(instruction, True)

    def _run(self, instruction, spoken):
        try:
            turn = self.conversation.turn(instruction)
            paths = [str(path) for path in self.conversation.paths]
            text = turn.text
            if paths and turn.action == "search":
                text = f"{len(paths)} matching result(s). Select a path to open it."
            if spoken or turn.action in {"open", "document-answer", "document-error"}:
                self.status.emit("Speaking reply…")
                try:
                    reply = text.partition("\nSource:")[0] if turn.action == "document-answer" else text.split("\n", 1)[0]
                    for sentence_group in wrap(reply, width=440):
                        self.speech().speak(sentence_group)
                except Exception as error:
                    text += f"\nVoice playback: {error}"
            self.completed.emit(text, paths)
        except Exception as error:
            # Report failures across the Qt thread boundary; never leave the UI busy.
            self.completed.emit(str(error), list(map(str, self.conversation.paths)))

    @pyqtSlot()
    def reset(self):
        try:
            self.conversation = Conversation(self.conversation.index)
            self.completed.emit("Ready for a typed instruction.", [])
        except Exception as error:
            self.completed.emit(str(error), [])

    @pyqtSlot()
    def workspace(self):
        try:
            files = self.conversation.index.files
            files.open(files.root)
            self.completed.emit("Opened the approved workspace.", [])
        except Exception as error:
            self.completed.emit(str(error), [])

    @pyqtSlot(str)
    def addFolder(self, directory):
        from .files import FileManager
        from .index import MetadataIndex
        from .workspace import Workspace
        try:
            current = self.conversation.index
            indexes = list(current.indexes) if isinstance(current, Workspace) else [current]
            added = MetadataIndex(FileManager(Path(directory)))
            if all(i.files.root != added.files.root for i in indexes):
                for i in [*indexes, added]:
                    if i is added or not i.database.exists():
                        i.scan()
                indexes.append(added)
                combined = Workspace(indexes)
                from .memory import Episodes
                self.conversation.episodes = Episodes(combined)
                self.conversation.index = combined
            self.rootsChanged.emit([str(i.files.root) for i in indexes])
            self.completed.emit(f"Searching {len(indexes)} approved folder(s).", [])
        except Exception as error:
            self.completed.emit(f"Could not add folder: {error}", [])


class LandingModel(QObject):
    changed = pyqtSignal()
    requested = pyqtSignal(str)
    resetRequested = pyqtSignal()
    workspaceRequested = pyqtSignal()
    micRequested = pyqtSignal()
    voiceRequested = pyqtSignal(str)
    transcriptReady = pyqtSignal(str)
    armWake = pyqtSignal(bool)
    awakened = pyqtSignal()
    folderRequested = pyqtSignal(str)
    foldersUpdated = pyqtSignal(list)
    audioRequested = pyqtSignal(object)

    @pyqtSlot()
    def onWake(self):
        if self._mic and not self._busy and not self._draft:
            self.awakened.emit()
            self.dictate()

    def __init__(self):
        super().__init__()
        self._busy = False
        self._mic = True
        self._message = "Ready for a typed instruction."
        self._paths = []
        self._draft = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._sendDraft)

    @pyqtSlot(str)
    def receiveTranscript(self, text):
        self._draft = text.strip()
        self.transcriptReady.emit(text)

    @pyqtSlot(str)
    def editVoice(self, text):
        if self._draft:
            self._draft = text.strip()
            if self._draft:
                self._timer.start()
            else:
                self.cancelVoice()

    @pyqtSlot()
    def cancelVoice(self):
        self._timer.stop()
        self._draft = ""
        if not self._busy:
            self.armWake.emit(self._mic)

    @pyqtProperty(bool, notify=changed)
    def micOn(self):
        return self._mic

    @pyqtSlot()
    def toggleMic(self):
        self._mic = not self._mic
        self.changed.emit()
        self.armWake.emit(self._mic and not self._busy and not self._draft)

    @pyqtSlot(object)
    def receivedAudio(self, audio):
        if self._mic and not self._busy and not self._draft:
            self._start()
            self.audioRequested.emit(audio)

    def _sendDraft(self):
        if self._draft:
            self.submitVoice(self._draft)

    @pyqtSlot(QUrl)
    def approveFolder(self, url):
        if not self._busy and url.isLocalFile():
            self._start()
            self.folderRequested.emit(url.toLocalFile())

    @pyqtProperty(bool, notify=changed)
    def busy(self):
        return self._busy

    @pyqtProperty(str, notify=changed)
    def message(self):
        return self._message

    @pyqtProperty("QStringList", notify=changed)
    def paths(self):
        return self._paths

    @pyqtSlot(str)
    def submit(self, instruction):
        if self._busy or not instruction.strip():
            return
        self._start()
        self.requested.emit(instruction.strip())

    def _start(self):
        self._timer.stop()
        self._draft = ""
        self._busy = True
        self.armWake.emit(False)
        self._message = "Working locally…"
        self.changed.emit()

    @pyqtSlot()
    def dictate(self):
        if not self._busy:
            self._start()
            self.micRequested.emit()

    @pyqtSlot(str)
    def submitVoice(self, instruction):
        if not self._busy and instruction.strip():
            self._start()
            self.voiceRequested.emit(instruction.strip())

    @pyqtSlot(str)
    def status(self, text):
        self._message = text
        self.changed.emit()

    @pyqtSlot()
    def newChat(self):
        if not self._busy:
            self._start()
            self.resetRequested.emit()

    @pyqtSlot()
    def openWorkspace(self):
        if not self._busy:
            self._start()
            self.workspaceRequested.emit()

    @pyqtSlot(int)
    def openRow(self, row):
        if 0 <= row < len(self._paths):
            self.submit(f"open {row + 1}")

    @pyqtSlot(str, list)
    def finish(self, message, paths):
        self._busy = False
        self._message = message
        self._paths = list(paths)
        self.changed.emit()
        if self._draft:
            self._timer.start()
        else:
            self.armWake.emit(self._mic)


def launch(index, wake=False):
    app = QGuiApplication(["Alexa"])
    engine = QQmlApplicationEngine()
    model = LandingModel()
    engine.rootContext().setContextProperty("landing", model)
    engine.rootContext().setContextProperty("approvedRoot", str(index.files.root))
    engine.rootContext().setContextProperty("explorerMode", index.files.root == Path("/"))
    engine.rootContext().setContextProperty("wakeMode", wake)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("Landing.qml"))))
    if not engine.rootObjects():
        raise RuntimeError("Could not load Alexa's QML landing window.")
    thread = QThread()
    worker = Worker(Conversation(index))
    worker.moveToThread(thread)
    model.requested.connect(worker.run)
    model.micRequested.connect(worker.dictate)
    model.voiceRequested.connect(worker.voiceTurn)
    model.audioRequested.connect(worker.transcribe)
    worker.transcript.connect(model.receiveTranscript)
    model.folderRequested.connect(worker.addFolder)
    worker.rootsChanged.connect(model.foldersUpdated)
    worker.status.connect(model.status)
    model.resetRequested.connect(worker.reset)
    model.workspaceRequested.connect(worker.workspace)
    worker.completed.connect(model.finish)
    from .wake import WakeMonitor
    monitor = WakeMonitor(worker, wait_for_wake=wake)
    monitor.moveToThread(thread)
    model.armWake.connect(monitor.arm)
    monitor.detected.connect(model.onWake)
    monitor.utteranceReady.connect(model.receivedAudio)
    monitor.failed.connect(model.status)
    thread.finished.connect(monitor.deleteLater)
    if wake:
        engine.rootObjects()[0].showMinimized()
    thread.finished.connect(worker.deleteLater)
    thread.start()
    model.armWake.emit(True)
    try:
        return app.exec()
    finally:
        thread.requestInterruption()
        if monitor is not None:
            QMetaObject.invokeMethod(monitor, "stop", Qt.ConnectionType.BlockingQueuedConnection)
        thread.quit()
        thread.wait()
        # Destroy bindings while their Python context properties are still alive.
        sip.delete(engine)
