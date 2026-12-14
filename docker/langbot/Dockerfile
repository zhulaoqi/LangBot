FROM node:22-alpine AS web

ARG NPM_REGISTRY_URL=https://registry.npmjs.org/
WORKDIR /web
COPY web/package.json web/pnpm-lock.yaml ./
RUN npm install -g pnpm@8.9.2 --registry "${NPM_REGISTRY_URL}" \
    && pnpm config set registry "${NPM_REGISTRY_URL}" \
    && pnpm install --frozen-lockfile
COPY web/ ./
RUN pnpm exec vite build

FROM node:24-alpine AS docs

ARG NPM_REGISTRY_URL=https://registry.npmjs.org/
WORKDIR /docs
COPY docs/package.json docs/package-lock.json ./
RUN npm ci --registry "${NPM_REGISTRY_URL}"
COPY docs/ ./
ENV DOCS_LINK_ORIGIN=
RUN npm run build

FROM 172.30.10.185:15000/common/python:3.13-slim

ARG PYPI_INDEX_URL=https://pypi.org/simple
ENV APP_HOME /dianyi/app/langbot
ENV PATH="${APP_HOME}/.venv/bin:$PATH"

WORKDIR $APP_HOME
COPY pyproject.toml uv.lock README.md LICENSE main.py ./
COPY sdk ./sdk
COPY src ./src
COPY --from=web /web/dist ./web/dist
COPY --from=docs /docs/dist/public ./docs/dist/public
COPY docker/langbot/start.sh $APP_HOME/start.sh
RUN pip install --no-cache-dir --index-url "${PYPI_INDEX_URL}" uv \
    && uv sync --frozen --no-dev --default-index "${PYPI_INDEX_URL}" \
    && chmod 755 $APP_HOME/start.sh

# Voice messages are transcoded in this process, not in the box image.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && ffmpeg -version

EXPOSE 5300
CMD ["bash", "-c", "$APP_HOME/start.sh"]
