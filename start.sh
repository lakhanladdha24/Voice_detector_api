#!/bin/bash

# Kill any existing processes on port 8001
lsof -ti:8001 | xargs kill -9 2>/dev/null

echo "========================================="
echo "   🚀 Starting Voice Detector API..."
echo "========================================="

# 1. Start the API Server in the background
echo "[1/3] Starting Uvicorn Server..."
nohup uvicorn app:app --port 8001 --host 0.0.0.0 > server.log 2>&1 &
SERVER_PID=$!

# Wait for server to initialize
sleep 3

# 2. Start Tunnel (Try Cloudflare first, then LocalTunnel)
echo "[2/3] Establishing Public Tunnel..."

if command -v cloudflared &> /dev/null; then
    # Use Cloudflare Tunnel
    nohup cloudflared tunnel --url http://localhost:8001 > tunnel.log 2>&1 &
    TUNNEL_PID=$!
    sleep 8
    
    # Extract URL
    TUNNEL_URL=$(grep -o 'https://.*\.trycloudflare.com' tunnel.log | head -n 1)
    
    echo "========================================="
    echo "✅ API IS LIVE!"
    echo "-----------------------------------------"
    echo "🔗 Public URL: $TUNNEL_URL"
    echo "📄 Docs:       $TUNNEL_URL/docs"
    echo "🔑 API Key:    my_super_secret_key"
    echo "========================================="
    
else
    # Fallback to LocalTunnel (requires Node.js/npx)
    echo "⚠️  'cloudflared' not found. Using 'localtunnel'..."
    nohup npx localtunnel --port 8001 > tunnel.log 2>&1 &
    TUNNEL_PID=$!
    sleep 5
    
    # Extract URL and IP
    TUNNEL_URL=$(grep -o 'https://.*\.loca.lt' tunnel.log | head -n 1)
    SERVER_IP=$(curl -s ipv4.icanhazip.com)
    
    echo "========================================="
    echo "✅ API IS LIVE!"
    echo "-----------------------------------------"
    echo "🔗 Public URL: $TUNNEL_URL"
    echo "🔑 Password:   $SERVER_IP"
    echo "========================================="
fi

echo "Press [CTRL+C] to stop the server and tunnel."

# Cleanup on exit
trap "kill $SERVER_PID $TUNNEL_PID" EXIT

# Keep script running
wait
