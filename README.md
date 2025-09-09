# Emergent Vibe TV 📺

A 24/7 community station where users submit SoundCloud/YouTube links (collection), a queue is auto‑filled (random for now), and a continuous HLS video stream plays on the web.

## Features

- 🔐 **Supabase Auth**: Login with Twitter, bearer token to submit
- 🎵 **Submissions**: SoundCloud/YouTube metadata + download via yt‑dlp
- 📚 **Collection & Queue**: Library of submissions and an auto‑filled queue (random today)
- 🎥 **Video Stream**: HLS; audio‑only tracks render to video showing cover/thumbnail above the title
- 📋 **Now/Next**: Current track and queue preview in the UI
- 🎨 **Branding**: Site logo, colors, favicon

## Quick Start

### Prerequisites

- Docker and Docker Compose
- FFmpeg (for local development)

### Running with Docker

1. Clone the repository:
```bash
git clone <repository-url>
cd tpot_radio
```

2. Copy environment file:
```bash
cp env.example .env
```

3. Ensure `.env` has a local DB URL (Compose Postgres):
```env
DATABASE_URL=postgresql://tpot_radio:password@db:5432/tpot_radio
```

4. Start everything (creates media dirs, waits for backend, queues random, starts stream):
```bash
./start.sh
```

5. Open your browser:
```text
http://localhost:3000
```

### Manual Development Setup

#### Backend Setup

```bash
cd backend
pip install -r requirements.txt

# Ensure PostgreSQL is running and DATABASE_URL is set

# Start the API server
uvicorn app.main:app --reload
```

#### Frontend Setup

```bash
cd frontend
npm install
npm start
```

## API Endpoints

### Users
- `POST /api/v1/users` - Create or return the authenticated user
- `GET /api/v1/users` - List all users
- `GET /api/v1/users/{id}` - Get user by ID

### Tracks (Collection) and Queue
- `POST /api/v1/tracks/submit` - Submit a new track (SoundCloud/YouTube)
- `GET /api/v1/tracks` - List tracks
- `GET /api/v1/tracks/{id}` - Get track by ID
- `GET /api/v1/tracks/queue` - Get upcoming queue preview
- `POST /api/v1/tracks/queue/random-next` - Queue a random track next

### Streaming
- Static HLS: `GET /streams/stream.m3u8`
- Current track: `GET /api/v1/stream/current`
- Stream status: `GET /api/v1/stream/status`
- Start playout: `POST /api/v1/stream/start`

## Architecture

### Technology Stack
- **Backend**: FastAPI + SQLAlchemy + PostgreSQL
- **Frontend**: React + TypeScript + HLS.js
- **Processing**: yt-dlp + FFmpeg
- **Streaming**: HLS (HTTP Live Streaming)
- **Queue Management**: In-memory (Redis later)

### Project Structure
```
tpot_radio/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── api/            # API routes
│   │   ├── core/           # Configuration & database
│   │   ├── models/         # SQLAlchemy models
│   │   └── services/       # Business logic
│   └── requirements.txt
├── frontend/               # React frontend
│   ├── src/
│   │   ├── components/     # React components
│   │   └── services/       # API services
│   └── package.json
├── media/                  # Runtime media
│   ├── downloads/         # Downloaded audio
│   ├── branding/          # Slate (logo) used for audio→video
│   └── streams/           # HLS segments and manifest
├── cheatsheet.md          # Common dev commands
└── docker-compose.yml
```

## Configuration

Key environment variables (see `env.example`):

- `DATABASE_URL` - PostgreSQL connection string
- `REDIS_URL` - Redis connection string
- `MAX_DURATION_SECONDS` - Maximum track length (default: 600s)
- `DOWNLOAD_PATH` - Where to store downloaded files
- `STREAM_PATH` - Where to store HLS segments
- `SUPABASE_URL`, `SUPABASE_AUDIENCE`, `SUPABASE_ANON_KEY` - Supabase auth

Tip: In Docker, the local DB host must be `db` (not `localhost`).

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

MIT License - see LICENSE file for details.

## Troubleshooting

### Common Issues

1. **Database connection refused**: In Docker, use `@db:5432` in `DATABASE_URL`, not `@localhost`.
2. **HLS 404/500**: Start playout, then wait a few seconds for segments. Clear old HLS (`rm -f media/streams/*`) and restart.
3. **Auth errors**: Ensure Supabase env vars are set; login before submitting.
4. **Proxy issues**: All frontend fetches should be relative (`/api/...`) so CRA proxy forwards to backend.

Also see `cheatsheet.md` for common commands.

## Roadmap (Snapshot)

- [x] Supabase auth, submissions, random queue, HLS playout
- [x] Branding, smaller in‑stream logo, cheatsheet, improved start.sh
- [x] Backend tests (submit, queue, playout)
- [x] Continuous auto‑advance playout (24/7 loop)
- [ ] Smarter queueing (weights, anti‑repeat window, tags)
- [ ] Admin/UX controls (queue random, skip, remove)
- [ ] Monitoring/metrics; optional SSE/WebSocket for Now/Next

See `dev-plan.md` for detailed plan and status.

