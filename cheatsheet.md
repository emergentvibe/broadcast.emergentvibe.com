## Emergent Vibe TV – Dev Cheatsheet

### Core lifecycle
- Start all services
```bash
./start.sh
```

- Stop services
```bash
docker-compose down
```

- Stop containers without removing them
```bash
docker-compose stop
```

- Stop only the playout loop (keep stack running)
```bash
curl -s -X POST http://localhost:8000/api/v1/stream/stop | jq
```

- Full cleanup (STOP + remove volumes; destructive)
```bash
docker-compose down -v
```

- Restart all or a single service
```bash
docker-compose restart
docker-compose restart backend
docker-compose restart frontend
```

- View logs
```bash
docker-compose logs | tail -n 200
docker-compose logs backend | tail -n 200
docker-compose logs frontend | tail -n 200
```

### Backend health and status
- Health
```bash
curl -s http://localhost:8000/health | jq
```

- Stream status (HLS manifest presence)
```bash
curl -s http://localhost:8000/api/v1/stream/status | jq
```

### Queue and playout
- Queue a random submission to play next
```bash
curl -s -X POST http://localhost:8000/api/v1/tracks/queue/random-next | jq
```

- Start the stream for the next queued track
```bash
curl -s -X POST http://localhost:8000/api/v1/stream/start | jq
```

- Clear old HLS segments (forces fresh manifest)
```bash
docker-compose exec backend sh -lc "rm -f media/streams/*"
```

### Frontend
- Dev server runs at
```text
http://localhost:3000
```

### Tests (backend)
```bash
docker-compose exec backend sh -lc "pytest -q"
```

### Useful one-liners
- Tail live logs
```bash
docker-compose logs -f backend
```

- Rebuild frontend image (after deps change)
```bash
docker-compose build frontend && docker-compose restart frontend
```


