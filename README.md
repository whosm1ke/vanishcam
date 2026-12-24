# VanishCam

**English** · [Українська](README.uk.md)

VanishCam is a Windows app that makes you vanish from your webcam in the middle of a call. Show a V sign, crumble into particles, and the others see an empty room. Show it again and you are back.

The app takes the video from your webcam, adds the effect and sends the result to OBS Virtual Camera. In Zoom, Google Meet, Microsoft Teams or Discord you pick that camera instead of your own.

<!-- Place for a demo GIF: save it as docs/images/demo.gif and replace the picture below with ![Demo](docs/images/demo.gif) -->
![The VanishCam window in the middle of the Ash effect](docs/images/vanishing.jpg)

*All pictures here are taken from the real app. The person and the room are computer-drawn and stand in for a webcam.*

## What it can do

**Vanishing.** Seven built-in effects: Ash, Flame, Teleport, Vortex, Pixels, Glitch and Ice. The wave can start from your hand. You can edit any effect with sliders and save it as your own.

![The seven effects](docs/images/effects.jpg)

**Gestures.** Seven gestures work out of the box, one or both hands, alone or in sequences of up to four. You can teach the app a gesture of your own. Every combination can start an effect or an action.

**Invisible household.** Everyone but you disappears, and the room stays as it is. You choose who stays in frame and draw zones that are always covered. While you are away, the call sees the room with a caption.

**Light in your palm.** A ball of light follows your hand, lights up your face and casts shadows. There are 14 ready looks, from soft studio light to a candle. You can hang the light in the air and set up three lamps of your own.

![Light in your palm](docs/images/light.jpg)

**One-man band.** Record yourself playing or singing, and your copy keeps playing in a loop. Every next layer falls into the beat.

**Motion echo.** Copies of you from a moment ago follow your movements.

**The window.** Light and dark theme, a compact view, a tray icon and a small floating indicator that people you share your screen with do not see. The interface is in English and Ukrainian.

![The dark theme. The person is hidden, and the call sees an empty room](docs/images/hidden.jpg)

## Requirements

- Windows 10 or 11, 64-bit. The floating indicator is hidden from screen sharing on Windows 10 version 2004 and newer.
- Python 3.13, 64-bit. Python 3.12 is allowed too, but the app was tested only on 3.13.
- [OBS Studio](https://obsproject.com). The app needs only its virtual camera, so OBS itself can stay closed.
- A graphics card with OpenGL 3.3. An integrated one will do.
- A graphics card with DirectX 12 for the detailed relief in the light and household modes. On a slower one the app switches to a simplified relief by itself.
- Internet access for the first start, to download the models.

## Installation

The commands are for PowerShell.

1. Install Python and OBS Studio if you do not have them. Then open a new PowerShell window.

   ```powershell
   winget install Python.Python.3.13
   ```

   ```powershell
   winget install OBSProject.OBSStudio
   ```

2. Open OBS once, click **Start Virtual Camera**, then stop it and close OBS. This registers the virtual camera in Windows.

3. Get the code: on the repository page click **Code → Download ZIP** and unpack it, or clone the repository with git. Go to that folder.

   ```powershell
   cd "C:\path\to\the\folder"
   ```

4. Create a separate environment and install the app into it.

   ```powershell
   py -3.13 -m venv .venv
   ```

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -c constraints.txt .
   ```

5. Run the self-check. It downloads the main models and tests OBS, the graphics card and the settings. The webcam stays off.

   ```powershell
   .\.venv\Scripts\python.exe -m vanishcam --check
   ```

## Running

Close the programs that use your webcam, then start the app:

```powershell
.\.venv\Scripts\vanishcam.exe
```

The first start takes you through three steps:

1. Pick the camera that films you.
2. Check the virtual camera. If something is wrong, the app says what to do.
3. Click **Start the countdown** and step out of frame. The app waits until the frame is empty and captures the room. A short beep means you can come back.

The picture of the room is kept only in memory, so the app asks you to step out at every start. Do not move the camera afterwards. If the light in the room changes a lot, capture the room again with **Ctrl+Alt+B**.

The close button hides the window in the system tray, near the clock. To quit, use **Quit** in the tray menu.

**Language.** The app starts in English. To switch to Ukrainian, open **Settings → Language and look → Language**, or right-click the tray icon and choose **Language / Мова**. The change applies at once.

## Choosing the camera in a call

Start VanishCam first, then choose **OBS Virtual Camera**:

- **Zoom:** Settings → Video → Camera. During a call, use the arrow next to the Video button.
- **Google Meet:** ⋮ → Settings → Video → Camera. If the camera is not in the list, restart the browser completely.
- **Microsoft Teams:** Settings → Devices → Camera. During a call, use the arrow next to the Camera button.
- **Discord:** User Settings → Voice & Video → Camera.

**Turn off background blur and background replacement in these apps.** They cut the person out themselves and would remove the particles that fly away from you.

The call may show you your own video mirrored. The others see it the right way round.

## Hotkeys

They work in any program. You can change the letters in **Settings → Hotkeys**.

| Action | Keys |
|---|---|
| Vanish or reappear | Ctrl+Alt+V |
| Capture the room again | Ctrl+Alt+B |
| Gestures on or off | Ctrl+Alt+G |
| Invisible household | Ctrl+Alt+H |
| Light: on or off | Ctrl+Alt+L |
| Light: hang or take | Ctrl+Alt+P |
| Light: next look | Ctrl+Alt+N |
| Band: record or finish a layer | Ctrl+Alt+R |
| Band: remove the last layer | Ctrl+Alt+Z |
| Band: remove all layers | Ctrl+Alt+X |
| Motion echo | Ctrl+Alt+E |

## Gestures

Hold a gesture for half a second. To use it again, lower your hand first.

| Show | What happens |
|---|---|
| ✌ Two fingers (V) | Ash |
| 🤟 Index, little finger and thumb | Vortex |
| ✌✌ V with both hands | Teleport |
| ✊ → ✋ Fist, then open palm | Flame |
| ☝ Index finger up, 0.7 seconds | Light on or off |
| 👍 Thumb up | Hang the light or take it back |
| ✊✊ Two fists, 0.6 seconds | Record a band layer |

The same gesture hides you and brings you back. To change the combinations or record your own gesture, open **Settings → Gestures**. While that page is open, gestures are only tested.

If one combination is the beginning of another, the shorter one fires 1.5 seconds later, because the app waits for the continuation.

## Sound

Every effect has a sound that only you hear by default. A virtual camera carries video only, so to let the call hear the sounds and the band you need a virtual audio cable:

1. Install [VB-CABLE](https://vb-audio.com/Cable/) and restart the computer. It is free for personal use. Professional and company use needs a [paid licence](https://vb-audio.com/Services/licensing.htm).
2. In Windows sound settings, make sure that your usual headphones and microphone are still the default devices.
3. Open the list of microphones:

   ```powershell
   control.exe "mmsys.cpl,,1"
   ```

4. Double-click your microphone, open the **Listen** tab, tick **Listen to this device**, choose **CABLE Input** as the playback device and click **Apply**. Windows now sends your voice to the cable.
5. Restart VanishCam. After the room is captured, it says "Everyone on the call hears the effect".
6. In the call choose **CABLE Output** as the microphone. Keep your usual speakers.

Lower the noise suppression in the call, otherwise it treats the effects as noise:

- **Zoom:** Settings → Audio → Original sound for musicians, then turn it on during the call.
- **Google Meet:** Settings → Audio → turn off noise cancellation.
- **Microsoft Teams:** Settings → Devices → Noise suppression → Off.
- **Discord:** User Settings → Voice & Video → Noise Suppression → None.

To undo all this, choose your usual microphone in the call and untick **Listen to this device**.

For the band, wear headphones. Otherwise the microphone also records the loops.

## Settings

Settings are saved automatically. Most of them apply at once. Resolution, frame rate, camera access, the mask model and the particle multiplier apply after a restart, and the app offers a button for it.

**Presets** switch many settings together: Workday, Dark evening, Stream, Concert, Dance, Noir and Clean video. You can save your own.

| What | Where |
|---|---|
| Settings, gestures, known faces, your effects, lights and presets | `%APPDATA%\VanishCam` |
| Downloaded models, generated sounds, the log | `%LOCALAPPDATA%\VanishCam` |

Every effect or light of your own is a separate `.json` file. To share one, send the file. To add one, put it into the `effects` or `lights` folder and restart the app.

## Troubleshooting

- **The camera gives no picture.** Another program is using it, or access is off in Windows Settings → Privacy & security → Camera. If neither is the case, change **Settings → System → Camera access**.
- **The virtual camera is busy.** Stop the virtual camera in OBS or close OBS. Check that a second copy of VanishCam is not running.
- **The call shows the OBS placeholder.** VanishCam is not running.
- **A gesture does not fire, or fires by accident.** Open **Settings → Gestures**: the name and the score are shown under the video. Set **Confidence threshold** a little lower than the score you see. Turn off the combination that gets in the way or make its hold time longer.
- **The outline of the person is rough.** Add light. You can also try **Settings → System → Mask model → Accurate**: the outline is cleaner, but your video updates about 15 times a second during an effect.
- **The animation stutters.** Lower **Particle multiplier**, **Light accuracy** or the resolution.
- **A stranger is visible at the edges.** Raise **Margin around others** and **Time margin**. Capture the room again when nobody is in it.
- **"DLL load failed".** Install [Microsoft Visual C++ Redistributable x64](https://aka.ms/vs/17/release/vc_redist.x64.exe).
- **Something else.** Open the log: **Settings → Language and look → Log**.

## Known limitations

- The app runs on Windows only and sends video only to OBS Virtual Camera.
- The camera must stand still, and the room has to be captured at every start.
- Big changes of light after the capture leave traces of the outline until you capture the room again.
- In the household mode, single pixels can show at the thin border between you and a person right behind you. Do not rely on this mode where a mistake would have serious consequences: turn the camera off.
- The virtual camera has no sound. The call hears the effects only through a virtual audio cable.
- Some lights and effects flash. Flashes of the lamps are limited to three a second, but take care if anyone on the call is sensitive to flashing light.
- There is no ready-made installer: the app runs from Python.

## Privacy

This section was checked against the code.

- **Video is processed on your computer.** Frames and the captured room stay in memory and are not written to disk. The only exception is the `--save` option for developers.
- **The processed video goes to one place:** OBS Virtual Camera. What happens next is up to the call app you use.
- **The network is used only to download models.** On the first start about 9 MB come from Google's servers. When you first turn on the light or household mode, up to 50 MB come from Hugging Face and up to 39 MB from GitHub. The accurate mask model is another 16 MB from Google. The checksum of every file is verified.
- **Known faces** are saved in `faces.json` as sets of numbers, without photos. This is still biometric data. Add only people who agree, and remove them in the settings when it is no longer needed.
- **Your own gestures** are saved in `profile.json` as coordinates of 21 points of the hand, without pictures.
- **The microphone** is turned on only to record a band layer and for a light that pulses to your voice. The recordings stay in memory and are gone when you quit.
- **The log** holds the names of the camera, the microphone and the graphics card, the messages of the app with the names you gave to things, and the details of errors, which can include file paths. It is not sent anywhere. Look through it before you attach it to a public issue.
- **No usage statistics.** The app has none of its own. Telemetry of `onnxruntime` is turned off in the code. `mediapipe` is fixed at 0.10.33, because the later releases that were checked (0.10.35, 1.0.0, 1.0.1 and 1.5.0) send usage metrics to Google.

## Update and removal

To update, get the new code and repeat the `pip install` command from step 4.

To remove the app, turn off **Settings → Language and look → Start with Windows**, quit the app and delete its folder, `%APPDATA%\VanishCam` and `%LOCALAPPDATA%\VanishCam`.

## Development

Install the tools into the same environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev]"
```

```powershell
.\.venv\Scripts\python.exe -m pytest
```

```powershell
.\.venv\Scripts\ruff.exe check .
```

The tests need no camera, microphone or network. They cover the logic, the settings files, the translations and the window.

To run the whole app without a webcam, hands or OBS, give it a video. The room must be empty for the first 8 seconds, so that the app can capture it. The numbers before the gestures are seconds after the start.

```powershell
.\.venv\Scripts\python.exe -m vanishcam --video me.mp4 --gestures "15:Victory 22:Victory" --no-obs --save call.mp4 --seconds 30
```

Without `--gestures` the app recognises the hands in the video. `--save` writes what the call would see to a file. It is the only case when the app writes video to the disk.

| Folder | Contents |
|---|---|
| `vanishcam` | video, effects, gestures, sound |
| `vanishcam/gui` | the window, the tray icon, fonts |
| `vanishcam/locales` | all texts of the interface: `en.json` and `uk.json` |
| `tests` | tests |
| `docs/images` | pictures for this page |

Texts for people are only in `locales`. A test checks that both files have the same keys and variables. A text that is missing in the chosen language is shown in English.

## Licence

The code of VanishCam is under the [MIT licence](LICENSE): you may use, change and share it, also commercially, as long as you keep the copyright notice.

The libraries, the models and the font have their own licences and limits. One of the libraries, `pyvirtualcam`, is under the GPL, which matters if you distribute the app together with its libraries. See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
