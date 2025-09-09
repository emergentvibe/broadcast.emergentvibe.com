import React, { useEffect, useState } from 'react';
import { supabase } from '../services/supabase';

const Auth: React.FC = () => {
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    supabase.auth.getSession().then((res: { data: { session: any } }) => setIsLoggedIn(!!res.data.session));
    const { data: sub } = supabase.auth.onAuthStateChange((_e: any, sess: any) => setIsLoggedIn(!!sess));
    return () => sub?.subscription.unsubscribe();
  }, []);

  const signInWithTwitter = async () => {
    await supabase.auth.signInWithOAuth({ provider: 'twitter' });
  };

  const signOut = async () => {
    await supabase.auth.signOut();
  };

  return (
    <div style={{ display: 'flex', gap: '0.5rem' }}>
      {!isLoggedIn && (
        <button onClick={signInWithTwitter} className="submit-btn" style={{ padding: '0.5rem 1rem' }}>Login</button>
      )}
      {isLoggedIn && (
        <button onClick={signOut} className="submit-btn" style={{ background: 'rgba(255,255,255,0.2)', padding: '0.5rem 1rem' }}>Logout</button>
      )}
    </div>
  );
};

export default Auth;


