#!/bin/bash
cd "$(dirname "$0")/../.."
echo "[INFO] $(date '+%Y-%m-%d %H:%M:%S') build langbot-doc"
test -f docs/package.json
test -f docker/langbot-doc/Dockerfile
test -f docker/langbot-doc/nginx.conf
