const HOST_NAME = "com.tufan.reels";
let port = null;

function ensurePort() {
  if (port) return port;
  try {
    port = chrome.runtime.connectNative(HOST_NAME);
    port.onDisconnect.addListener(() => {
      port = null;
    });
  } catch (_err) {
    port = null;
  }
  return port;
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!sender.url || !/^https?:\/\/([a-z0-9-]+\.)?instagram\.com\//i.test(sender.url)) {
    sendResponse({ ok: false, error: "origin_not_allowed" });
    return false;
  }
  if (!msg || (msg.type !== "ping" && msg.type !== "reel_view")) {
    sendResponse({ ok: false, error: "unsupported_type" });
    return false;
  }
  const activePort = ensurePort();
  if (!activePort) {
    sendResponse({ ok: false, error: "native_host_unavailable" });
    return false;
  }
  const cleanPayload = msg.type === "ping"
    ? { type: "ping" }
    : { type: "reel_view", reel_id: String(msg.reel_id || "") };
  try {
    activePort.postMessage(cleanPayload);
    sendResponse({ ok: true });
  } catch (_err) {
    port = null;
    sendResponse({ ok: false, error: "send_failed" });
  }
  return false;
});
