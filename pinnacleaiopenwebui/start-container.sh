#!/bin/bash

# Stop and remove existing container if it exists
echo "Stopping existing container if running..."
docker stop open-webui 2>/dev/null || true
docker rm open-webui 2>/dev/null || true

# Start the container with custom ports
echo "Starting Open WebUI container..."
docker run -d \
  --name open-webui \
  -p 3001:8080 \
  -p 8079:8079 \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e WEBUI_SECRET_KEY= \
  -e PORT=8080 \
  -e WEBUI_API_PORT=8079 \
  --restart unless-stopped \
  open-webui:latest

echo ""
echo "✅ Open WebUI container started successfully!"
echo "🌐 Frontend: http://localhost:3001"
echo "🔧 Backend API: http://localhost:8079"
echo ""
echo "📋 Useful commands:"
echo "   View logs: docker logs -f open-webui"
echo "   Stop container: docker stop open-webui"
echo "   Remove container: docker rm open-webui"
echo "   Restart container: docker restart open-webui" 