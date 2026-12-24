<div align="center">

<img src="docs/images/icon.png" width="96" alt="">

# VanishCam

**Show a V sign. Crumble into ash. Leave an empty room in the call.**

A vanishing effect for your webcam in Zoom, Google Meet, Microsoft Teams and Discord.

[![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-22392E?style=flat-square)](#requirements)
[![Download](https://img.shields.io/badge/Download-for_Windows-22392E?style=flat-square)](https://github.com/whosm1ke/vanishcam/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-8A5E0C?style=flat-square)](LICENSE)

**English** · [Українська](README.uk.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/vanishing.jpg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/demo-dark.webp">
  <img src="docs/images/demo.webp" width="860" alt="The VanishCam window: a person with a V sign crumbles into ash, the call sees an empty room, then the person comes back">
</picture>

<sub>This is the real app at work. The person and the room are computer-drawn and stand in for a webcam.</sub>

[Quick start](#quick-start) · [Effects](#seven-ways-to-vanish) · [Modes](#more-than-vanishing) · [Gestures](#gestures-and-hotkeys) · [Privacy](#privacy) · [Help](#troubleshooting)

</div>

---

VanishCam sits between your webcam and the call. It captures your empty room once, watches for your gesture and replaces you with that room, live and with an effect. The next gesture brings you back.

- **Works in any call app.** You just choose another camera: *OBS Virtual Camera*.
- **Stays on your computer.** Video is processed locally and is never uploaded or saved.
- **Fails safely.** If something breaks while you are hidden, the call sees the empty room and not you.

## Seven ways to vanish

<table>
  <tr>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-ash.jpg"><img src="docs/images/effect-ash.webp" width="200" alt=""></picture><br><b>Ash</b></td>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-fire.jpg"><img src="docs/images/effect-fire.webp" width="200" alt=""></picture><br><b>Flame</b></td>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-beam.jpg"><img src="docs/images/effect-beam.webp" width="200" alt=""></picture><br><b>Teleport</b></td>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-vortex.jpg"><img src="docs/images/effect-vortex.webp" width="200" alt=""></picture><br><b>Vortex</b></td>
  </tr>
  <tr>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-pixels.jpg"><img src="docs/images/effect-pixels.webp" width="200" alt=""></picture><br><b>Pixels</b></td>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-glitch.jpg"><img src="docs/images/effect-glitch.webp" width="200" alt=""></picture><br><b>Glitch</b></td>
    <td align="center"><picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/images/effect-ice.jpg"><img src="docs/images/effect-ice.webp" width="200" alt=""></picture><br><b>Ice</b></td>
    <td align="center"><img src="docs/images/effect-own.png" width="200" alt=""><br><b>Your own</b></td>
  </tr>
</table>

The wave can start right from your hand. Every effect comes with a sound. Move the sliders for time, particles, colours and motion, see the result on your live video and save it as an effect of your own.

## More than vanishing

### Invisible household

Everyone but you disappears, and the room stays as it is. You choose who stays in frame and draw zones that are always covered.

<table>
  <tr>
    <td align="center"><img src="docs/images/household-camera.jpg" width="410" alt="Two people in the room"><br><b>What the camera sees</b></td>
    <td align="center"><img src="docs/images/household-call.jpg" width="410" alt="Only the owner in the room"><br><b>What the call sees</b></td>
  </tr>
</table>

### Light in your palm

A light follows your hand, lights up your face and throws shadows on the wall. There are 14 ready looks, from soft studio light to a candle.

<table>
  <tr>
    <td align="center"><img src="docs/images/light-orb.jpg" width="200" alt=""><br><b>Ball in hand</b></td>
    <td align="center"><img src="docs/images/light-candle.jpg" width="200" alt=""><br><b>Candle</b></td>
    <td align="center"><img src="docs/images/light-neon.jpg" width="200" alt=""><br><b>Neon</b></td>
    <td align="center"><img src="docs/images/light-storm.jpg" width="200" alt=""><br><b>Lightning</b></td>
  </tr>
</table>

### One-man band and Motion echo

<table>
  <tr>
    <td align="center" valign="top" width="50%"><img src="docs/images/band.jpg" width="410" alt="Five copies of the same person"><br><b>One-man band.</b> Record yourself playing or singing, and your copies keep playing in a loop, in time.</td>
    <td align="center" valign="top" width="50%"><img src="docs/images/echo.jpg" width="410" alt="Coloured copies trail behind a moving person"><br><b>Motion echo.</b> Copies of you from a moment ago follow your movements.</td>
  </tr>
</table>

## How it works

<p align="center"><b>Your webcam</b> &nbsp;→&nbsp; <b>VanishCam</b> &nbsp;→&nbsp; <b>OBS Virtual Camera</b> &nbsp;→&nbsp; <b>Zoom, Meet, Teams, Discord</b></p>

Neural networks on your computer find your hands and your outline. The graphics card draws the effect. OBS itself stays closed: the app needs only its virtual camera.

## Quick start

1. Install [OBS Studio](https://obsproject.com). Open it once, click **Start Virtual Camera**, then stop it and close OBS. VanishCam needs only this virtual camera.
2. Download the installer, `VanishCam-…-setup.exe`, from the [latest release](https://github.com/whosm1ke/vanishcam/releases/latest) and run it. Administrator rights are not needed.
3. Open **VanishCam** from the Start menu.

The app takes you through three steps: choose the camera, check the virtual one, step out of frame while it captures the room. Then come back, show ✌ and see what the call sees.

> [!NOTE]
> The installer has no paid digital signature yet, so Windows may show "Windows protected your PC". Click **More info → Run anyway**. The installer is built from this code by [GitHub Actions](.github/workflows/release.yml), and its SHA-256 is next to it on the release page.

<details>
<summary><b>Run it from the code instead</b></summary>

<br>

You need Python 3.13. Download the code (**Code → Download ZIP** at the top of this page), unpack it and open PowerShell in that folder:

```powershell
py -3.13 -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -c constraints.txt .
```

```powershell
.\.venv\Scripts\vanishcam.exe
```

To check the setup without turning the webcam on, run `.\.venv\Scripts\python.exe -m vanishcam --check`.

</details>

### Choose the camera in the call

Start VanishCam first, then choose **OBS Virtual Camera**:

| App | Where |
|---|---|
| Zoom | Settings → Video → Camera |
| Google Meet | ⋮ → Settings → Video → Camera |
| Microsoft Teams | Settings → Devices → Camera |
| Discord | User Settings → Voice & Video → Camera |

> [!IMPORTANT]
> Turn off background blur and background replacement in these apps. They cut the person out themselves and would remove the particles that fly away from you.

If the camera is not in the list of Google Meet, restart the browser completely. The call may show you your own video mirrored, but the others see it the right way round.

### Requirements

- Windows 10 or 11, 64-bit
- [OBS Studio](https://obsproject.com), for its virtual camera
- A graphics card with OpenGL 3.3, an integrated one will do. DirectX 12 is needed for the detailed relief in the light and household modes. Without it the relief is simplified.
- About 310 MB on the disk, and up to 115 MB more for the models
- Internet access for the first start, to download the models

## Gestures and hotkeys

Hold a gesture for half a second. The same gesture hides you and brings you back. At first only ✌ is on, so that ordinary hand movements do nothing. Turn the others on when you need them: **Settings → Gestures**.

| Show | What happens |
|---|---|
| ✌ Two fingers (V) | Vanish the way chosen in the main window |
| 🤟 Index, little finger and thumb | Vortex |
| ✌✌ V with both hands | Teleport |
| ✊ → ✋ Fist, then open palm | Flame |
| ☝ Index finger up, 0.7 seconds | Light on or off |
| 👍 Thumb up | Leave the light in the air or take it back |
| ✊✊ Two fists, 0.6 seconds | Record a copy for the band |

There you can also change every gesture, build sequences of up to four and teach the app one of your own.

<details>
<summary><b>All hotkeys</b></summary>

<br>

They work in any program. Change the letters in **Settings → Hotkeys**.

| Action | Keys |
|---|---|
| Vanish or reappear | Ctrl+Alt+V |
| Capture the empty room | Ctrl+Alt+B |
| Gestures on or off | Ctrl+Alt+G |
| Invisible household | Ctrl+Alt+H |
| Light: on or off | Ctrl+Alt+L |
| Light: leave in the air or take in hand | Ctrl+Alt+P |
| Light: next look | Ctrl+Alt+N |
| Band: start or finish recording a copy | Ctrl+Alt+R |
| Band: remove the last copy | Ctrl+Alt+Z |
| Band: remove all copies | Ctrl+Alt+X |
| Motion echo | Ctrl+Alt+E |

To use a gesture again, lower your hand first. If a gesture is the beginning of a sequence, it fires 1.5 seconds later, because the app waits for the continuation.

</details>

## Privacy

Checked against the code:

- **Video is processed on your computer.** Frames and the captured room stay in memory and are not written to disk. The only exception is the `--save` option for developers.
- **The processed video goes to one place:** OBS Virtual Camera. What happens next is up to the call app.
- **The network is used only to download models,** and the checksum of every file is verified.
- **No usage statistics,** neither from the app nor from the libraries it uses.

<details>
<summary><b>What exactly is downloaded and stored</b></summary>

<br>

- **Downloads.** On the first start about 9 MB come from Google's servers. When you first turn on the light or household mode, up to 50 MB come from Hugging Face and up to 39 MB from GitHub. The accurate outline is another 16 MB from Google.
- **Known faces** are saved in `faces.json` as sets of numbers, without photos. This is still biometric data. Add only people who agree, and remove them in the settings when it is no longer needed.
- **Your own gestures** are saved in `profile.json` as coordinates of 21 points of the hand, without pictures.
- **The microphone** is turned on only to record a copy for the band and for a light that pulses to your voice. The recordings stay in memory and are gone when you quit.
- **The log** holds the names of the camera, the microphone and the graphics card, the messages of the app with the names you gave to things, and the details of errors, which can include file paths. It is not sent anywhere. Look through it before you attach it to a public issue.
- **Telemetry of the libraries.** It is turned off in the code for `onnxruntime`. `mediapipe` is fixed at 0.10.33, because the later releases that were checked (0.10.35, 1.0.0, 1.0.1 and 1.5.0) send usage metrics to Google.

</details>

## Good to know

- The interface is in English and Ukrainian. Switch it on the first step, in **Settings → Language and look**, or in the tray menu. It changes at once.
- The close button hides the window in the tray, near the clock. To quit, use **Quit** in the tray menu.
- To choose another camera, click its name in the main window. A new camera needs a new picture of the room.
- The room is captured at every start, because its picture is kept only in memory. Do not move the camera afterwards. If the light changes a lot, press **Ctrl+Alt+B** and step out again.
- While you are hidden, a small indicator floats over the call. People you share your screen with do not see it (Windows 10 version 2004 and newer).

<details>
<summary><b>Let the call hear the effects and the band</b></summary>

<br>

Only you hear the sounds by default. A virtual camera carries video only, so the call needs a virtual audio cable:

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

To undo all this, choose your usual microphone in the call and untick **Listen to this device**. For the band, wear headphones. Otherwise the microphone also records the loops.

</details>

<details>
<summary><b>Settings, presets and files</b></summary>

<br>

Settings are saved automatically, and most of them apply at once. Resolution, frame rate, camera connection, outline accuracy and the number of particles apply after a restart, and the app offers a button for it.

**Presets** switch many settings together: Workday, Dark evening, Stream, Concert, Dance and Noir. **Everything off** brings back plain video. You can save your own.

| What | Where |
|---|---|
| Settings, gestures, known faces, your effects, lights and presets | `%APPDATA%\VanishCam` |
| Downloaded models, generated sounds, the log | `%LOCALAPPDATA%\VanishCam` |

Every effect or light of your own is a separate `.json` file. To share one, send the file. To add one, put it into the `effects` or `lights` folder and restart the app.

**To update,** quit the app and run the new installer. Your settings stay.

**To remove the app,** use **Windows Settings → Apps → Installed apps**. It asks whether to delete your settings, gestures and known faces too.

</details>

## Troubleshooting

| What you see | What to do |
|---|---|
| **The camera gives no picture** | Close the other program that uses it. Check Windows Settings → Privacy & security → Camera. If that does not help, change **Settings → System → Camera connection**. |
| **The virtual camera is busy** | Stop the virtual camera in OBS or close OBS. Check that a second copy of VanishCam is not running. |
| **The call shows the OBS placeholder** | VanishCam is not running. Start it. |
| **A gesture does not fire, or fires by accident** | Open **Settings → Gestures**: the name and the score are under the video. Set **How clear a gesture must be** a little lower than the score you see, or turn off the gesture that gets in the way. |
| **The outline is rough** | Add light. You can also try **Settings → System → Outline accuracy → High**: the outline is cleaner, but your video updates about 15 times a second during an effect. |
| **The animation stutters** | Lower **Number of particles**, **Light accuracy** or the resolution. |
| **A stranger is visible at the edges** | Raise **Margin around others** and **Video delay to hide people in advance**. Capture the room again when nobody is in it. |
| **"DLL load failed"** | Install [Microsoft Visual C++ Redistributable x64](https://aka.ms/vs/17/release/vc_redist.x64.exe). |
| **Something else** | Open the log: **Settings → Language and look → Log**. |

### Known limitations

- The app runs on Windows only and sends video only to OBS Virtual Camera.
- The camera must stand still. Big changes of light leave traces of the outline until you capture the room again.
- In the household mode, traces can show at the border between you and a person right behind you. Do not rely on this mode where a mistake would have serious consequences: turn the camera off.
- Some lights and effects flash. Flashes of the lamps are limited to three a second, but take care if anyone on the call is sensitive to flashing light.

## Development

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

<details>
<summary><b>Run the whole app without a webcam, hands or OBS</b></summary>

<br>

Give it a video. The room must be empty for the first 8 seconds, so that the app can capture it. The numbers before the gestures are seconds after the start.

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

To build the app and its installer, see the commands at the top of [packaging/build.py](packaging/build.py). A tag like `v1.0.1` builds and publishes a release by itself.

Texts for people are only in `locales`. A test checks that both files have the same keys and variables. A text that is missing in the chosen language is shown in English.

</details>

## Licence

The code is under the [MIT licence](LICENSE): use, change and share it, also commercially, as long as you keep the copyright notice.

The libraries, the models and the font have their own licences: [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). The installed app carries them in its `licences` folder. What is new: [CHANGELOG.md](CHANGELOG.md).
