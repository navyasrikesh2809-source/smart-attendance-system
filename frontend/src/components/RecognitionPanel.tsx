import { useEffect, useRef, useState } from "react";
import { Camera, CircleStop } from "lucide-react";
import { getToken, type ClassSession } from "../api/client";
import Panel from "./Panel";

interface RecognitionPanelProps {
  sessions: ClassSession[];
}

export default function RecognitionPanel({ sessions }: RecognitionPanelProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<number | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [status, setStatus] = useState("Choose a session to begin.");
  const [running, setRunning] = useState(false);

  useEffect(() => () => stopRecognition(), []);

  async function startRecognition() {
    const token = getToken();
    if (!token || !sessionId) {
      setStatus("Sign in and select a class session first.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640 } });
      streamRef.current = stream;
      if (videoRef.current) videoRef.current.srcObject = stream;
      const socketProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const apiHost = new URL(import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1").host;
      const socket = new WebSocket(`${socketProtocol}//${apiHost}/api/v1/ws/recognize`);
      socketRef.current = socket;
      socket.onopen = () => {
        socket.send(JSON.stringify({ token, session_id: sessionId }));
        setRunning(true);
        setStatus("Connecting to the recognition service…");
      };
      socket.onmessage = (event) => {
        const message = JSON.parse(event.data) as Record<string, unknown>;
        if (message.type === "challenge") {
          setStatus(`Liveness challenge: ${String(message.challenge).replace(/_/g, " ")}.`);
        } else if (message.type === "attendance") {
          setStatus(`${String(message.name)} marked ${String(message.status)}.`);
        } else if (message.type === "recognition") {
          setStatus("Face not recognized. Please center your face.");
        } else if (message.type === "liveness") {
          const challenge = message.challenge
            ? String(message.challenge).replace(/_/g, " ")
            : "current challenge";
          setStatus(`Complete the ${challenge} liveness challenge.`);
        } else if (message.type === "error") {
          setStatus(String(message.detail));
        }
      };
      socket.onclose = () => {
        setRunning(false);
        setStatus("Recognition connection closed.");
      };
      socket.onerror = () => setStatus("Could not connect to recognition service.");
      timerRef.current = window.setInterval(() => sendFrame(socket), 200);
    } catch {
      setStatus("Camera access was denied or is unavailable.");
    }
  }

  function sendFrame(socket: WebSocket) {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0 || socket.readyState !== WebSocket.OPEN) return;
    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = Math.round((video.videoHeight / video.videoWidth) * 640);
    canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);
    socket.send(JSON.stringify({ frame: canvas.toDataURL("image/jpeg", 0.7) }));
  }

  function stopRecognition() {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
    socketRef.current?.close();
    socketRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setRunning(false);
  }

  return (
    <Panel title="Live recognition" subtitle="Attendance is recorded only after the randomized liveness check.">
      <div className="grid gap-5 lg:grid-cols-[1.15fr_1fr]">
        <div className="overflow-hidden rounded-xl bg-slate-950">
          <video ref={videoRef} autoPlay playsInline muted className="aspect-video w-full object-cover" />
        </div>
        <div className="flex flex-col justify-center">
          <label className="text-sm font-medium text-ink" htmlFor="recognition-session">Class session</label>
          <select id="recognition-session" className="field mt-2" value={sessionId} onChange={(event) => setSessionId(event.target.value)}>
            <option value="">Select a session</option>
            {sessions.map((session) => <option value={session.id} key={session.id}>{session.course} · {session.group_name}</option>)}
          </select>
          <div className="mt-4 flex gap-2">
            <button disabled={running} onClick={() => void startRecognition()} className="button-primary"><Camera size={16} />Start</button>
            <button disabled={!running} onClick={stopRecognition} className="button-secondary"><CircleStop size={16} />Stop</button>
          </div>
          <p aria-live="polite" className="mt-4 rounded-lg bg-blue-50 p-3 text-sm text-blue-800">{status}</p>
          <p className="mt-3 text-xs leading-5 text-muted">Liveness checks reduce simple photo replay but are not a guarantee against sophisticated presentation attacks.</p>
        </div>
      </div>
    </Panel>
  );
}
