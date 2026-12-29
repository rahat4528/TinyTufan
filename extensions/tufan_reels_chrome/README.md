# Tufan Instagram Reels Counter — Chrome Extension

Counts unique Instagram Reels watched for **2 seconds or more** per day on PC Chrome and sends **only the Reel ID** to Tufan via Windows **Native Messaging** (stdio only — **zero open network ports**, zero cloud, never reads messages, passwords, or captions).

## Install (3 Steps)
1. Open Chrome → `chrome://extensions/` → enable **Developer mode**.
2. Click **Load unpacked** and select this folder (`extensions\tufan_reels_chrome`).
3. Copy the **32-letter Extension ID** shown under the card, then run:
   ```powershell
   .\scripts\register_reels_extension.bat
   ```
   Paste the Extension ID when prompted. It registers `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.tufan.reels` (no admin needed).

Reload the Instagram tab. Tufan's **Reels Counter** dialog will switch from **`Not connected`** to **`Connected (Chrome)`**.
