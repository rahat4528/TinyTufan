"""Optional local webcam eye-tracking / screen-stare detection.

Privacy guarantees:
- Off by default and strictly opt-in.
- Lazy-imports ``cv2`` only when enabled so the default portable build stays small.
- Processes downscaled grayscale frames in memory only — never saves or uploads
  images, video, or biometric data.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import importlib.util
import sys
import threading
import time
from collections.abc import Callable


def is_opencv_available() -> bool:
    """Return True if optional ``opencv-python`` (``cv2``) is installed."""
    return importlib.util.find_spec("cv2") is not None


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def read_windows_idle_seconds() -> float | None:
    """Return seconds since last OS input using GetLastInputInfo (never logs keys)."""
    if sys.platform != "win32":
        return None
    try:
        info = _LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(_LASTINPUTINFO)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        tick = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        elapsed_ms = (tick - info.dwTime) & 0xFFFFFFFF
        return elapsed_ms / 1000.0
    except Exception:
        return None


def is_fullscreen_video_or_media_active() -> bool:
    """Return True if Windows reports full-screen app/video/presentation mode (zero titles/screenshots)."""
    if sys.platform != "win32":
        return False
    try:
        state = ctypes.c_int(0)
        hr = ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state))
        # 2=QUNS_BUSY (full-screen app), 3=QUNS_RUNNING_D3D_FULL_SCREEN, 4=QUNS_PRESENTATION_MODE
        return hr == 0 and state.value in (2, 3, 4)
    except Exception:
        return False


class StareDetectorStateMachine:
    """Tracks continuous screen-gaze duration (default: 20 min threshold, 20 s look-away reset)."""

    def __init__(
        self,
        threshold_seconds: float = 1200.0,
        reset_grace_seconds: float = 20.0,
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
        """Feed one gaze/active sample; return True once when continuous time exceeds threshold."""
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


class IdleStareMonitor:
    """No-camera fallback estimating from mouse/keyboard activity (never logs keys).

    Does not reset just because a full-screen video or presentation plays without
    mouse/keyboard movement.
    """

    def __init__(
        self,
        threshold_seconds: float = 1200.0,
        reset_grace_seconds: float = 20.0,
        idle_reader: Callable[[], float | None] = read_windows_idle_seconds,
        video_playing_fn: Callable[[], bool] = is_fullscreen_video_or_media_active,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._detector = StareDetectorStateMachine(
            threshold_seconds=threshold_seconds,
            reset_grace_seconds=reset_grace_seconds,
        )
        self._idle_reader = idle_reader
        self._video_playing_fn = video_playing_fn
        self._clock = clock

    def set_threshold(self, seconds: float) -> None:
        self._detector.set_threshold(seconds)

    def reset(self) -> None:
        self._detector.reset()

    def poll(self) -> tuple[bool, float]:
        """Poll activity & full-screen video state; return (should_alert, threshold_seconds)."""
        if self._video_playing_fn():
            return self._detector.update(True, self._clock()), self._detector.threshold_seconds
        idle_s = self._idle_reader()
        if idle_s is None:
            return False, self._detector.threshold_seconds
        active = idle_s < self._detector.reset_grace_seconds
        return self._detector.update(active, self._clock()), self._detector.threshold_seconds


class WebcamEyeTracker:
    """Background daemon monitor using optional ``cv2`` Haar cascades (zero saved frames)."""

    def __init__(
        self,
        threshold_seconds: float = 1200.0,
        reset_grace_seconds: float = 20.0,
        on_stare_alert: Callable[[float], None] | None = None,
        on_status_changed: Callable[[str, bool], None] | None = None,
        sample_interval_seconds: float = 0.5,
        clock: Callable[[], float] = time.monotonic,
        cv2_loader: Callable[[], object] | None = None,
    ) -> None:
        self._detector = StareDetectorStateMachine(
            threshold_seconds=threshold_seconds,
            reset_grace_seconds=reset_grace_seconds,
        )
        self._on_stare_alert = on_stare_alert
        self._on_status_changed = on_status_changed
        self._sample_interval = max(0.1, float(sample_interval_seconds))
        self._clock = clock
        self._cv2_loader = cv2_loader
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._status = "Disabled"
        self._camera_active = False
        self._lock = threading.Lock()

    @property
    def status(self) -> str:
        with self._lock:
            return self._status

    @property
    def camera_active(self) -> bool:
        with self._lock:
            return self._camera_active

    def _set_status(self, text: str, camera_active: bool = False) -> None:
        with self._lock:
            self._status = text
            self._camera_active = camera_active
        if self._on_status_changed is not None:
            self._on_status_changed(text, camera_active)

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_threshold(self, seconds: float) -> None:
        self._detector.set_threshold(seconds)

    def start(self) -> tuple[bool, str]:
        if self.is_running:
            return True, self.status
        if self._cv2_loader is None and not is_opencv_available():
            msg = "Camera mode disabled — OpenCV (opencv-python) is not included in this build. Estimating from mouse and keyboard activity."
            self._set_status(msg, camera_active=False)
            return False, msg

        self._detector.reset()
        self._stop_event.clear()
        self._set_status("Starting local webcam monitor (no images saved)...", camera_active=False)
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
        self._set_status("Disabled", camera_active=False)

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
                self._set_status("Webcam unavailable — using no-camera idle timer.", camera_active=False)
                return

            self._set_status("Camera ON — local only (no images saved or uploaded).", camera_active=True)
            while not self._stop_event.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    self._set_status("Webcam read paused — check camera connection.", camera_active=True)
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
            self._set_status("Eye-tracking error — switched to safe idle timer.", camera_active=False)
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass
            with self._lock:
                if self._camera_active:
                    self._camera_active = False
                    if self._on_status_changed is not None:
                        self._on_status_changed("Disabled", False)
