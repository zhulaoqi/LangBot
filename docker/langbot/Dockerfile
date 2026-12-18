FROM node:22-alpine AS web

ARG NPM_REGISTRY_URL=https://registry.npmjs.org/
WORKDIR /web
COPY web/package.json web/pnpm-lock.yaml ./
RUN npm install -g pnpm@8.9.2 --registry "${NPM_REGISTRY_URL}" \
    && pnpm config set registry "${NPM_REGISTRY_URL}" \
    && pnpm install --frozen-lockfile
COPY web/ ./
RUN pnpm exec vite build

FROM 172.30.10.185:15000/common/python:3.13-slim

ARG PYPI_INDEX_URL=https://pypi.org/simple
ENV APP_HOME=/dianyi/app/langbot
ENV PATH="${APP_HOME}/.venv/bin:$PATH"

# System packages change far less often than application code. Keep them in
# the first layers so a source or frontend edit does not reinstall them.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && ffmpeg -version

WORKDIR $APP_HOME

# Dependency inputs only. sdk is the path source of langbot-plugin.
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY sdk ./sdk
RUN pip install --no-cache-dir --index-url "${PYPI_INDEX_URL}" uv \
    && uv sync --frozen --no-dev --no-install-project --default-index "${PYPI_INDEX_URL}"

# Installing the project itself is a separate layer. A lockfile hit stays
# cached when only src or main.py changes.
COPY src ./src
COPY plugins ./plugins
COPY main.py ./
RUN uv sync --frozen --no-dev --default-index "${PYPI_INDEX_URL}"

# Frontend output and the entry script sit last. Rebuilding the web stage
# must not rerun apt-get or the dependency sync above.
COPY --from=web /web/dist ./web/dist
COPY docker/langbot/start.sh $APP_HOME/start.sh
RUN chmod 755 $APP_HOME/start.sh

EXPOSE 5300
CMD ["bash", "-c", "$APP_HOME/start.sh"]
