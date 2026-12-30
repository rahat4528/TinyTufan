(() => {
  const MIN_WATCH_MS = 2000;
  const HEARTBEAT_MS = 30000;
  const REEL_PATH_RE = /^\/reels?\/([A-Za-z0-9_-]{3,40})\/?$/;

  let currentReelId = null;
  let watchTimer = null;
  let lastUrl = "";
  let sentTodayKey = "";
  const sentIds = new Set();

  function todayKey() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function resetDailySetIfNeeded() {
    const key = todayKey();
    if (key !== sentTodayKey) {
      sentTodayKey = key;
      sentIds.clear();
    }
  }

  function extractReelId() {
    const m = REEL_PATH_RE.exec(window.location.pathname);
    return m ? m[1] : null;
  }

  function sendToHost(payload) {
    try {
      chrome.runtime.sendMessage(payload, () => {
        void chrome.runtime.lastError;
      });
    } catch (_err) {
      // Extension reloaded or host disconnected; Tufan shows "Not connected".
    }
  }

  function clearWatchTimer() {
    if (watchTimer !== null) {
      clearTimeout(watchTimer);
      watchTimer = null;
    }
  }

  function scheduleIfReel() {
    resetDailySetIfNeeded();
    const id = extractReelId();
    if (id === currentReelId && watchTimer !== null) return;
    clearWatchTimer();
    currentReelId = id;
    if (!id || document.visibilityState !== "visible" || sentIds.has(id)) return;
    watchTimer = setTimeout(() => {
      watchTimer = null;
      if (document.visibilityState === "visible" && extractReelId() === id && !sentIds.has(id)) {
        sentIds.add(id);
        sendToHost({ type: "reel_view", reel_id: id });
      }
    }, MIN_WATCH_MS);
  }

  function checkRoute() {
    if (window.location.href !== lastUrl) {
      lastUrl = window.location.href;
      scheduleIfReel();
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      scheduleIfReel();
    } else {
      clearWatchTimer();
    }
  });

  setInterval(checkRoute, 500);
  setInterval(() => {
    if (document.visibilityState === "visible") {
      sendToHost({ type: "ping" });
    }
  }, HEARTBEAT_MS);

  sendToHost({ type: "ping" });
  checkRoute();
})();
