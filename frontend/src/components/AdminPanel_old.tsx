import React, { useEffect, useMemo, useState } from 'react';
import { supabase } from '../services/supabase';
import { Track } from '../types';

export default function AdminPanel() {
  const [session, setSession] = useState<any>(null);
  const [tracks, setTracks] = useState<Track[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [sessionReady, setSessionReady] = useState<boolean>(false);
  const [query, setQuery] = useState<string>("");
  const [sortKey, setSortKey] = useState<'title' | 'artist' | 'play_count' | 'platform' | 'duration'>(
    'title'
  );
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [savingIds, setSavingIds] = useState<Set<number>>(new Set());
  const [errorMsg, setErrorMsg] = useState<string>("");
  const [totalCount, setTotalCount] = useState<number>(0);

  useEffect(() => {
    supabase.auth
      .getSession()
      .then((res: { data: { session: any } }) => {
        setSession(res.data.session);
        setSessionReady(true);
      })
      .catch(() => setSessionReady(true));
    const { data } = supabase.auth.onAuthStateChange((_e: any, s: any) => {
      setSession(s);
      setSessionReady(true);
    });
    return () => data?.subscription.unsubscribe();
  }, []);

  const isAdmin = (() => {
    const uname = session?.user?.user_metadata?.user_name || session?.user?.user_metadata?.preferred_username || '';
    return (uname || '').toLowerCase() === 'emergentvibe';
  })();

  const fetchTracks = async () => {
    setLoading(true);
    try {
      const url = `/api/v1/tracks/?limit=${pageSize}&offset=${page * pageSize}`;
      const resp = await fetch(url);
      if (resp.ok) {
        const json = await resp.json();
        setTracks(json as Track[]);
      } else {
        const txt = await resp.text();
        console.error('Failed to load tracks', resp.status, txt);
        setErrorMsg('Failed to load tracks');
      }
    } finally {
      setLoading(false);
    }
  };

  const fetchCount = async () => {
    try {
      const resp = await fetch('/api/v1/tracks/count');
      if (resp.ok) {
        const json = await resp.json();
        setTotalCount(json.count || 0);
      }
    } catch {}
  };

  const [page, setPage] = useState<number>(0);
  const [pageSize] = useState<number>(20);

  useEffect(() => {
    fetchTracks();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize]);

  useEffect(() => {
    fetchCount();
  }, []);

  const toggleRotation = async (track: Track, next: boolean) => {
    try {
      const token = session?.access_token;
      setSavingIds((prev) => new Set(prev).add(track.id));
      const resp = await fetch(`/api/v1/tracks/${track.id}/rotation`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ in_rotation: next }),
      });
      if (resp.ok) {
        setTracks((prev) => prev.map((t) => (t.id === track.id ? { ...t, in_rotation: next } : t)));
        setErrorMsg("");
      } else {
        const txt = await resp.text();
        console.error('Toggle failed', resp.status, txt);
        setErrorMsg('Failed to update rotation');
      }
    } catch {
      setErrorMsg('Failed to update rotation');
    } finally {
      setSavingIds((prev) => {
        const n = new Set(prev);
        n.delete(track.id);
        return n;
      });
    }
  };

  const filteredSorted = useMemo(() => {
    const q = query.trim().toLowerCase();
    let items = tracks;
    if (q) {
      items = items.filter(
        (t) => t.title.toLowerCase().includes(q) || t.artist.toLowerCase().includes(q)
      );
    }
    const dir = sortDir === 'asc' ? 1 : -1;
    const sorted = [...items].sort((a, b) => {
      const va: any = (a as any)[sortKey];
      const vb: any = (b as any)[sortKey];
      if (typeof va === 'string' && typeof vb === 'string') {
        return va.localeCompare(vb) * dir;
      }
      if (typeof va === 'number' && typeof vb === 'number') {
        return (va - vb) * dir;
      }
      return 0;
    });
    return sorted;
  }, [tracks, query, sortKey, sortDir]);

  const total = tracks.length;
  const inRot = tracks.filter((t) => t.in_rotation).length;

  const updateFlags = async (
    track: Track,
    body: Partial<Pick<Track, 'is_music' | 'is_speech' | 'is_advert' | 'has_video' | 'audio_only'>>
  ) => {
    try {
      const token = session?.access_token;
      setSavingIds((prev) => new Set(prev).add(track.id));
      const resp = await fetch(`/api/v1/tracks/${track.id}/flags`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(body),
      });
      if (resp.ok) {
        const updated: Track = await resp.json();
        setTracks((prev) => prev.map((t) => (t.id === track.id ? { ...t, ...updated } : t)));
        setErrorMsg("");
      } else {
        const txt = await resp.text();
        console.error('Flags update failed', resp.status, txt);
        setErrorMsg('Failed to update flags');
      }
    } catch {
      setErrorMsg('Failed to update flags');
    } finally {
      setSavingIds((prev) => {
        const n = new Set(prev);
        n.delete(track.id);
        return n;
      });
    }
  };

  return (
    <div className="submission-section">
      <h2 className="section-title">Collection Content</h2>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, justifyContent: 'space-between', marginBottom: 8 }}>
        <span style={{ opacity: 0.8 }}>In rotation: {inRot}/{total}</span>
        {!isAdmin ? (
          <span style={{ fontSize: 12, opacity: 0.7 }}>Sign in as admin to manage rotation</span>
        ) : null}
      </div>
      <div style={{ marginTop: 12, display: 'flex', gap: 12, alignItems: 'center' }}>
        <input
          type="text"
          placeholder="Search title or artist"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          style={{ padding: '6px 8px', minWidth: 220 }}
        />
        <label style={{ fontSize: 12, opacity: 0.8 }}>Sort by</label>
        <select value={sortKey} onChange={(e) => setSortKey(e.target.value as any)}>
          <option value="title">Title</option>
          <option value="artist">Artist</option>
          <option value="platform">Platform</option>
          <option value="play_count">Play Count</option>
          <option value="duration">Duration</option>
        </select>
        <select value={sortDir} onChange={(e) => setSortDir(e.target.value as any)}>
          <option value="asc">Asc</option>
          <option value="desc">Desc</option>
        </select>
      </div>
      {errorMsg ? (
        <div style={{ color: '#f66', marginTop: 8 }}>{errorMsg}</div>
      ) : null}
      {loading ? <div>Loading…</div> : null}
      <div style={{ overflowX: 'auto', marginTop: 8 }}>
        <table
          style={{
            width: '100%',
            borderCollapse: 'separate',
            borderSpacing: 0,
            borderRadius: 8,
            overflow: 'hidden',
            boxShadow: '0 1px 4px rgba(0,0,0,0.08)'
          }}
        >
          <thead>
            <tr style={{ background: 'rgba(255,255,255,0.04)' }}>
              {isAdmin ? (
                <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Rotation</th>
              ) : null}
              <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Title</th>
              <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Artist</th>
              <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Platform</th>
              <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Type</th>
              {isAdmin ? (
                <>
                  <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Music</th>
                  <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Speech</th>
                  <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Advert</th>
                  <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Has Video</th>
                </>
              ) : null}
              <th style={{ textAlign: 'left', padding: '10px 12px', fontWeight: 600 }}>Duration</th>
            </tr>
          </thead>
          <tbody>
            {filteredSorted.map((t, idx) => (
              <tr key={t.id} style={{ background: idx % 2 === 0 ? 'rgba(255,255,255,0.02)' : 'transparent' }}>
                {isAdmin ? (
                  <td style={{ padding: '10px 12px' }}>
                    <input
                      type="checkbox"
                      checked={!!t.in_rotation}
                      disabled={savingIds.has(t.id)}
                      onChange={(e) => toggleRotation(t, e.target.checked)}
                    />
                  </td>
                ) : null}
                <td style={{ padding: '10px 12px' }}>{t.title}</td>
                <td style={{ padding: '10px 12px' }}>{t.artist}</td>
                <td style={{ padding: '10px 12px', textTransform: 'capitalize' }}>{t.platform}</td>
                <td style={{ padding: '10px 12px' }}>{t.content_type || 'Music'}</td>
                {isAdmin ? (
                  <>
                    <td style={{ padding: '10px 12px' }}>
                      <input
                        type="checkbox"
                        checked={!!t.is_music}
                        disabled={savingIds.has(t.id)}
                        onChange={(e) => updateFlags(t, { is_music: e.target.checked })}
                      />
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      <input
                        type="checkbox"
                        checked={!!t.is_speech}
                        disabled={savingIds.has(t.id)}
                        onChange={(e) => updateFlags(t, { is_speech: e.target.checked })}
                      />
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      <input
                        type="checkbox"
                        checked={!!t.is_advert}
                        disabled={savingIds.has(t.id)}
                        onChange={(e) => updateFlags(t, { is_advert: e.target.checked })}
                      />
                    </td>
                    <td style={{ padding: '10px 12px' }}>
                      <input
                        type="checkbox"
                        checked={!!t.has_video}
                        disabled={savingIds.has(t.id)}
                        onChange={(e) => updateFlags(t, { has_video: e.target.checked, audio_only: !e.target.checked })}
                      />
                    </td>
                  </>
                ) : null}
                <td style={{ padding: '10px 12px' }}>{Math.round(t.duration)}s</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12 }}>
          <button
            className="submit-btn"
            disabled={page === 0}
            onClick={() => setPage((p) => Math.max(0, p - 1))}
          >
            Previous
          </button>
          <span style={{ opacity: 0.8 }}>Page {page + 1}{totalCount ? ` of ${Math.max(1, Math.ceil(totalCount / pageSize))}` : ''}</span>
          <button
            className="submit-btn"
            disabled={(page + 1) * pageSize >= totalCount || tracks.length < pageSize}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}


