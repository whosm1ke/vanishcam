# Changelog

## 1.1.0 - 2026-12-25

Fixed:

- After the household mode the call could see a pale silhouette of you in the "empty" room.
- A click on the locked button threw you out of the first setup, and the setup came back at every start.
- The last step of the setup showed the camera and not the call, so you did not see yourself vanish.
- The letter of a hotkey could not be changed.
- "Record by showing" did not record anything.
- Recording a copy could not be finished while you were hidden.
- The microphone stayed on while the copies were playing.
- Closing the window during the countdown silently cancelled capturing the room.
- A preset left traces of the previous one: the cinema bars of Noir stayed in Stream.
- The effect page did not open with the effect in use.
- For the second copy the button said "Finish" although it cancelled the recording.

Changed:

- At first only the two-finger gesture is on, and it uses the effect you have chosen. If you have already used the app, your gestures stay as they were.
- One green button always shows the next step, and only the button half of the shutter reacts to a click.
- The shutter tells what the call really sees: an empty room, your copy, the light or a trail.
- The main window reminds which camera to choose in Zoom and says what every mode does.
- The effect page has one main button: "Vanish like this". A random effect no longer changes the chosen one.
- Making a new gesture starts with one line. The search also finds the theme, the language and starting with Windows.
- Presets explain what they change and show which one is on.
- After you teach the app a gesture, it asks what the gesture should do. New gestures are at the top of the list.
- A room picture with a person in it has its own low beep, and the app says why there is no picture.
- The Picture, Outline and Motion echo pages show the video next to the sliders.
- Another camera can be chosen at any time: click the camera in the main window or open Settings → System. It needs its own room picture. While you are hidden, the call keeps seeing the empty room.
- The household mode no longer shows "Be right back" to the call unless you write a caption. If you have already used the app, it stays.
- Removing several copies asks first.
- Technical words in the settings are replaced with plain ones, and messages say what to do next.

## 1.0.1 - 2026-12-24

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
