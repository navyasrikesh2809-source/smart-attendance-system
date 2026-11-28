import { Camera, Check, CircleStop } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { apiRequest } from "../api/client";

interface WebcamEnrollmentProps {
  personId: string;
}

export default function WebcamEnrollment({ personId }: WebcamEnrollmentProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [samples, setSamples] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);

  async function startCamera() {
    try {
      streamRef.current = await navigator.mediaDevices.getUserMedia({ video: true });
      if (videoRef.current) videoRef.current.srcObject = streamRef.current;
      setMessage("Camera ready. Capture 5–10 clear, varied samples.");
    } catch {
      setMessage("Camera access was denied or is unavailable.");
    }
  }

  function stopCamera() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
  }

  function captureSample() {
    const video = videoRef.current;
    if (!video || video.videoWidth === 0) {
      setMessage("Start the camera before capturing a sample.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d")?.drawImage(video, 0, 0);
    setSamples((current) => [...current, canvas.toDataURL("image/jpeg", 0.82)]);
  }

  async function submitSamples() {
    if (samples.length < 5 || samples.length > 10) {
      setMessage("Capture between 5 and 10 samples before enrollment.");
      return;
    }
    setBusy(true);
    try {
      const result = await apiRequest<{ stored_samples: number }>(
        `/people/${personId}/enroll`,
        { method: "POST", body: JSON.stringify({ samples }) },
      );
      setMessage(`${result.stored_samples} encrypted embeddings saved. Raw-image retention follows the administrator opt-in.`);
      setSamples([]);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Enrollment failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
      <div className="overflow-hidden rounded-xl bg-slate-950">
        <video ref={videoRef} autoPlay playsInline muted className="aspect-video w-full object-cover" />
      </div>
      <div className="flex flex-col justify-center">
        <p className="text-sm text-muted">Samples captured: <strong className="text-ink">{samples.length}/10</strong></p>
        <div className="mt-4 flex flex-wrap gap-2">
          <button onClick={() => void startCamera()} className="button-secondary"><Camera size={16} />Start camera</button>
          <button onClick={captureSample} className="button-secondary"><Check size={16} />Capture sample</button>
          <button onClick={stopCamera} className="button-secondary"><CircleStop size={16} />Stop</button>
          <button disabled={busy} onClick={() => void submitSamples()} className="button-primary">Encrypt and enroll</button>
        </div>
        {message && <p className="mt-4 text-sm text-muted">{message}</p>}
        <p className="mt-4 text-xs leading-5 text-muted">Use a single face, steady lighting, and slight head variations. Images are sent only for in-memory processing and are not retained by default.</p>
      </div>
    </div>
  );
}
