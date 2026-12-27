# Manual Windows Verification Checklist

Run through these checks on Windows 10 and/or Windows 11 before releasing:

- [ ] **Fresh launch:** Double-click `run.bat` on a clean checkout; confirm `.venv` is created, dependencies install, and Tufan appears with no console window.
- [ ] **Single instance:** Launch `run.bat` a second time; confirm no duplicate Tufan spawns and the existing Tufan comes to front.
- [ ] **Visual polish:** Confirm transparency edges look crisp, gradients/shadows look soft 3D, and breathing, blinking, tail wag, leg swing, and ear twitches run smoothly.
- [ ] **Drag & perch:** Drag Tufan gently to several spots on screen; confirm he perches there with swinging legs.
- [ ] **Fling, fall, bounce & dizzy:** Fling Tufan quickly; confirm he tumbles, bounces on the taskbar, gets dizzy with spiral eyes and stars, and recovers smoothly.
- [ ] **Double-click upset & apology:** Double-click Tufan while perched; confirm he tumbles, stays upset after recovering, and clears only after right-clicking **Say sorry** or typing `"sorry"` / `"দুঃখিত"` via **Type apology...**.
- [ ] **Multiple monitors & DPI scaling:** Move Tufan across monitors (e.g., 100% / 125% / 150% scaling); confirm he lands on the active monitor's taskbar and never gets lost off-screen.
- [ ] **Full-screen video/game:** Confirm Tufan behaves normally over borderless full-screen video (note: exclusive-fullscreen DirectX/Vulkan games may hide any desktop overlay by OS design).
- [ ] **Speech bubbles & Bangla shaping:** Confirm rounded bubbles stay inside screen bounds and Bangla conjuncts render cleanly with `Nirmala UI`.
- [ ] **English offline male voice:** Confirm Windows SAPI speaks English lines in a male voice without freezing animations.
- [ ] **Bangla Azure voice:** Enter your own Azure Speech key & region in **Settings & Reminders...**; confirm `bn-BD-PradeepNeural` speaks Bangla lines, and confirm silent bubble fallback when key is blank or offline.
- [ ] **Games:** Play Rock Paper Scissors, Guess My Number, and Catch Me! from the right-click or tray menu.
- [ ] **Timers & alerts:** Verify Focus Timer (25/5 min), Water alert (60 min), Battery alerts (20% discharging / 100% charging), App comments (max once per 10 min, no app names leaked to Bangla TTS), and SQLite reminders persisting across restart in `%APPDATA%\TinyTufan\tinytufan.db`.
- [ ] **Start with Windows:** Confirm default is **off**; toggle on/off in Settings and verify `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\TinyTufan`.
- [ ] **Portable build:** Run `build.bat` and launch `dist\TinyTufan\TinyTufan.exe`.
- [ ] **Clean exit:** Quit from the system tray icon (**Quit TinyTufan**) and confirm both icon and process exit cleanly.
