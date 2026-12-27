# TinyTufan Blueprint

You are the lead developer, UI/UX designer and tester for TinyTufan, a
desktop pet for Windows. Save this blueprint as BLUEPRINT.md and follow
it. Summarize your understanding, list any risks, and do not code until I
send Prompt 1.

## My Decisions

- Tufan is a cute male cat with a soft 3D look and a manly voice.
- He speaks English and Bangla. Bangla uses a ready-made online voice.
- He can perch anywhere on the screen and swings his legs while perched.
- He behaves as usual during full-screen videos and games.
- Draggable, right-click menu, several moods, natural falls.
- Double-click while perched: he tumbles, gets upset and stays upset
  until I apologize.
- Games: Rock Paper Scissors, Guess My Number, Catch Me.
- Reminders, focus timer, water and battery alerts, comments about the
  app I'm using.
- Runs easily from source and packages as a small Windows app.

## Defaults

- Apology: "Say sorry" in the menu, or type "sorry" / "দুঃখিত".
- Focus 25/5 minutes; water every 60 minutes.
- Battery alerts at 20% and at 100% while charging.
- App comments at most once every 10 minutes.
- Start with Windows: off. Windows 10 and 11.
- Portable build; private GitHub repository.

## Architecture

Modules: `app`, `pet` (drawing, animation, physics, states, moods),
`voice`, `games`, `features`, `system monitors`, `UI` and `storage`.
Monitors send events to the behavior state machine, which controls
animation and speech. Store settings and reminders in SQLite under
`%APPDATA%\TinyTufan`.

## UI/UX

Transparent always-on-top pet, rounded speech bubbles that stay on
screen, small game panels, a settings window and a tray icon. Warm
colors, readable Bangla text, smooth animation.

## Stack

Python 3.10+, PySide6, Windows offline male voice for English, Azure
Speech `bn-BD-PradeepNeural` for Bangla, `psutil`, `pywin32`, SQLite,
`pytest`, `pytest-qt`, PyInstaller. Check current official
documentation, choose compatible versions and pin them.

## Privacy

No keylogging or screenshots. Read only the active app's process name.
The only network use is Bangla speech: send only the text to be spoken,
disclose this in Settings, and never include app or file names. Never
commit or bundle API keys; each user enters their own.

## Testing

Unit tests for logic with a fake clock, battery and voice; UI tests for
interactions; a manual Windows checklist.

## Working Rules

- One prompt is one phase. After it, run tests, fix bugs, commit, push,
  report briefly and wait.
- Ask one short question at a time when you need input.
- Never claim something was tested unless you ran it. List what I must
  check myself.
- No placeholders or unfinished features.
- If you cannot access GitHub or Windows, say so and give me exact steps.
