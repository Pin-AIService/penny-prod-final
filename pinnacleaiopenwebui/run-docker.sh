#!/bin/bash

# Build and run Open WebUI with custom ports
# Frontend: http://localhost:3001
# Backend API: http://localhost:8079

echo "Building Open WebUI Docker container..."
docker build -t open-webui:latest .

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

echo "Open WebUI is now running!"
echo "Frontend: http://localhost:3001"
echo "Backend API: http://localhost:8079"
echo ""
echo "To stop the container: docker stop open-webui"
echo "To remove the container: docker rm open-webui" 