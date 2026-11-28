# Architecture and privacy notes

```mermaid
flowchart LR
    Browser[React webcam and dashboard] -->|JWT REST / WebSocket| API[FastAPI]
    API --> Auth[JWT roles and rate limits]
    API --> Sessions[Session and attendance services]
    API --> Vision[InsightFace CPU]
    API --> Liveness[MediaPipe Face Mesh]
    Vision --> Crypto[Fernet encrypted embeddings]
    Crypto --> DB[(PostgreSQL / SQLite)]
    Sessions --> DB
    API --> Audit[Audit and retention cleanup]
    Audit --> DB
```

## Biometric data flow

Enrollment frames are accepted as short-lived request data, checked for one face,
minimum face size, exposure, and sharpness, then converted to feature vectors. Only
Fernet-encrypted vectors are written to `face_embeddings` by default. The webcam
recognition path likewise processes frames in memory and discards them. Raw image
retention can be explicitly enabled with `STORE_RAW_IMAGES=true`; retained images are
isolated per person and removed by biometric deletion and retention cleanup.

The Fernet key is required to decrypt existing vectors. Back it up securely and do
not rotate it without re-encrypting retained vectors. Loss of this key makes stored
embeddings unreadable.

Blink and head-turn challenges mitigate simple static photo replays but are not a
certified presentation-attack detection system. They do not reliably stop high-quality
video replay, masks, real-time face swaps, or other sophisticated attacks. Use
supervised enrollment, secure camera devices, an appropriate legal basis, and a
human review path for consequential decisions.

No measured accuracy or latency results are included. Run the evaluation script on
consented, representative labeled data and record its actual output before
deployment.
