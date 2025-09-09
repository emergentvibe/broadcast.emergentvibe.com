import React, { useState, useEffect } from 'react';
import { TrackSubmissionRequest, User } from '../types';
import { supabase } from '../services/supabase';

interface TrackSubmissionProps {
  onTrackSubmitted: () => void;
}

const TrackSubmission: React.FC<TrackSubmissionProps> = ({ onTrackSubmitted }) => {
  const [url, setUrl] = useState('');
  const [users, setUsers] = useState<User[]>([]);
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState('');
  const [messageType, setMessageType] = useState<'success' | 'error' | ''>('');
  const [contentType, setContentType] = useState<'Music' | 'Podcast' | 'Advert'>('Music');
  
  // User creation state
  const [showUserForm, setShowUserForm] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [isCreatingUser, setIsCreatingUser] = useState(false);

  useEffect(() => {
    fetchUsers();
    supabase.auth.getSession().then((res: { data: { session: any } }) => setIsLoggedIn(!!res.data.session));
    const { data: sub } = supabase.auth.onAuthStateChange((_e: any, sess: any) => setIsLoggedIn(!!sess));
    return () => sub?.subscription.unsubscribe();
  }, []);

  const fetchUsers = async () => {
    try {
      const response = await fetch('/api/v1/users/');
      if (response.ok) {
        const userData = await response.json();
        setUsers(userData);
        // user selection removed; auth determines submitter
      }
    } catch (error) {
      console.error('Error fetching users:', error);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!newUsername || !newEmail) {
      setMessage('Please provide both username and email');
      setMessageType('error');
      return;
    }

    setIsCreatingUser(true);
    setMessage('');

    try {
      const response = await fetch('/api/v1/users', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          username: newUsername,
          email: newEmail
        }),
      });

      if (response.ok) {
        const newUser = await response.json();
        setMessage(`User '${newUser.username}' created successfully!`);
        setMessageType('success');
        setNewUsername('');
        setNewEmail('');
        setShowUserForm(false);
        fetchUsers(); // Refresh the user list
      } else {
        const errorData = await response.json();
        setMessage(errorData.detail || 'Failed to create user');
        setMessageType('error');
      }
    } catch (error) {
      setMessage('Network error occurred');
      setMessageType('error');
    } finally {
      setIsCreatingUser(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!url) {
      setMessage('Please provide a URL');
      setMessageType('error');
      return;
    }

    setIsSubmitting(true);
    setMessage('');

    try {
      const { data } = await supabase.auth.getSession();
      const accessToken = data.session?.access_token;
      if (!accessToken) {
        setMessage('Please login to submit');
        setMessageType('error');
        return;
      }

      const requestData: TrackSubmissionRequest = { url, content_type: contentType } as any;

      const response = await fetch('/api/v1/tracks/submit', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${accessToken}`,
        },
        body: JSON.stringify(requestData),
      });

      if (response.ok) {
        const track = await response.json();
        setMessage(`Successfully added: ${track.title} by ${track.artist}`);
        setMessageType('success');
        setUrl('');
        onTrackSubmitted();
      } else {
        const errorData = await response.json();
        setMessage(errorData.detail || 'Failed to submit track');
        setMessageType('error');
      }
    } catch (error) {
      setMessage('Network error occurred');
      setMessageType('error');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      {/* Hidden legacy user creation prompt removed; auth controls submission */}

      {showUserForm && (
        <div style={{ marginBottom: '2rem', padding: '1rem', background: 'rgba(255, 255, 255, 0.1)', borderRadius: '10px' }}>
          <h3>Create New User</h3>
          <form onSubmit={handleCreateUser} className="track-form">
            <div className="form-group">
              <label htmlFor="username">Username:</label>
              <input
                type="text"
                id="username"
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
                placeholder="Enter username"
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="email">Email:</label>
              <input
                type="email"
                id="email"
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                placeholder="Enter email"
                required
              />
            </div>
            <div style={{ display: 'flex', gap: '1rem' }}>
              <button
                type="submit"
                className="submit-btn"
                disabled={isCreatingUser}
                style={{ flex: 1 }}
              >
                {isCreatingUser ? 'Creating...' : 'Create User'}
              </button>
              <button
                type="button"
                onClick={() => setShowUserForm(false)}
                className="submit-btn"
                style={{ flex: 1, background: 'rgba(255, 255, 255, 0.2)' }}
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}
      
      <form onSubmit={handleSubmit} className="track-form">
          <div className="form-group">
            <label htmlFor="url">SoundCloud or YouTube URL:</label>
            <input
              type="url"
              id="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://soundcloud.com/... or https://youtube.com/..."
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="contentType">Type:</label>
            <select id="contentType" value={contentType} onChange={(e) => setContentType(e.target.value as any)}>
              <option>Music</option>
              <option>Podcast</option>
              <option>Advert</option>
            </select>
          </div>

          <button
            type="submit"
            className="submit-btn"
            disabled={isSubmitting || !isLoggedIn}
          >
            {isSubmitting ? 'Submitting...' : isLoggedIn ? 'Add to Collection' : 'Login to submit'}
          </button>
        </form>

      {message && (
        <div className={messageType === 'success' ? 'success-message' : 'error-message'}>
          {message}
        </div>
      )}
    </div>
  );
};

export default TrackSubmission;
