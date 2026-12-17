const video = document.getElementById("video");
const statusText = document.getElementById("status");
const statusDot = document.getElementById("status-dot");
const placeholder = document.getElementById("placeholder");
const connectButton = document.getElementById("connect");
const disconnectButton = document.getElementById("disconnect");
const pinInput = document.getElementById("pin");

let pc = null;
let socket = null;

function setStatus(message, live = false) {
  statusText.textContent = message;
  statusDot.classList.toggle("live", live);
}

function waitForIceGathering(peer) {
  if (peer.iceGatheringState === "complete") return Promise.resolve();
  return new Promise(resolve => {
    const check = () => {
      if (peer.iceGatheringState === "complete") {
        peer.removeEventListener("icegatheringstatechange", check);
        resolve();
      }
    };
    peer.addEventListener("icegatheringstatechange", check);
  });
}

async function connect() {
  connectButton.disabled = true;
  setStatus("Connecting…");
  try {
    const pin = encodeURIComponent(pinInput.value.trim());
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(`${protocol}//${location.host}/ws?pin=${pin}`);

    await new Promise((resolve, reject) => {
      socket.onopen = resolve;
      socket.onerror = () => reject(new Error("Could not connect to the laptop."));
      socket.onclose = event => {
        if (event.code === 1008) reject(new Error("Incorrect PIN."));
      };
    });

    pc = new RTCPeerConnection({
        iceServers: [
            {
                urls: "stun:stun.l.google.com:19302"
            }
        ]
    });

    pc.addTransceiver("video", { direction: "recvonly" });

    pc.ontrack = event => {
      video.srcObject = event.streams[0];
      placeholder.hidden = true;
      setStatus("Live — receiving webcam video", true);
    };

    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "connected") setStatus("Connected", true);
      if (["failed", "disconnected", "closed"].includes(pc.connectionState)) {
        setStatus("Connection " + pc.connectionState);
      }
    };

    const offer = await pc.createOffer();
    await pc.setLocalDescription(offer);
    await waitForIceGathering(pc);

    socket.onmessage = async event => {
      const data = JSON.parse(event.data);
      if (data.error) {
        setStatus(data.error);
        disconnect();
        return;
      }
      if (data.type === "answer") {
        await pc.setRemoteDescription(data);
      }
    };
    socket.send(JSON.stringify({
      type: pc.localDescription.type,
      sdp: pc.localDescription.sdp
    }));

    disconnectButton.disabled = false;
    setStatus("Negotiating connection…");
  } catch (error) {
    setStatus(error.message || "Could not connect.");
    disconnect();
  }
}

function disconnect() {
  if (pc) {
    pc.close();
    pc = null;
  }
  if (socket) {
    socket.onclose = null;
    socket.close();
    socket = null;
  }
  video.srcObject = null;
  placeholder.hidden = false;
  connectButton.disabled = false;
  disconnectButton.disabled = true;
  if (statusText.textContent.startsWith("Live") || statusText.textContent === "Connected") {
    setStatus("Disconnected");
  }
}

connectButton.addEventListener("click", connect);
disconnectButton.addEventListener("click", disconnect);
window.addEventListener("beforeunload", disconnect);
