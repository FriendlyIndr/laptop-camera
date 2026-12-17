# Laptop Camera — LAN WebRTC

Stream a laptop's webcam to a phone browser over the same local Wi-Fi network.
The video is sent using WebRTC; FastAPI is used for signaling. No cloud account
or public streaming service is required.

## Requirements

- Python 3.10–3.12 recommended
- A working webcam
- Laptop and phone connected to the same Wi-Fi network

## How It Works

This application uses WebRTC to stream live webcam footage from a laptop to a browser over a local network.

It consists of three major components:

- **FastAPI:** Handles HTTP requests and WebSocket-based signaling.
- **OpenCV:** Captures video frames from the laptop's webcam.
- **aiortc:** Implements the WebRTC peer connection and transmits video frames.

### Architecture

The application uses a signaling server to establish a peer-to-peer WebRTC connection between the browser and the Python backend.

The signaling server helps exchange connection information, but it does not carry the actual video stream.

### Connection Flow

1. **Client Initialization:** The browser establishes a WebSocket connection with the FastAPI backend.

2. **Offer Creation:** The browser creates a WebRTC offer with a receive-only video transceiver and gathers ICE candidates.

3. **Offer Exchange:** The browser sends its SDP offer to the backend through the WebSocket connection.

4. **Camera Initialization:** The backend initializes the laptop webcam using OpenCV and wraps it in a custom `VideoStreamTrack`.

5. **Answer Creation:** The backend sets the remote description, attaches the webcam track, generates an SDP answer, and returns it to the browser.

6. **Connection Establishment:** Both peers use ICE to establish network connectivity, followed by a DTLS handshake to establish secure media transport.

7. **Video Transmission:** OpenCV captures webcam frames, which are converted into PyAV video frames and transmitted through aiortc.

8. **Browser Playback:** The browser receives the remote video track and renders it using an HTML `<video>` element.

### Video Processing Pipeline

The video transmission pipeline looks like this:

`Laptop Webcam → OpenCV → PyAV VideoFrame → aiortc → WebRTC → Browser`

### Network Architecture

- WebSocket is used for signaling.
- WebRTC handles real-time media transmission.
- STUN assists with discovering network connectivity candidates.
- Video is transmitted directly between the laptop and browser when a peer-to-peer connection can be established.

The application is designed for local network usage and does not require a cloud streaming service.

## Setup (Ubuntu)

```bash
sudo apt update
sudo apt install -y python3-venv python3-dev build-essential libavcodec-dev libavformat-dev libavdevice-dev libavutil-dev libswscale-dev libswresample-dev
```

From the project directory:

```bash
# Ubuntu specific pyenv version setup
pyenv local 3.12
$(pyenv which python) -m venv .venv

source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set a private PIN. Load it before starting the app:

```bash
set -a
source .env
set +a
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

If you prefer not to use a PIN, leave `CAMERA_PIN` empty. Do not expose this
server to the public internet.

## Connect from your phone

1. Find the laptop's LAN IPv4 address:

   ```bash
   hostname -I
   ```

2. On the phone, while connected to the same Wi-Fi, open:

   `http://LAPTOP_IP:8000`

   Example: `http://192.168.1.20:8000`

3. Enter the PIN if configured, then tap **Connect to webcam**.
4. Allow the laptop's firewall to accept TCP port 8000 on the private LAN if
   prompted. WebRTC media uses local UDP ports negotiated dynamically; if the
   firewall blocks UDP, allow local-network UDP traffic for this app.

## Configuration

| Variable | Default | Meaning |
|---|---:|---|
| `CAMERA_PIN` | empty | Optional PIN required to start a stream |
| `CAMERA_INDEX` | `0` | OpenCV camera index; try `1` if needed |
| `VIDEO_WIDTH` | `1280` | Requested capture width |
| `VIDEO_HEIGHT` | `720` | Requested capture height |
| `VIDEO_FPS` | `20` | Requested capture FPS (max 30) |

## Troubleshooting

- **Camera won't open:** close Zoom/Meet/other camera apps; check OS camera
  permissions; try `CAMERA_INDEX=1`.
- **Phone cannot open the page:** verify both devices are on the same Wi-Fi,
  use the laptop's LAN IP (not `127.0.0.1`), and check the laptop firewall.
- **Page opens but video does not connect:** WebRTC needs local UDP connectivity.
  Some guest Wi-Fi networks isolate devices or block peer-to-peer traffic.
- **Poor performance:** lower resolution to 640x480 and FPS to 15.

## Security notes

This starter app is intended for a trusted home LAN. HTTP and the optional PIN
are not encrypted in transit. Anyone on the same network who knows the page
address and PIN may be able to view the camera. Do not port-forward it or expose
it directly to the internet. Add HTTPS and stronger authentication before using
it on untrusted networks.

## Project layout

```text
app/
  main.py
  static/
    index.html
    style.css
    app.js
requirements.txt
.env.example
```
