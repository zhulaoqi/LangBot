#!/bin/bash
LOGS_DIR="/docker/log/$HOSTIP"
mkdir -p "$LOGS_DIR" /dianyi/
ln -sfn "$LOGS_DIR" /dianyi/log

case "${PROFILE:-test-ali}" in
  prod|PRO|pro|prod-ali) export LANGBOT_APOLLO_ENV=pro ;;
  *) export LANGBOT_APOLLO_ENV=dev ;;
esac

cd /dianyi/app/langbot-plugin-runtime
exec python -m langbot.pkg.apollo -- uv run --no-sync -m langbot_plugin.cli.__init__ rt
