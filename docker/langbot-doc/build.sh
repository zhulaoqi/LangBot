#!/bin/bash
cd "$(dirname "$0")/../.."
echo "[INFO] $(date '+%Y-%m-%d %H:%M:%S') build langbot-doc"
docker build -f docker/langbot-doc/Dockerfile -t langbot-doc:latest .
