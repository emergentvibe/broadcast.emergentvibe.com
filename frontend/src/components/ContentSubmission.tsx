import React, { useState } from 'react';
import TrackSubmission from './TrackSubmission';
import ChannelSubscription from './ChannelSubscription';
import './ContentSubmission.css';

interface ContentSubmissionProps {
  onTrackSubmitted: () => void;
}

type TabType = 'track' | 'channel';

const ContentSubmission: React.FC<ContentSubmissionProps> = ({ onTrackSubmitted }) => {
  const [activeTab, setActiveTab] = useState<TabType>('track');

  return (
    <div className="content-submission">
      <h2 className="section-title">Submit Content</h2>
      
      <div className="tab-container">
        <div className="tab-buttons">
          <button
            className={`tab-button ${activeTab === 'track' ? 'active' : ''}`}
            onClick={() => setActiveTab('track')}
          >
            Individual Media
          </button>
          <button
            className={`tab-button ${activeTab === 'channel' ? 'active' : ''}`}
            onClick={() => setActiveTab('channel')}
          >
            Link Channel
          </button>
        </div>
        
        <div className="tab-content">
          {activeTab === 'track' && (
            <TrackSubmission onTrackSubmitted={onTrackSubmitted} />
          )}
          {activeTab === 'channel' && (
            <ChannelSubscription />
          )}
        </div>
      </div>
    </div>
  );
};

export default ContentSubmission;
