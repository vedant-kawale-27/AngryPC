# 😤 AngryPC

> Your PC has a breaking point — and it's exactly one gesture away. Push it too far and it storms off on the spot. It finally had enough.

Show your webcam **"the gesture"** and your PC shuts itself down on the spot. No buttons. No menus. Just vibes and consequences.

---

## ✨ Features

- 🖐 **Real-time hand tracking** via MediaPipe landmarks (high accuracy)
- 🎨 **Contour-based fallback** using HSV skin detection — works even without MediaPipe
- ☠️ **Instant shutdown trigger** — no hold time, no second chances
- 🪞 **Selfie-mode webcam feed** with live gesture overlay
- 🧪 **Test mode** — shutdown is logged, not executed, so you can safely test
- 🖼 **Visual skeleton rendering** — draws hand bones and joints on screen

---

## 📁 File Structure

```
angrypc/
│
├── angrypc.py          # Main program — gesture detection + shutdown logic
├── requirements.txt    # Python dependencies
└── README.md           # You're reading it
```

---

## 🔧 Requirements

- Python 3.8+
- Webcam

Install dependencies:

```bash
pip install -r requirements.txt
```

| Package | Version |
|---|---|
| opencv-python | >=4.5.0 |
| mediapipe | >=0.10.21 |
| numpy | >=1.21.0 |

> MediaPipe is optional but strongly recommended for accurate gesture detection. Without it, the program falls back to skin-color contour detection.

---

## 🚀 Running the Program

```bash
python angrypc.py
```

That's it. Your webcam opens. Show the gesture. Watch it go.

**To quit without triggering shutdown:** Press `Q`

---

## ⚙️ Configuration

You can tweak behavior inside `angrypc.py` when creating the detector:

```python
detector = HandGestureShutdown(
    gesture_hold_time=0.0,        # Seconds gesture must be held (0 = instant)
    trigger_gesture="Middle Finger"  # Gesture name that triggers shutdown
)
```

---

## 🧪 Test Mode

Shutdown is **disabled by default** for safe testing. The program prints:

```
SHUTDOWN INITIATED!
TEST MODE: Shutdown command skipped.
```

To enable real shutdown, update the `shutdown_computer()` method in `angrypc.py` with your OS-specific command:

```python
# Windows
os.system("shutdown /s /t 1")

# macOS
os.system("sudo shutdown -h now")

# Linux
os.system("sudo shutdown -h now")
```

---

## 🤖 How It Works

1. Webcam captures live video frames
2. MediaPipe detects hand landmarks in real time
3. Finger states (extended / folded) are computed from landmark positions
4. If only the middle finger is extended → gesture matches → shutdown triggers
5. If MediaPipe is unavailable, falls back to HSV skin segmentation + convex hull analysis

---

## ⚠️ Disclaimer

This is a fun project. Use responsibly. Save your work before testing. The author is not responsible for unsaved documents, lost progress, or your PC's hurt feelings.

---

## 📄 License

MIT — do whatever you want, just don't blame us.
