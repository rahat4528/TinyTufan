"""Optional local webcam eye-tracking / screen-stare detection.

Privacy guarantees:
- Off by default and strictly opt-in.
- Lazy-imports ``cv2`` only when enabled so the default portable build stays small.
- Processes downscaled grayscale frames in memory only — never saves or uploads
  images, video, or biometric data.
"""

from __future__ import annotations

import importlib.util
import threading
import time
from collections.abc import Callable


def is_opencv_available() -> bool:
    """Return True if optional ``opencv-python`` (``cv2``) is installed."""
    return importlib.util.find_spec("cv2") is not None


class StareDetectorStateMachine:
    """Tracks continuous screen-gaze duration with brief look-away grace and cooldown."""

    def __init__(
        self,
        threshold_seconds: float = 120.0,
        reset_grace_seconds: float = 3.0,
        cooldown_seconds: float = 60.0,
    ) -> None:
        self.threshold_seconds = max(15.0, float(threshold_seconds))
        self.reset_grace_seconds = max(0.5, float(reset_grace_seconds))
        self.cooldown_seconds = max(5.0, float(cooldown_seconds))
        self._stare_started_at: float | None = None
        self._last_seen_at: float | None = None
        self._last_alert_at: float = -1e9

    def set_threshold(self, seconds: float) -> None:
        self.threshold_seconds = max(15.0, float(seconds))

    def reset(self) -> None:
        self._stare_started_at = None
        self._last_seen_at = None

    @property
    def stare_elapsed(self) -> float:
        if self._stare_started_at is None or self._last_seen_at is None:
            return 0.0
        return max(0.0, self._last_seen_at - self._stare_started_at)

    def update(self, eyes_on_screen: bool, now: float) -> bool:
        """Feed one gaze sample; return True once when continuous staring exceeds threshold."""
        if not eyes_on_screen:
            if self._last_seen_at is not None and (now - self._last_seen_at) >= self.reset_grace_seconds:
                self.reset()
            return False

        if self._stare_started_at is None:
            self._stare_started_at = now
        self._last_seen_at = now

        if (now - self._stare_started_at) >= self.threshold_seconds:
            if (now - self._last_alert_at) >= self.cooldown_seconds:
                self._last_alert_at = now
                self._stare_started_at = now
                return True
        return False


class WebcamEyeTracker:
    """Background daemon monitor using optional ``cv2`` Haar cascades (zero saved frames)."""

    def __init__(
        self,
        threshold_seconds: float = 120.0,
        on_stare_alert: Callable[[float], None] | None = None,
        sample_interval_seconds: float = 0.5,
        clock: Callable[[], float] = time.monotonic,
        cv2_loader: Callable[[], object] | None = None,
    ) -> None:
        self._detector = StareDetectorStateMachine(threshold_seconds=threshold_seconds)
        self._on_stare_alert = on_stare_alert
        self._sample_interval = max(0.1, float(sample_interval_seconds))
        self._clock = clock
        self._cv2_loader = cv2_loader
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._status = "Disabled"
        self._lock = threading.Lock()

    @property
    def status(self) -> str:
        with self._lock:
            return self._status

    def _set_status(self, text: str) -> None:
        with self._lock:
            self._status = text

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_threshold(self, seconds: float) -> None:
        self._detector.set_threshold(seconds)

    def start(self) -> tuple[bool, str]:
        if self.is_running:
            return True, self.status
        if self._cv2_loader is None and not is_opencv_available():
            msg = "Optional add-on not installed (run: pip install opencv-python)."
            self._set_status(msg)
            return False, msg

        self._detector.reset()
        self._stop_event.clear()
        self._set_status("Starting local webcam monitor (no images saved)...")
        self._thread = threading.Thread(target=self._run_loop, name="TufanEyeTracker", daemon=True)
        self._thread.start()
        return True, self.status

    def stop(self) -> None:
        self._stop_event.set()
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=1.5)
        self._thread = None
        self._detector.reset()
        self._set_status("Disabled")

    def _run_loop(self) -> None:
        cap = None
        try:
            if self._cv2_loader is not None:
                cv2 = self._cv2_loader()
            else:
                import cv2  # type: ignore[import-not-found]

            face_xml = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            eye_xml = cv2.data.haarcascades + "haarcascade_eye.xml"
            face_cascade = cv2.CascadeClassifier(face_xml)
            eye_cascade = cv2.CascadeClassifier(eye_xml)
            cap = cv2.VideoCapture(0)
            if not cap or not cap.isOpened():
                self._set_status("Webcam unavailable or permission denied.")
                return

            self._set_status("Monitoring locally (no images saved or uploaded).")
            while not self._stop_event.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    self._set_status("Webcam read paused — check camera connection.")
                    self._stop_event.wait(self._sample_interval * 2.0)
                    continue

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                h, w = gray.shape[:2]
                if w > 320:
                    scale = 320.0 / float(w)
                    gray = cv2.resize(gray, (320, max(1, int(h * scale))))

                faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=4, minSize=(48, 48))
                eyes_on_screen = False
                for (fx, fy, fw, fh) in faces:
                    roi = gray[fy : fy + int(fh * 0.65), fx : fx + fw]
                    eyes = eye_cascade.detectMultiScale(roi, scaleFactor=1.15, minNeighbors=3, minSize=(14, 14))
                    if len(eyes) > 0:
                        eyes_on_screen = True
                        break

                if self._detector.update(eyes_on_screen, self._clock()):
                    if self._on_stare_alert is not None:
                        self._on_stare_alert(self._detector.threshold_seconds)

                self._stop_event.wait(self._sample_interval)
        except Exception:
            self._set_status("Eye-tracking error — webcam monitor stopped safely.")
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
