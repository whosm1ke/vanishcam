"""Default values. The person changes them in the app; those changes live in config.json and win over these."""

# ── Graphics card ─────────────────────────────────────────────────────────────
PARTICLE_SCALE = 1.0             # multiplies the particle count of every effect; 0.3 for a weak graphics card

# ── Gestures ──────────────────────────────────────────────────────────────────
GESTURE_ON_AT_START = True
GESTURE_MIN_SCORE = 0.40         # lower triggers more easily, higher triggers less by accident
GESTURE_HOLD_SECONDS = 0.5       # how long to hold a gesture; each combination can have its own time
SEQUENCE_GAP_SECONDS = 1.5       # the longest pause between gestures of one sequence
OWN_POSE_TOLERANCE = 1.0         # for recorded gestures: 1.3 is more forgiving, 0.8 is stricter
GESTURE_COOLDOWN_SECONDS = 1.5   # pause between triggers
GESTURE_CHECKS_PER_SECOND = 10   # more reacts faster and loads the computer more

# ── Effect sounds ─────────────────────────────────────────────────────────────
SOUND_ON = True
SOUND_VOLUME = 0.5               # for you, 0 to 1
CALL_SOUND_DEVICE = "CABLE Input"  # the virtual cable that carries the sound into the call; "" keeps it out
CALL_SOUND_VOLUME = 0.4          # for the call, 0 to 1

# ── The person's mask ─────────────────────────────────────────────────────────
SEGMENTATION_MODEL = "fast"      # "fast" (~3 ms per frame) or "accurate" (a cleaner silhouette, ~70 ms)
MASK_SMOOTHING = 0.5             # between frames: 0 is off, 0.9 is very slow to follow
MASK_GROW = 0.035                # margin around the silhouette while vanishing, share of the frame height

# ── Capturing the room ────────────────────────────────────────────────────────
COUNTDOWN_SECONDS = 5            # time to step out of frame
BACKGROUND_FRAMES = 25           # the median is taken over this many frames
BACKGROUND_BEEP = True           # a short beep when the person can come back

# ── Hotkeys: Ctrl+Alt+<letter> ────────────────────────────────────────────────
HOTKEY_TOGGLE = "V"
HOTKEY_BACKGROUND = "B"
HOTKEY_GESTURE = "G"
HOTKEY_GUARD = "H"
HOTKEY_LIGHT = "L"
HOTKEY_PIN = "P"
HOTKEY_NEXT = "N"
HOTKEY_RECORD = "R"
HOTKEY_UNDO = "Z"
HOTKEY_CLEAR = "X"
HOTKEY_ECHO = "E"

# ── Video ─────────────────────────────────────────────────────────────────────
WIDTH, HEIGHT, FPS = 1280, 720, 30
CAMERA_API = "dshow"             # "dshow" or "msmf": try the other one if the camera does not open

# Cameras with these words in the name are virtual and are never offered as the input.
VIRTUAL_CAMERA_WORDS = (
    "virtual", "obs-camera", "obs camera", "vcam", "snap camera", "manycam", "xsplit", "splitcam",
    "nvidia broadcast", "mmhmm", "streamlabs", "logi capture", "unity video capture", "youcam",
    "e2esoft", "prism live",
)
