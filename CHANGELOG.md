# Changelog

## 1.0.1 (not released yet)

New:

- VanishCam is now an ordinary Windows app with an installer, a Start menu icon and an uninstaller. Python is not needed.

Fixed:

- The window leaked about 40 MB of memory every second while it showed video.
- The language switch in the settings did nothing.
- The settings were unreadable in the compact and in a small window. They now open one level at a time.
- The household page stayed empty when the settings were opened without choosing a section.
- After the particles were gone, the room kept waving for almost a second.
- Several notices in a row replaced each other before anybody could read them.
- A damaged settings file was overwritten by the next change. It is now kept aside.
- Uneven letters at the scale of 125% and 150%.
- While you were coming back, the shutter said that you were still visible.

Changed:

- The language can be chosen on the first step of the first start.
- An own colour picker that speaks the language of the app.
- Restarting the app while you are hidden asks first, because the call will see normal video.
- Errors say what to do in plain words.
- The app talks to OBS Virtual Camera with its own code and no longer needs a library under the GPL.
- The self-check opens every part of the window.
- A mode without a webcam for testing: `--video`, `--gestures`, `--no-obs`, `--save`, `--seconds`.

## 1.0.0

The first public version.

- Vanishing and reappearing by a gesture, a hotkey or a click, with seven built-in effects and an effect editor.
- Modes: Invisible household, Light in your palm, One-man band, Motion echo.
- Own gestures, combinations, lights and presets.
- The interface in English (default) and Ukrainian. The language changes without a restart.
- Settings are stored in `%APPDATA%\VanishCam`, models and the log in `%LOCALAPPDATA%\VanishCam`.
- Models are downloaded when they are first needed and verified by checksum.
