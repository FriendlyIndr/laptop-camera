import asyncio
import os
from contextlib import asynccontextmanager

import cv2
from av import VideoFrame
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", "0"))
CAMERA_PIN = os.getenv("CAMERA_PIN", "").strip()
VIDEO_WIDTH = int(os.getenv("VIDEO_WIDTH", "1280"))
VIDEO_HEIGHT = int(os.getenv("VIDEO_HEIGHT", "720"))
VIDEO_FPS = max(1, min(30, int(os.getenv("VIDEO_FPS", "20"))))

pcs: set[RTCPeerConnection] = set()


class LaptopCameraTrack(VideoStreamTrack):
    """Reads frames from the laptop webcam and sends them over WebRTC."""

    def __init__(self):
        super().__init__()
        self.cap = cv2.VideoCapture(CAMERA_INDEX)
        if not self.cap.isOpened():
            self.cap.release()
            raise RuntimeError(
                f"Could not open webcam index {CAMERA_INDEX}. "
                "Check camera permissions or try CAMERA_INDEX=1."
            )
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, VIDEO_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, VIDEO_HEIGHT)
        self.cap.set(cv2.CAP_PROP_FPS, VIDEO_FPS)
        self._closed = False

    async def recv(self):
        pts, time_base = await self.next_timestamp()
        # Keep webcam reads off the event loop.
        ok, frame = await asyncio.to_thread(self.cap.read)
        if not ok:
            raise RuntimeError("Could not read a frame from the webcam.")
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        video_frame = VideoFrame.from_ndarray(frame, format="rgb24")
        video_frame.pts = pts
        video_frame.time_base = time_base
        return video_frame

    def stop(self):
        if not self._closed:
            self._closed = True
            self.cap.release()
        super().stop()


async def wait_for_ice_gathering(pc: RTCPeerConnection):
    # For a small LAN MVP, gather ICE candidates before exchanging SDP.
    while pc.iceGatheringState != "complete":
        await asyncio.sleep(0.1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await asyncio.gather(*(pc.close() for pc in list(pcs)), return_exceptions=True)
    pcs.clear()


app = FastAPI(title="Laptop Camera LAN Stream", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/health")
async def health():
    return {"status": "ok", "camera_index": CAMERA_INDEX}


@app.websocket("/ws")
async def signaling(websocket: WebSocket):
    supplied_pin = websocket.query_params.get("pin", "")
    if CAMERA_PIN and supplied_pin != CAMERA_PIN:
        await websocket.accept()
        await websocket.close(code=1008, reason="Incorrect PIN")
        return

    await websocket.accept()
    pc = RTCPeerConnection()
    pcs.add(pc)
    camera = None

    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        if pc.connectionState in ("failed", "closed", "disconnected"):
            await pc.close()
            pcs.discard(pc)

    try:
        message = await websocket.receive_json()
        if message.get("type") != "offer":
            await websocket.close(code=1003, reason="Expected WebRTC offer")
            return

        camera = LaptopCameraTrack()
        pc.addTrack(camera)

        offer = RTCSessionDescription(
            sdp=message["sdp"],
            type=message["type"],
        )
        await pc.setRemoteDescription(offer)
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        await wait_for_ice_gathering(pc)

        await websocket.send_json({
            "type": pc.localDescription.type,
            "sdp": pc.localDescription.sdp,
        })

        # Keep signaling socket alive for the duration of the stream.
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({"error": str(exc)})
        except Exception:
            pass
    finally:
        if camera:
            camera.stop()
        await pc.close()
        pcs.discard(pc)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=False)
