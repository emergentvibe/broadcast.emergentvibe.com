import React, { useState, useEffect } from 'react';
import ContentSubmission from './components/ContentSubmission';
import Auth from './components/Auth';
import { supabase } from './services/supabase';
import VideoPlayer from './components/VideoPlayer';
import './App.css';
import AdminPanel from './components/AdminPanel';

type TabType = 'live' | 'submit' | 'admin';

function App() {
  const [session, setSession] = useState<any>(null);
  const [tracksCount, setTracksCount] = useState<number>(0);
  const [activeTab, setActiveTab] = useState<TabType>('live');
  

  useEffect(() => {
    supabase.auth.getSession().then((res: { data: { session: any } }) => setSession(res.data.session));
    const { data: listener } = supabase.auth.onAuthStateChange((_event: any, sess: any) => setSession(sess));
    return () => {
      listener?.subscription.unsubscribe();
    };
  }, []);

  useEffect(() => {
    const loadCount = async () => {
      try {
        const resp = await fetch('/api/v1/tracks/count');
        if (resp.ok) {
          const json = await resp.json();
          setTracksCount(json.count || 0);
        }
      } catch {}
    };
    loadCount();
    const id = setInterval(loadCount, 30000);
    return () => clearInterval(id);
  }, []);

  const handleTrackSubmitted = () => {
    // Refresh track count when a new track is submitted
    const loadCount = async () => {
      try {
        const resp = await fetch('/api/v1/tracks/count');
        if (resp.ok) {
          const json = await resp.json();
          setTracksCount(json.count || 0);
        }
      } catch {}
    };
    loadCount();
  };

  const isAdmin = session?.user?.user_metadata?.user_name === 'emergentvibe';

  return (
    <div className="App">
      <header className="App-header">
        <div className="header-row">
          <div className="brand">
            <img src="/logo.png" alt="Emergent Vibe" className="brand-logo" />
            <div>
              <h1 className="brand-title">broadcast.emergentvibe.com</h1>
              <div className="brand-sub">
                <span>24/7 Community Programming</span>
                <span className="sep">•</span>
                <span className="count-badge">{tracksCount} in collection</span>
              </div>
            </div>
          </div>
          <div className="auth-actions">
            <Auth />
          </div>
        </div>
      </header>

      <main className="App-main">
        <div className="navigation-tabs">
          <button
            className={`nav-tab ${activeTab === 'live' ? 'active' : ''}`}
            onClick={() => setActiveTab('live')}
          >
            Live Stream
          </button>
          <button
            className={`nav-tab ${activeTab === 'submit' ? 'active' : ''}`}
            onClick={() => setActiveTab('submit')}
          >
            Submit Content
          </button>
          {isAdmin && (
            <button
              className={`nav-tab ${activeTab === 'admin' ? 'active' : ''}`}
              onClick={() => setActiveTab('admin')}
            >
              Admin Panel
            </button>
          )}
        </div>

        {activeTab === 'live' && (
          <div className="player-section">
            <VideoPlayer />
          </div>
        )}

        {activeTab === 'submit' && (
          <ContentSubmission onTrackSubmitted={handleTrackSubmitted} />
        )}

        {activeTab === 'admin' && isAdmin && (
          <AdminPanel />
        )}
      </main>
    </div>
  );
}

export default App;
