#!/bin/bash
set -euo pipefail

# Emergent Vibe Radio Startup Script
echo "🎵 Starting Emergent Vibe broadcast..."

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is required but not installed. Please install Docker first."
    exit 1
fi

# Detect Docker Compose CLI (docker compose v2 or docker-compose v1)
if docker compose version >/dev/null 2>&1; then
    COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
    COMPOSE="docker-compose"
else
    echo "❌ Docker Compose is required but not installed. Please install Docker Desktop or docker-compose."
    exit 1
fi

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp env.example .env
    echo "✅ .env file created. You may want to customize it."
fi

# Create media directories
echo "📁 Creating media directories..."
mkdir -p media/downloads media/streams media/branding media/sources

# Start services
echo "🚀 Starting Docker services..."
$COMPOSE up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 10

# Check if backend is ready
echo "🔍 Checking backend health..."
max_attempts=30
attempt=0

while [ $attempt -lt $max_attempts ]; do
    if curl -s http://localhost:8000/health > /dev/null; then
        echo "✅ Backend is ready!"
        break
    else
        echo "⏳ Waiting for backend... (attempt $((attempt + 1))/$max_attempts)"
        sleep 2
        attempt=$((attempt + 1))
    fi
done

if [ $attempt -eq $max_attempts ]; then
    echo "❌ Backend failed to start. Check logs with: $COMPOSE logs backend"
    exit 1
fi

# Create a test user if no users exist
echo "👤 Setting up test user..."
API_URL=${API_URL:-http://localhost:8000}
user_response=$(curl -s "$API_URL/api/v1/users" || echo "[]")
if echo "$user_response" | grep -q '"id"'; then
    echo "✅ Users already exist, skipping user creation."
else
    echo "📝 Creating test user..."
    if curl -s -X POST "$API_URL/api/v1/users" \
      -H "Content-Type: application/json" \
      -d '{"username": "tpot_dj", "email": "dj@tpot.radio"}' > /dev/null; then
        echo "✅ Test user 'tpot_dj' created successfully!"
    else
        echo "⚠️  Failed to create test user, but you can create one manually later."
    fi
fi

# Prepare and start the streaming service
echo "🧹 Clearing old HLS segments..."
$COMPOSE exec -T backend sh -lc "rm -f media/streams/*" >/dev/null 2>&1 || true

echo "🎲 Queueing a few random tracks..."
for i in 1 2 3; do
  curl -s -X POST "$API_URL/api/v1/tracks/queue/random-next" > /dev/null || true
done

echo "🎵 Starting continuous playout loop..."
curl -s -X POST "$API_URL/api/v1/stream/start-loop" > /dev/null || true

echo "⏳ Waiting for playout loop and HLS manifest..."
attempt=0
max_attempts=30
while [ $attempt -lt $max_attempts ]; do
  resp=$(curl -s "$API_URL/api/v1/stream/status" || true)
  running=$(echo "$resp" | grep -o '"running":\(true\|false\)' | head -n1 | cut -d: -f2 || true)
  hls=$(echo "$resp" | grep -o '"hls_present":\(true\|false\)' | head -n1 | cut -d: -f2 || true)
  if [ "$running" = "true" ] && [ "$hls" = "true" ]; then
    echo "✅ Playout loop running and HLS ready at /streams/stream.m3u8"
    break
  fi
  sleep 1
  attempt=$((attempt+1))
done

if [ $attempt -ge $max_attempts ]; then
  echo "⚠️  HLS not ready yet. Current status:"
  echo "$resp"
  echo "You can check logs: $COMPOSE logs backend | tail -n 200"
fi

echo ""
echo "🎉 TPOT Radio is ready!"
echo ""
echo "🌐 Frontend: http://localhost:3000"
echo "🔧 Backend API: http://localhost:8000"
echo "📚 API Docs: http://localhost:8000/docs"
echo ""
echo "📋 Quick start:"
echo "  1. Open http://localhost:3000 in your browser"
echo "  2. Submit a SoundCloud or YouTube URL"
echo "  3. Enjoy your collaborative radio station!"
echo ""
echo "🛠️  Management commands:"
echo "  • View logs: $COMPOSE logs"
echo "  • Stop services: $COMPOSE down"
echo "  • Restart: $COMPOSE restart"
echo ""

# Show current status
echo "📊 Current status:"
echo "$( $COMPOSE ps )"

