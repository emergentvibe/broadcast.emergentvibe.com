import React, { useState, useEffect } from 'react';
import { supabase } from '../services/supabase';
import { Channel } from '../types';

const ChannelSubscription: React.FC = () => {
  const [channelUrl, setChannelUrl] = useState('');
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState('');
  const [messageType, setMessageType] = useState<'success' | 'error' | ''>('');
  const [myChannels, setMyChannels] = useState<Channel[]>([]);
  const [isLoadingChannels, setIsLoadingChannels] = useState(false);
  const [isAdmin, setIsAdmin] = useState(false);
  const [pollingChannel, setPollingChannel] = useState<number | null>(null);

  useEffect(() => {
    supabase.auth.getSession().then((res: { data: { session: any } }) => {
      const session = res.data.session;
      setIsLoggedIn(!!session);
      setIsAdmin(session?.user?.user_metadata?.user_name === 'emergentvibe');
    });
    const { data: sub } = supabase.auth.onAuthStateChange((_e: any, sess: any) => {
      setIsLoggedIn(!!sess);
      setIsAdmin(sess?.user?.user_metadata?.user_name === 'emergentvibe');
    });
    return () => sub?.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (isLoggedIn) {
      fetchMyChannels();
    }
  }, [isLoggedIn]);

  const fetchMyChannels = async () => {
    if (!isLoggedIn) return;
    
    setIsLoadingChannels(true);
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch('/api/v1/channels/my', {
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });

      if (response.ok) {
        const channels = await response.json();
        setMyChannels(channels);
      } else {
        console.error('Failed to fetch channels');
      }
    } catch (error) {
      console.error('Error fetching channels:', error);
    } finally {
      setIsLoadingChannels(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!channelUrl) {
      setMessage('Please provide a channel URL');
      setMessageType('error');
      return;
    }

    setIsSubmitting(true);
    setMessage('');

    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      if (!accessToken) {
        setMessage('Please login to link channels');
        setMessageType('error');
        return;
      }

      const response = await fetch('/api/v1/channels/subscribe', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ channel_url: channelUrl }),
      });

      if (response.ok) {
        const channel = await response.json();
        setMessage(`Successfully linked: ${channel.name}`);
        setMessageType('success');
        setChannelUrl('');
        fetchMyChannels(); // Refresh the list
      } else {
        const errorData = await response.json();
        setMessage(errorData.detail || 'Failed to link channel');
        setMessageType('error');
      }
    } catch (error) {
      setMessage('Network error occurred');
      setMessageType('error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleUnsubscribe = async (channelId: number) => {
    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      
      const response = await fetch(`/api/v1/channels/${channelId}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
        },
      });

      if (response.ok) {
        setMessage('Channel unlinked successfully');
        setMessageType('success');
        fetchMyChannels(); // Refresh the list
      } else {
        const errorData = await response.json();
        setMessage(errorData.detail || 'Failed to unlink');
        setMessageType('error');
      }
    } catch (error) {
      setMessage('Network error occurred');
      setMessageType('error');
    }
  };

  const handlePollChannel = async (channelId: number) => {
    if (!isAdmin) return;
    
    setPollingChannel(channelId);
    setMessage('');
    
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
        const result = await response.json();
        setMessage(result.message || 'Channel polled successfully');
        setMessageType('success');
        fetchMyChannels(); // Refresh the list
      } else {
        const errorData = await response.json();
        setMessage(errorData.detail || 'Failed to poll channel');
        setMessageType('error');
      }
    } catch (error) {
      setMessage('Network error occurred');
      setMessageType('error');
    } finally {
      setPollingChannel(null);
    }
  };

  return (
    <div className="channel-subscription">
      <div className="subscription-form">
        <h3>Link a Channel</h3>
        <p className="form-description">
          Link a YouTube channel or SoundCloud user to automatically fetch and include any new videos or music they upload in our broadcast. When new content is uploaded to a linked channel, it will be automatically added to our collection.
        </p>
        
        <form onSubmit={handleSubmit} className="track-form">
          <div className="form-group">
            <label htmlFor="channelUrl">Channel URL:</label>
            <input
              type="url"
              id="channelUrl"
              value={channelUrl}
              onChange={(e) => setChannelUrl(e.target.value)}
              placeholder="https://www.youtube.com/channel/... or https://soundcloud.com/..."
              required
            />
          </div>

          <button
            type="submit"
            className="submit-btn"
            disabled={isSubmitting || !isLoggedIn}
          >
            {isSubmitting ? 'Linking...' : isLoggedIn ? 'Link Channel' : 'Login to link'}
          </button>
        </form>

        {message && (
          <div className={messageType === 'success' ? 'success-message' : 'error-message'}>
            {message}
          </div>
        )}
      </div>

      <div className="my-channels">
        <h3>My Linked Channels</h3>
        {isLoadingChannels ? (
          <p>Loading your linked channels...</p>
        ) : myChannels.length === 0 ? (
          <p>No linked channels yet.</p>
        ) : (
          <div className="channels-list">
            {myChannels.map((channel) => (
              <div key={channel.id} className="channel-item">
                <div className="channel-info">
                  <div className="channel-name">{channel.name}</div>
                  <div className="channel-platform">{channel.platform}</div>
                  <div className="channel-url">{channel.channel_url}</div>
                  <div className="channel-status">
                    Status: {channel.is_active ? 'Active' : 'Inactive'}
                    {channel.last_checked && (
                      <span> • Last checked: {new Date(channel.last_checked).toLocaleString()}</span>
                    )}
                  </div>
                  {channel.last_error && (
                    <div className="channel-error">Error: {channel.last_error}</div>
                  )}
                </div>
                <div className="channel-actions">
                  {isAdmin && (
                    <button
                      onClick={() => handlePollChannel(channel.id)}
                      className="poll-btn"
                      disabled={pollingChannel === channel.id}
                    >
                      {pollingChannel === channel.id ? 'Polling...' : 'Poll Now'}
                    </button>
                  )}
                  <button
                    onClick={() => handleUnsubscribe(channel.id)}
                    className="unsubscribe-btn"
                  >
                    Unlink
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default ChannelSubscription;
