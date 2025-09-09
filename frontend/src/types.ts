export interface Track {
  id: number;
  title: string;
  artist: string;
  duration: number;
  platform: string;
  content_type: string;
  tags: string[];
  play_count: number;
  submitted_by: number;
  submitter_username: string;
  in_rotation: boolean;
  is_music?: boolean;
  is_speech?: boolean;
  is_advert?: boolean;
  has_video?: boolean;
  audio_only?: boolean;
}

export interface User {
  id: number;
  username: string;
  email: string;
  track_count: number;
}

export interface TrackSubmissionRequest {
  url: string;
  is_music?: boolean;
  is_speech?: boolean;
  is_advert?: boolean;
  has_video?: boolean;
}

export interface Channel {
  id: number;
  name: string;
  platform: string;
  channel_url: string;
  channel_id: string;
  is_active: boolean;
  last_checked: string | null;
  last_error: string;
  subscribed_by: number;
  subscriber_username: string;
  created_at: string;
}

