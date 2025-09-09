import React, { useEffect, useRef, useState } from 'react';
import Hls from 'hls.js';

const VideoPlayer: React.FC = () => {
  const videoRef = useRef<HTMLVideoElement>(null);
  const hlsRef = useRef<Hls | null>(null);
  const [ready, setReady] = useState(false);
  const [connecting, setConnecting] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isLive, setIsLive] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const video = videoRef.current;
    if (!video) return;

    const src = '/streams/stream.m3u8';

    const attachHls = () => {
      if (!video) return;
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
      if (Hls.isSupported()) {
        const hls = new Hls({
          enableWorker: false,
          lowLatencyMode: true,
          backBufferLength: 120,
          liveSyncDuration: 8,
          liveMaxLatencyDuration: 24,
          maxBufferLength: 30,
        });
        hlsRef.current = hls;
        hls.on(Hls.Events.ERROR, (_e, data) => {
          if (data.fatal) {
            setError('Stream error, reconnecting...');
            hls.destroy();
            setTimeout(() => {
              if (!cancelled) attachHls();
            }, 1500);
          }
        });
        hls.on(Hls.Events.MANIFEST_PARSED, () => {
          setReady(true);
          setConnecting(false);
          setIsLive(true);
          try { video.play().catch(() => {}); } catch {}
        });
        hls.loadSource(src);
        hls.attachMedia(video);
      } else if (video.canPlayType('application/vnd.apple.mpegurl')) {
        video.src = src;
        video.addEventListener('loadedmetadata', () => {
          setReady(true);
          setConnecting(false);
          setIsLive(true);
        }, { once: true });
      }
    };

    const waitForManifest = async () => {
      setConnecting(true);
      setReady(false);
      setError(null);
      setIsLive(false);
      for (let i = 0; i < 20; i++) {
        try {
          const resp = await fetch('/api/v1/stream/status');
          if (resp.ok) {
            const json = await resp.json();
            if (json && json.hls_present) break;
          }
        } catch {}
        await new Promise((r) => setTimeout(r, 1000));
      }
      if (!cancelled) attachHls();
    };

    waitForManifest();

    return () => {
      cancelled = true;
      if (hlsRef.current) {
        hlsRef.current.destroy();
        hlsRef.current = null;
      }
    };
  }, []);

  return (
    <div className="player-shell">
      {isLive && (
        <div className="live-badge">LIVE</div>
      )}
      <video
        ref={videoRef}
        controls
        playsInline
        autoPlay
        muted
        style={{ width: '100%', borderRadius: 12, background: 'black' }}
      />
      {connecting && (
        <div className="player-overlay">Connecting to stream…</div>
      )}
      {error && !connecting && (
        <div className="player-overlay">{error}</div>
      )}
    </div>
  );
};

export default VideoPlayer;


