import React, { useEffect, useState, useMemo } from 'react';
import { supabase } from '../services/supabase';
import { Track, Channel } from '../types';
import './AdminPanel.css';

interface AdminTab {
  id: string;
  label: string;
}

interface StreamLog {
  timestamp: string;
  type: 'info' | 'error' | 'track_start' | 'track_end' | 'channel_poll';
  message: string;
  track_id?: number;
  track_title?: string;
}

interface Broadcast {
  id: number;
  name: string;
  start_time: string;
  duration: number;
  is_video: boolean;
  is_recurring: boolean;
  is_active: boolean;
  created_by: number;
  creator_username: string;
  track_count: number;
}

const AdminPanel: React.FC = () => {
  const [session, setSession] = useState<any>(null);
  const [tracks, setTracks] = useState<Track[]>([]);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<string>('collection');
  const [selectedTracks, setSelectedTracks] = useState<Set<number>>(new Set());
  const [streamLogs, setStreamLogs] = useState<StreamLog[]>([]);
  
  // Broadcast scheduling state
  const [broadcasts, setBroadcasts] = useState<Broadcast[]>([]);
  const [showCreateBroadcast, setShowCreateBroadcast] = useState(false);
  const [selectedDate, setSelectedDate] = useState<Date>(new Date());
  const [broadcastForm, setBroadcastForm] = useState({
    name: '',
    start_time: '',
    duration: 60,
    is_video: false,
    track_ids: [] as number[]
  });

  // Collection filters
  const [query, setQuery] = useState('');
  const [platformFilter, setPlatformFilter] = useState('all');
  const [rotationFilter, setRotationFilter] = useState('all');
  const [contentTypeFilter, setContentTypeFilter] = useState('all');
  const [sortKey, setSortKey] = useState<keyof Track>('title');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  // Pagination
  const [page, setPage] = useState(0);
  const [pageSize] = useState(50);
  const [totalCount, setTotalCount] = useState(0);

  const tabs: AdminTab[] = [
    { id: 'collection', label: 'Collection Browser' },
    { id: 'channels', label: 'Channel Management' },
    { id: 'broadcasts', label: 'Broadcast Scheduler' },
    { id: 'logs', label: 'Stream Logs' }
  ];

  useEffect(() => {
    supabase.auth.getSession().then((res: { data: { session: any } }) => {
      setSession(res.data.session);
    });
    const { data } = supabase.auth.onAuthStateChange((_e: any, sess: any) => {
      setSession(sess);
    });
    return () => data?.subscription.unsubscribe();
  }, []);

  const isAdmin = useMemo(() => {
    return session?.user?.user_metadata?.user_name === 'emergentvibe';
  }, [session]);

  const fetchTracks = async () => {
    setLoading(true);
    try {
      const url = `/api/v1/tracks/?limit=${pageSize}&offset=${page * pageSize}`;
      const resp = await fetch(url);
      if (resp.ok) {
        const json = await resp.json();
        setTracks(json);
      }
      
      // Get total count
      const countResp = await fetch('/api/v1/tracks/count');
      if (countResp.ok) {
        const countJson = await countResp.json();
        setTotalCount(countJson.count || 0);
      }
    } catch (error) {
      console.error('Failed to fetch tracks:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchChannels = async () => {
    if (!isAdmin) return;
    
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      console.log('Fetching channels, admin:', isAdmin, 'token:', accessToken ? 'present' : 'missing');
      
      const response = await fetch('/api/v1/channels/', {
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });

      console.log('Channels API response:', response.status);
      
      if (response.ok) {
        const channelsData = await response.json();
        console.log('Channels data:', channelsData);
        setChannels(channelsData);
      } else {
        const errorText = await response.text();
        console.error('Channels API error:', response.status, errorText);
      }
    } catch (error) {
      console.error('Error fetching channels:', error);
    }
  };

  const mockStreamLogs = (): StreamLog[] => {
    // In a real implementation, this would fetch from /api/v1/logs or similar
    const now = new Date();
    return [
      {
        timestamp: now.toISOString(),
        type: 'info',
        message: 'Stream running with keepalive HLS (no content in rotation)'
      },
      {
        timestamp: new Date(now.getTime() - 5 * 60000).toISOString(),
        type: 'channel_poll',
        message: 'Polled channel "emergent" (@emergentvibe) - no new content'
      },
      {
        timestamp: new Date(now.getTime() - 7 * 60000).toISOString(),
        type: 'error',
        message: 'Download failed: HTTP Error 403: Forbidden (Video may be private or geo-blocked)'
      },
      {
        timestamp: new Date(now.getTime() - 30 * 60000).toISOString(),
        type: 'channel_poll',
        message: 'Channel poller service started - monitoring 1 active channel'
      },
      {
        timestamp: new Date(now.getTime() - 35 * 60000).toISOString(),
        type: 'info',
        message: 'Playout service initialized - 0 tracks in collection'
      }
    ];
  };

  // Broadcast API functions
  const fetchBroadcasts = async () => {
    if (!isAdmin) return;
    
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch('/api/v1/broadcasts/', {
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });
      
      if (response.ok) {
        const broadcasts = await response.json();
        setBroadcasts(broadcasts);
      }
    } catch (error) {
      console.error('Error fetching broadcasts:', error);
    }
  };

  const createBroadcast = async () => {
    if (!isAdmin) return;
    
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch('/api/v1/broadcasts/', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(broadcastForm),
      });
      
      if (response.ok) {
        setShowCreateBroadcast(false);
        setBroadcastForm({
          name: '',
          start_time: '',
          duration: 60,
          is_video: false,
          track_ids: []
        });
        await fetchBroadcasts(); // Refresh list
      }
    } catch (error) {
      console.error('Error creating broadcast:', error);
    }
  };

  const deleteBroadcast = async (broadcastId: number) => {
    if (!window.confirm('Are you sure you want to delete this broadcast?')) return;
    
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch(`/api/v1/broadcasts/${broadcastId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });
      
      if (response.ok) {
        await fetchBroadcasts(); // Refresh list
      }
    } catch (error) {
      console.error('Error deleting broadcast:', error);
    }
  };

  useEffect(() => {
    if (isAdmin && activeTab === 'collection') {
      fetchTracks();
    }
  }, [isAdmin, activeTab, page, pageSize]);

  useEffect(() => {
    if (isAdmin && activeTab === 'channels') {
      fetchChannels();
    }
  }, [isAdmin, activeTab]);

  useEffect(() => {
    if (isAdmin && activeTab === 'broadcasts') {
      fetchBroadcasts();
    }
  }, [isAdmin, activeTab]);

  useEffect(() => {
    if (isAdmin && activeTab === 'logs') {
      setStreamLogs(mockStreamLogs());
    }
  }, [isAdmin, activeTab]);

  const deleteTrack = async (trackId: number) => {
    if (!window.confirm('Are you sure you want to delete this track?')) return;
    
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch(`/api/v1/tracks/${trackId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });

      if (response.ok) {
        setTracks(prev => prev.filter(t => t.id !== trackId));
        setSelectedTracks(prev => {
          const newSet = new Set(prev);
          newSet.delete(trackId);
          return newSet;
        });
      }
    } catch (error) {
      console.error('Error deleting track:', error);
    }
  };

  const toggleTrackRotation = async (track: Track) => {
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch(`/api/v1/tracks/${track.id}/rotation`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ in_rotation: !track.in_rotation }),
      });

      if (response.ok) {
        setTracks(prev => 
          prev.map(t => 
            t.id === track.id ? { ...t, in_rotation: !track.in_rotation } : t
          )
        );
      }
    } catch (error) {
      console.error('Error toggling rotation:', error);
    }
  };

  const bulkToggleRotation = async (enable: boolean) => {
    const trackIds = Array.from(selectedTracks);
    
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      await Promise.all(
        trackIds.map(trackId =>
          fetch(`/api/v1/tracks/${trackId}/rotation`, {
            method: 'PATCH',
            headers: {
              'Content-Type': 'application/json',
              'Authorization': `Bearer ${accessToken}`,
            },
            body: JSON.stringify({ in_rotation: enable }),
          })
        )
      );
      
      setTracks(prev => 
        prev.map(t => 
          selectedTracks.has(t.id) ? { ...t, in_rotation: enable } : t
        )
      );
      setSelectedTracks(new Set());
    } catch (error) {
      console.error('Error bulk toggling rotation:', error);
    }
  };

  const toggleChannelActive = async (channelId: number) => {
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch(`/api/v1/channels/${channelId}/toggle`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });

      if (response.ok) {
        const updatedChannel = await response.json();
        setChannels(prev => 
          prev.map(c => 
            c.id === channelId ? updatedChannel : c
          )
        );
      }
    } catch (error) {
      console.error('Error toggling channel:', error);
    }
  };

  const pollChannel = async (channelId: number) => {
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch(`/api/v1/channels/${channelId}/poll`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });

      if (response.ok) {
        fetchChannels(); // Refresh channel list
      }
    } catch (error) {
      console.error('Error polling channel:', error);
    }
  };

  const filteredAndSortedTracks = useMemo(() => {
    let filtered = tracks.filter(track => {
      // Text search
      if (query) {
        const searchTerms = query.toLowerCase();
        if (!track.title.toLowerCase().includes(searchTerms) && 
            !track.artist.toLowerCase().includes(searchTerms)) {
          return false;
        }
      }
      
      // Platform filter
      if (platformFilter !== 'all' && track.platform !== platformFilter) {
        return false;
      }
      
      // Rotation filter
      if (rotationFilter === 'in' && !track.in_rotation) return false;
      if (rotationFilter === 'out' && track.in_rotation) return false;
      
      // Content type filter
      if (contentTypeFilter !== 'all') {
        if (contentTypeFilter === 'music' && !track.is_music) return false;
        if (contentTypeFilter === 'speech' && !track.is_speech) return false;
        if (contentTypeFilter === 'advert' && !track.is_advert) return false;
      }
      
      return true;
    });
    
    // Sort
    filtered.sort((a, b) => {
      const aVal = a[sortKey];
      const bVal = b[sortKey];
      
      let comparison = 0;
      if (typeof aVal === 'string' && typeof bVal === 'string') {
        comparison = aVal.localeCompare(bVal);
      } else if (typeof aVal === 'number' && typeof bVal === 'number') {
        comparison = aVal - bVal;
      }
      
      return sortDir === 'asc' ? comparison : -comparison;
    });
    
    return filtered;
  }, [tracks, query, platformFilter, rotationFilter, contentTypeFilter, sortKey, sortDir]);

  const handleSelectAll = (checked: boolean) => {
    if (checked) {
      setSelectedTracks(new Set(filteredAndSortedTracks.map(t => t.id)));
    } else {
      setSelectedTracks(new Set());
    }
  };

  const handleSelectTrack = (trackId: number, checked: boolean) => {
    setSelectedTracks(prev => {
      const newSet = new Set(prev);
      if (checked) {
        newSet.add(trackId);
      } else {
        newSet.delete(trackId);
      }
      return newSet;
    });
  };

  if (!session || !isAdmin) {
    return (
      <div className="admin-panel">
        <div className="admin-error">
          Admin access required. Please login as emergentvibe.
        </div>
      </div>
    );
  }

  return (
    <div className="admin-panel">
      <div className="admin-header">
        <h2>Admin Panel</h2>
        <div className="admin-stats">
          <span className="stat-item">
            {totalCount} tracks total
          </span>
          <span className="stat-item">
            {tracks.filter(t => t.in_rotation).length} in rotation
          </span>
          <span className="stat-item">
            {channels.filter(c => c.is_active).length} active channels
          </span>
        </div>
      </div>

      <div className="admin-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`admin-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="admin-content">
        {activeTab === 'collection' && (
          <div className="collection-browser">
            <div className="collection-filters">
              <div className="filter-row">
                <input
                  type="text"
                  placeholder="Search tracks..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="search-input"
                />
                
                <select value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)} className="filter-select">
                  <option value="all">All Platforms</option>
                  <option value="youtube">YouTube</option>
                  <option value="soundcloud">SoundCloud</option>
                </select>
                
                <select value={rotationFilter} onChange={(e) => setRotationFilter(e.target.value)} className="filter-select">
                  <option value="all">All Tracks</option>
                  <option value="in">In Rotation</option>
                  <option value="out">Out of Rotation</option>
                </select>
                
                <select value={contentTypeFilter} onChange={(e) => setContentTypeFilter(e.target.value)} className="filter-select">
                  <option value="all">All Types</option>
                  <option value="music">Music</option>
                  <option value="speech">Speech</option>
                  <option value="advert">Adverts</option>
                </select>
              </div>
              
              <div className="filter-row">
                <select value={sortKey} onChange={(e) => setSortKey(e.target.value as keyof Track)} className="sort-select">
                  <option value="title">Sort by Title</option>
                  <option value="artist">Sort by Artist</option>
                  <option value="duration">Sort by Duration</option>
                  <option value="play_count">Sort by Play Count</option>
                  <option value="platform">Sort by Platform</option>
                </select>
                
                <select value={sortDir} onChange={(e) => setSortDir(e.target.value as 'asc' | 'desc')} className="sort-select">
                  <option value="asc">Ascending</option>
                  <option value="desc">Descending</option>
                </select>
              </div>
            </div>

            {selectedTracks.size > 0 && (
              <div className="bulk-actions">
                <span>{selectedTracks.size} tracks selected</span>
                <button onClick={() => bulkToggleRotation(true)} className="bulk-btn enable">
                  Enable Rotation
                </button>
                <button onClick={() => bulkToggleRotation(false)} className="bulk-btn disable">
                  Disable Rotation
                </button>
                <button onClick={() => setSelectedTracks(new Set())} className="bulk-btn clear">
                  Clear Selection
                </button>
              </div>
            )}

            <div className="collection-table-container">
              <table className="collection-table">
                <thead>
                  <tr>
                    <th>
                      <input
                        type="checkbox"
                        checked={filteredAndSortedTracks.length > 0 && selectedTracks.size === filteredAndSortedTracks.length}
                        onChange={(e) => handleSelectAll(e.target.checked)}
                      />
                    </th>
                    <th>Title</th>
                    <th>Artist</th>
                    <th>Platform</th>
                    <th>Duration</th>
                    <th>Type</th>
                    <th>Rotation</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredAndSortedTracks.map(track => (
                    <tr key={track.id} className={selectedTracks.has(track.id) ? 'selected' : ''}>
                      <td>
                        <input
                          type="checkbox"
                          checked={selectedTracks.has(track.id)}
                          onChange={(e) => handleSelectTrack(track.id, e.target.checked)}
                        />
                      </td>
                      <td className="track-title">{track.title}</td>
                      <td className="track-artist">{track.artist}</td>
                      <td className="track-platform">{track.platform}</td>
                      <td>{Math.round(track.duration)}s</td>
                      <td className="track-type">
                        {track.is_music && <span className="type-badge music">Music</span>}
                        {track.is_speech && <span className="type-badge speech">Speech</span>}
                        {track.is_advert && <span className="type-badge advert">Ad</span>}
                      </td>
                      <td>
                        <button
                          onClick={() => toggleTrackRotation(track)}
                          className={`rotation-btn ${track.in_rotation ? 'enabled' : 'disabled'}`}
                        >
                          {track.in_rotation ? 'On' : 'Off'}
                        </button>
                      </td>
                      <td>
                        <button
                          onClick={() => deleteTrack(track.id)}
                          className="delete-btn"
                          title="Delete track"
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              
              {loading && <div className="loading">Loading tracks...</div>}
              
              {!loading && filteredAndSortedTracks.length === 0 && (
                <div className="no-results">No tracks found matching your filters.</div>
              )}
            </div>

            <div className="pagination">
              <button
                onClick={() => setPage(p => Math.max(0, p - 1))}
                disabled={page === 0}
                className="pagination-btn"
              >
                Previous
              </button>
              <span className="page-info">
                Page {page + 1} of {Math.ceil(totalCount / pageSize)}
              </span>
              <button
                onClick={() => setPage(p => p + 1)}
                disabled={(page + 1) * pageSize >= totalCount}
                className="pagination-btn"
              >
                Next
              </button>
            </div>
          </div>
        )}

        {activeTab === 'channels' && (
          <div className="channel-management">
            <div className="channels-list">
              {channels.map(channel => (
                <div key={channel.id} className="channel-card">
                  <div className="channel-info">
                    <h3 className="channel-name">{channel.name}</h3>
                    <div className="channel-details">
                      <span className="channel-platform">{channel.platform}</span>
                      <span className="channel-status">
                        {channel.is_active ? '🟢 Active' : '🔴 Inactive'}
                      </span>
                    </div>
                    <div className="channel-url">
                      <a href={channel.channel_url} target="_blank" rel="noopener noreferrer">
                        {channel.channel_url}
                      </a>
                    </div>
                    {channel.last_checked && (
                      <div className="channel-last-check">
                        Last checked: {new Date(channel.last_checked).toLocaleString()}
                      </div>
                    )}
                    {channel.last_error && (
                      <div className="channel-error">
                        Error: {channel.last_error}
                      </div>
                    )}
                  </div>
                  <div className="channel-actions">
                    <button
                      onClick={() => toggleChannelActive(channel.id)}
                      className={`toggle-btn ${channel.is_active ? 'active' : 'inactive'}`}
                    >
                      {channel.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                    <button
                      onClick={() => pollChannel(channel.id)}
                      className="poll-btn"
                    >
                      Poll Now
                    </button>
                  </div>
                </div>
              ))}
            </div>
            
            {channels.length === 0 && (
              <div className="no-channels">
                No channels configured. Use the "Submit Content" tab to link channels.
              </div>
            )}
          </div>
        )}

        {activeTab === 'broadcasts' && (
          <div className="broadcast-scheduler">
            <div className="scheduler-header">
              <h3>Broadcast Scheduler</h3>
              <button 
                onClick={() => setShowCreateBroadcast(true)}
                className="create-broadcast-btn"
              >
                + Schedule Broadcast
              </button>
            </div>

            {showCreateBroadcast && (
              <div className="create-broadcast-modal">
                <div className="modal-overlay" onClick={() => setShowCreateBroadcast(false)}>
                  <div className="modal-content" onClick={(e) => e.stopPropagation()}>
                    <div className="modal-header">
                      <h4>Schedule New Broadcast</h4>
                      <button 
                        className="close-btn"
                        onClick={() => setShowCreateBroadcast(false)}
                      >
                        ×
                      </button>
                    </div>
                    
                    <div className="broadcast-form">
                      <div className="form-row">
                        <label>Broadcast Name</label>
                        <input
                          type="text"
                          value={broadcastForm.name}
                          onChange={(e) => setBroadcastForm({...broadcastForm, name: e.target.value})}
                          placeholder="e.g., Morning News, Music Video Block"
                        />
                      </div>

                      <div className="form-row">
                        <label>Start Time</label>
                        <input
                          type="datetime-local"
                          value={broadcastForm.start_time}
                          onChange={(e) => setBroadcastForm({...broadcastForm, start_time: e.target.value})}
                        />
                      </div>

                      <div className="form-row">
                        <label>Duration (minutes)</label>
                        <input
                          type="number"
                          min="1"
                          max="720"
                          value={broadcastForm.duration}
                          onChange={(e) => setBroadcastForm({...broadcastForm, duration: parseInt(e.target.value)})}
                        />
                      </div>

                      <div className="form-row">
                        <label>
                          <input
                            type="checkbox"
                            checked={broadcastForm.is_video}
                            onChange={(e) => setBroadcastForm({...broadcastForm, is_video: e.target.checked})}
                          />
                          Video Broadcast (shows video during stream)
                        </label>
                      </div>

                      <div className="form-row">
                        <label>Playlist ({broadcastForm.track_ids.length} tracks selected)</label>
                        <div className="track-selector">
                          {filteredAndSortedTracks.map(track => (
                            <div key={track.id} className="track-selector-item">
                              <input
                                type="checkbox"
                                checked={broadcastForm.track_ids.includes(track.id)}
                                onChange={(e) => {
                                  const trackIds = e.target.checked 
                                    ? [...broadcastForm.track_ids, track.id]
                                    : broadcastForm.track_ids.filter(id => id !== track.id);
                                  setBroadcastForm({...broadcastForm, track_ids: trackIds});
                                }}
                              />
                              <span className="track-info">
                                <strong>{track.title}</strong> - {track.artist} 
                                <small>({Math.floor(track.duration / 60)}:{(track.duration % 60).toFixed(0).padStart(2, '0')})</small>
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>

                      <div className="form-actions">
                        <button 
                          onClick={createBroadcast}
                          className="create-btn"
                          disabled={!broadcastForm.name || !broadcastForm.start_time}
                        >
                          Create Broadcast
                        </button>
                        <button 
                          onClick={() => setShowCreateBroadcast(false)}
                          className="cancel-btn"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div className="broadcasts-list">
              <h4>Scheduled Broadcasts</h4>
              {broadcasts.length === 0 ? (
                <p className="no-broadcasts">No broadcasts scheduled</p>
              ) : (
                broadcasts.map(broadcast => (
                  <div key={broadcast.id} className="broadcast-card">
                    <div className="broadcast-info">
                      <div className="broadcast-title">
                        <strong>{broadcast.name}</strong>
                        {broadcast.is_video && <span className="video-badge">📺</span>}
                      </div>
                      <div className="broadcast-details">
                        <span className="broadcast-time">
                          {new Date(broadcast.start_time).toLocaleString()}
                        </span>
                        <span className="broadcast-duration">
                          {broadcast.duration} min
                        </span>
                        <span className="broadcast-tracks">
                          {broadcast.track_count} tracks
                        </span>
                      </div>
                    </div>
                    <div className="broadcast-actions">
                      <button 
                        onClick={() => deleteBroadcast(broadcast.id)}
                        className="delete-btn"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        )}

        {activeTab === 'logs' && (
          <div className="stream-logs">
            <div className="logs-header">
              <h3>Recent Stream Activity</h3>
              <button onClick={() => setStreamLogs(mockStreamLogs())} className="refresh-btn">
                Refresh
              </button>
            </div>
            <div className="logs-container">
              {streamLogs.map((log, index) => (
                <div key={index} className={`log-entry ${log.type}`}>
                  <span className="log-timestamp">
                    {new Date(log.timestamp).toLocaleString()}
                  </span>
                  <span className="log-type">[{log.type.toUpperCase()}]</span>
                  <span className="log-message">{log.message}</span>
                  {log.track_title && (
                    <span className="log-track">({log.track_title})</span>
                  )}
                </div>
              ))}
            </div>
            
            {streamLogs.length === 0 && (
              <div className="no-logs">No recent activity.</div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default AdminPanel;