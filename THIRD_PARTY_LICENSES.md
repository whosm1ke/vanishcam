# Third-party licences

The code of VanishCam itself is under the [MIT licence](LICENSE). This page lists what it uses, under which licences, and what they limit. Checked on 24 December 2026 against the installed packages and the pages of the projects. This is a summary, not legal advice.

The repository contains only one third-party component: the Geologica font. The installer also contains Python and the libraries below, each with its licence in the `licences` folder of the app. Models are downloaded by the app, OBS Studio and VB-CABLE are installed by you.

## Libraries

| Component | Version | Licence |
|---|---|---|
| [PySide6-Essentials, shiboken6](https://pypi.org/project/PySide6-Essentials/6.12.1/) | 6.12.1 | LGPL-3.0, GPL-2.0, GPL-3.0 or commercial |
| [mediapipe](https://github.com/google/mediapipe) | 0.10.33 | Apache-2.0 |
| [opencv-contrib-python, opencv-python](https://github.com/opencv/opencv-python) | 5.1.0.95 | Apache-2.0, packaging scripts MIT. The pip package includes FFmpeg under LGPL-2.1, the installer does not |
| [onnxruntime-directml](https://pypi.org/project/onnxruntime-directml/1.24.4/) | 1.24.4 | MIT. Includes `DirectML.dll` under [Microsoft's own terms](https://www.nuget.org/packages/Microsoft.AI.DirectML/1.15.4/License) |
| [numpy](https://github.com/numpy/numpy) | 2.5.5 | BSD-3-Clause and other permissive licences |
| [moderngl](https://github.com/moderngl/moderngl), [glcontext](https://github.com/moderngl/glcontext) | 5.13.0, 3.3.0 | MIT |
| [sounddevice](https://github.com/spatialaudio/python-sounddevice) with PortAudio | 0.5.6 | MIT |
| [pillow](https://github.com/python-pillow/Pillow) | 13.0.0 | MIT-CMU |
| [cv2-enumerate-cameras](https://github.com/lukehugh/cv2_enumerate_cameras) | 1.4.0 | MIT |

The packages these libraries bring along have permissive licences: Apache-2.0, BSD, MIT, MIT-0 and the licence of matplotlib.

## Models

| Model | Licence | Used for |
|---|---|---|
| [MediaPipe Gesture Recognizer](https://huggingface.co/litert-community/MediaPipe-GestureRecognizer) | Apache-2.0 | gestures |
| [MediaPipe Selfie Segmentation](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20MediaPipe%20Selfie%20Segmentation.pdf) | Apache-2.0 | the fast mask |
| [MediaPipe Multiclass Segmentation](https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Multiclass%20Segmentation.pdf) | Apache-2.0 | the accurate mask |
| [Depth Anything V2 Small](https://huggingface.co/depth-anything/Depth-Anything-V2-Small), ONNX version by [onnx-community](https://huggingface.co/onnx-community/depth-anything-v2-small) | Apache-2.0 | relief for the light and household modes |
| [YuNet](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | MIT | finding faces |
| [SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) | Apache-2.0 | known faces |

Google's descriptions of the MediaPipe models say that they are not meant for surveillance, for identifying people or for decisions on which someone's life depends. The larger versions of Depth Anything V2 forbid commercial use, so do not replace the Small one with them.

## Font

[Geologica](https://github.com/googlefonts/geologica), copyright 2020 The Geologica Project Authors, SIL Open Font License 1.1. The three files in `vanishcam/gui/fonts` are fixed weights made from the variable font. The licence text is next to them in `OFL.txt`. The font stays under this licence whatever licence the rest of the project has, and it may not be sold on its own.

## Icons, pictures and sounds

The app icon and all other icons are drawn in `vanishcam/gui/icons.py`. The person and the room in the pictures are computer-drawn for this project. Effect sounds are synthesised by the app.

## Programs you install yourself

- [OBS Studio](https://github.com/obsproject/obs-studio): GPL v2 or later.
- [VB-CABLE](https://vb-audio.com/Services/licensing.htm), optional: donationware. Professional and company use needs a paid licence.

## What this means

- **No library puts the app under the GPL.** NumPy contains parts of the GCC runtime, which is under GPL v3 with an exception that allows any use. The app sends its picture to OBS Virtual Camera with its own code, `vanishcam/obs.py`. OBS Studio is a separate program that you install yourself.
- **Qt is under the LGPL v3.** The installed app keeps Qt unchanged in separate files, so you can replace them, and carries the texts of the licences and the addresses of the source code.
- **`DirectML.dll`** may be distributed as a part of apps for Windows. Its terms are in the `licences` folder.
- **If you distribute your own build,** keep the `licences` folder in it.

The installer is made with [PyInstaller](https://pyinstaller.org), whose licence allows any use of the programs it makes, and with [Inno Setup](https://jrsoftware.org/isinfo.php).
