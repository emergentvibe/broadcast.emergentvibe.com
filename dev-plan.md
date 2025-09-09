# Emergent Vibe TV - Development Plan (Status + Next Steps)

## Vision
A 24/7 station at broadcast.emergentvibe.com. Users submit links into a collection; a queue is continuously (auto)filled from the collection (random for now, smarter later). The backend compiles a continuous video stream (full video or audio-over-branded-image), publishes HLS, and serves it to the frontend player with accurate Now/Next data.

## Completed
- Branding and domain basics
  - Site branding (colors), header logo, favicon
  - In-stream logo (square, centered, ~1/4 height on 1080p canvas)
- Frontend
  - Supabase Twitter login/logout
  - Track submission with bearer token
  - HLS video player; current track and upcoming queue views
  - Robust fetch paths via CRA proxy
  - Collection Content list (visible to all); admin-only rotation checkboxes
  - Admin-only controls gated to `emergentvibe`; search, sort, and improved table styling
- Backend
  - FastAPI app and health endpoint
  - Supabase JWT auth; auto-create user on first auth
  - Tracks API: submit (yt-dlp metadata+download), list, get
  - Random curation: POST /api/v1/tracks/queue/random-next
  - Stream API: POST /api/v1/stream/start, GET /api/v1/stream/status, GET /api/v1/stream/current
  - Audio→video render showing cover/thumbnail above title; HLS packaging and static serving
  - Local Postgres via Docker Compose wired through DATABASE_URL
  - Rotation control: `in_rotation` column on `tracks`, queue filters to `in_rotation = true`, admin-only toggle endpoint
  - Loudness normalization: single-pass FFmpeg `loudnorm` applied during render
  - Immediate skip on rotation toggle off (terminate ffmpeg to rotate next)
- Dev experience
  - start.sh improved (clears HLS, queues random, starts stream, waits for manifest)
  - cheatsheet.md with start/stop/logs/queue/stream/test commands
  - Tests: health, submit success/duplicate/invalid, random-next, playout start (mocks) — all passing

## Newly Completed (24/7 stream work)
- PlayoutService with continuous rotation and queue replenisher (24/7 auto‑advance)
- Persist/recover current track (`PlayoutState`)
- HLS flags tuned for continuous append (omit_endlist), no per-track clearing
- Pre-render next audio track to MP4 to reduce gaps
- Watchdog basics and ffmpeg lifecycle handling
- Keepalive HLS when queue empty
- Frontend UX: simplified layout, live badge, connect overlay, manifest wait/retry
- Removed Now/Next UI per product choice
- Tracks count endpoint and display in header
- Content submission: added `content_type` (frontend) and stored in DB model

## Core Pillars
- Submissions and metadata (SoundCloud/YouTube/audio/video)
- Collection vs Queue model
  - Collection: entire library of approved submissions
  - Queue: ordered list of upcoming items for playback
- Algorithmic queue fill (random today, smarter rules later)
- Compiler and playout (FFmpeg + HLS)
- Branded experience (logo/colors/slate)

## Architecture
- Frontend: React + TypeScript, HLS.js video player, Auth with Supabase
- Backend: FastAPI, PostgreSQL (SQLAlchemy), Redis jobs
- Processing: yt-dlp for downloads, FFmpeg for transcode and HLS packaging
- Storage: Local filesystem (upgrade path to S3)

## Data Model (additions)
- (Future) day_schedule/schedule_slots for curated playout
- Track classification flags (booleans):
  - `is_music` (vs speech/talk)
  - `is_speech` (talk/interview/podcast)
  - `is_advert` (ad/promo/bumper)
  - `has_video` (true if original has meaningful video content)
  - `audio_only` (derived as `not has_video` but kept explicit for clarity)
  - Note: A Music Video Clip becomes `is_music=true` and `has_video=true`; during music hours we use audio-only presentation.
  - Admin override in UI/endpoint to change flags per track

## Flows
1) Submission
- User logs in via Supabase (Twitter) and submits URL
- Backend validates, extracts metadata, downloads audio/video
- If audio-only, render to video with slate during playout

2) Collection & Queueing (today)
- Collection: stored in DB (tracks table)
- Queue: kept in service memory (backed by Redis later)
- Queue Replenisher: maintains N upcoming items by randomly sampling from Collection while avoiding immediate repeats

3) Compilation/Playout (continuous)
- Playout Loop: when current track nears end, select next (from queue), render/package as needed, and seamlessly continue HLS output (target gap < 2s)
- Update current track state and rotate queue (pop front, replenish)

4) Playback
- Frontend video player points to /streams/stream.m3u8
- Poll current/queue endpoints for metadata (Now/Next)

## API Endpoints (current)
- Auth via Supabase JWT (bearer)
- Users: GET /api/v1/users, POST /api/v1/users
- Collection (Tracks): POST /api/v1/tracks/submit, GET /api/v1/tracks, GET /api/v1/tracks/{id}
- Queue: GET /api/v1/tracks/queue (preview), POST /api/v1/tracks/queue/random-next
- Stream: POST /api/v1/stream/start, GET /api/v1/stream/status, GET /api/v1/stream/current
- Admin: PATCH /api/v1/tracks/{id}/rotation (toggle `in_rotation`, admin only)

## New Work – 24/7 Non‑Stop Stream MVP (completed)
1) PlayoutService (background loop)
- Implement a long‑running `PlayoutService` that manages continuous playout:
  - `start()`, `stop()`, `status()` and an async `run_loop()`
  - In the loop: ensure queue has items, pop next, render audio→video if needed, clear old HLS segments, start FFmpeg HLS packaging, set `current_track`, await track completion window, then mark played and rotate
  - Accept small gaps initially; optimize later with pre‑rendering

2) Queue Replenisher (always‑on)
- Maintain queue length ≥ K (e.g., 10–20):
  - Periodically check `current_queue` length and call `update_current_queue()`
  - Optional `POST /api/v1/tracks/queue/replenish` for manual testing

3) Control Endpoints
- Extend Stream API with dev/test controls:
  - `POST /api/v1/stream/start-loop` – start `PlayoutService`
  - `POST /api/v1/stream/stop` – stop the loop
  - `GET /api/v1/stream/status` – include `{ running, hls_present, current_track_id }`

4) State & Persistence
- Persist minimal playout state for recovery:
  - `current_track_id`, last rotation time; recover on startup if recent, else select next
  - Continue recording plays via `PlayHistory`

5) Pre‑render Next (gap reduction)
- While current track is playing, pre‑render the next queued audio to MP4 in background so the next switch is fast

6) HLS Output Hygiene
- Before each new track, delete stale segments to ensure a fresh manifest
- Consider HLS tuning: `-hls_flags delete_segments+omit_endlist`, adjust `-hls_list_size`, `-hls_time`

7) Frontend UX Tweaks
- Show Now/Next with durations; auto‑refresh
- Add dev controls: Queue Random, Start Loop, Stop Loop

8) Robustness & Observability
- Structured logs around selection, render start/end, HLS start/end, and failures
- Simple watchdog: if manifest/segments stale for N seconds, restart current FFmpeg or skip to next

9) Tests
- Unit tests for selection/weighting (existing) and queue replenisher
- Loop orchestration tests using mocks for FFmpeg/render
- API tests for start/stop/status endpoints

10) Dev Ergonomics
- Update `start.sh` to: clear HLS, queue a few randoms, start playout, then wait for manifest (done)

## Remaining Work
- Deployment: broadcast.emergentvibe.com (DNS, TLS, reverse proxy)
- HLS/prerender tuning: optionally shorten `-hls_time`, trigger prerender earlier (at queue fill), and/or render two-ahead for smoother transitions
- Smarter curation: weighting by recency/submitter/tags; anti-repeat windows
- Admin UI polish: search/sort/pagination, better error states, dedicated `/admin` route guard
- Security: role-based admin (beyond username), rate limiting, audit log for rotation changes
- Monitoring/metrics: segment write rate, rotation times; expose via `/status` and logs; optional SSE/WebSocket for Now/Next
- Persistence/infra: optional Redis for queue state and jobs
- Tests: rotation PATCH endpoint, queue respects `in_rotation`, prerender behavior under edge cases

## Backlog – Channel/Playlist Ingestion
- **YouTube channel submission**:
  - **Model**: `ChannelSource` with provider=`youtube`, channel URL/ID, title, last_checked_at, status, error
  - **API**: add/list/remove channels; manual resync endpoint
  - **Poller**: periodic (e.g., every 30–60 min) fetch of recent uploads via `yt-dlp`/RSS; dedupe by `original_url`
  - **Ingestion**: for each new upload, create `Track` and enqueue download; store `platform=youtube`, link to channel
  - **Admin UI**: manage followed channels; show last sync time and errors

- **Spotify ingestion**:
  - **Scope**: accept Spotify artists and playlists ("channel" analog), and specific tracks
  - **Integration**: use Spotify Web API for metadata; for audio acquisition, prefer YouTube fallback or (future) direct playback if licensed
  - **Model**: extend `ChannelSource` to provider=`spotify` with artist/playlist IDs
  - **Poller**: new releases from followed artists and playlist deltas; dedupe to `Track`
  - **UI**: allow submitting Spotify artist/playlist URLs and individual track URLs

## Backlog – Categorization & Admin Controls
- Add classification flags to submission payload and admin edit form
- Auto-classify from platform metadata and heuristics (YouTube category/keywords, SoundCloud tags); allow manual override
- Filter/search by flags in Collection/Admin UI

## Spec – Daily Schedule Generator (UTC)
- **Timezone**: UTC for all schedule boundaries and slot times
- **Activation**: schedule auto-activates if valid (no manual approval step)
- **Duration**: generate exactly 24h; if exact fill is not possible, **underfill** and rely on keepalive HLS to cover small gaps
- **Segments**:
  - **Video hours** at 08:00, 13:00, 20:00 UTC (start of the hour). Eligible: items with `has_video=true` and `is_music=false` (i.e., non-music video content). No music during video hours.
  - All other hours are **music-only**. Eligible: items with `is_music=true` (regardless of `has_video`). If `has_video=true` (music video clip), present audio-only with thumbnail/title overlay.
- **Selection priorities**:
  - Prefer **unplayed** tracks first
  - Prefer **latest videos** (recency) and **least played** overall
  - Obey `in_rotation = true`
  - Avoid immediate repeats by artist/channel (min spacing window)
- **Implementation sketch**:
  - Build 24 hourly blocks; for 08/13/20 UTC, select only `Video` category; for other hours, select from `Music` + `MusicVideoClip` and render MV clips as audio+thumbnail.
  - Within a block, fill sequentially using a scoring function combining: `never_played > recency (boost latest) > inverse_play_count > random_jitter`, with additional boost for recent `Video` in video hours.
  - Stop when hour budget reached; allow slight underfill per hour and per day
  - Persist to `day_schedule` + `schedule_slots` with `status=ready` then auto-activate (set `active`/current)

## Streaming/Encoding – Video Handling
- **Video inputs**: full video files (YouTube) should be passed through or transcoded to target HLS profile
- **Audio-only inputs**: render to branded video (existing), used especially for music-only hours
- **MusicVideoClip in music hours**: extract/play audio only and display thumbnail/title overlay; do not present full video
- **HLS packaging**: continue single-bitrate for now; consider ladder later
- **Gap control**: keep prerendering for audio; consider prerender for first item of each video hour
- **Validation**: ensure segments are present for the active hour; on failure, fallback to queue/keepalive

## Admin Panel (Next)
- Access control
  - Only show Admin UI to the authenticated user with username `emergentvibe` (server-enforced)
  - Frontend route `/admin` hidden unless `session.user.user_metadata.user_name === 'emergentvibe'`
- Data model
  - Add boolean `in_rotation` on `Track` (default: true)
- Backend
  - GET tracks includes `in_rotation`
  - PATCH `/api/v1/tracks/{id}/rotation` body `{ in_rotation: bool }` (authz: username == emergentvibe)
- Queue logic
  - Update selection to only consider tracks where `in_rotation = true`
- Frontend Admin UI
  - Table of collection (title, artist, platform, duration, in_rotation)
  - Checkbox per row toggles inclusion via PATCH; optimistic UI update
  - Optional: search by title/artist, basic sort by created/date
- Security
  - All admin endpoints verify `current_user.username == 'emergentvibe'` on the server

## Background Jobs
- (Future) prepare/compile/rotate jobs for scheduled playout

## Dependencies
- FFmpeg available in backend image
- yt-dlp installed

## Branding
- Palette: pink, orange, light blue, purple
- Logo wired (favicon + header)
- Default slate at backend/media/branding/slate.png

## Milestones
1) MVP (Completed)
- Auth, submission, random queue, HLS playout, branding, basic UI, tests

2) 24/7 Playout (Completed)
- Queue replenisher service and continuous playout loop
- Persist current/plays; accurate Now/Next API
- Minimized gaps via prerender; keepalive for empties

3) Smarter Curation (Planned)
- Weighting by recency/submitter, tag filters, basic moderation controls

4) Admin/UX Polish (Planned)
- Queue controls (queue random, skip), admin list/removal, better errors/metrics

## Risks & Mitigations
- Rights/DMCA: maintain takedown process and audit trail
- Compile time: pre-normalize assets and parallelize
- Sheet schema drift: use stable columns and validation

## Success Metrics
- Stream uptime and latency
- Successful submissions per day
- Viewer engagement duration

