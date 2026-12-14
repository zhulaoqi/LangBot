# glibc Node so the sandbox can run npx/npm MCP servers. The musl build from
# node:22-alpine cannot run on this Debian base.
FROM node:22-bookworm-slim AS node-runtime

# Build nsjail on the same Debian as the runtime image so the binary and its
# shared libraries match. BOX__BACKEND=local uses this when no Docker socket
# is mounted.
FROM 172.30.10.185:15000/common/python:3.13-slim AS nsjail-build

ARG NSJAIL_VERSION=3.6

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates git build-essential \
        autoconf bison flex libtool pkg-config \
        protobuf-compiler libprotobuf-dev libnl-route-3-dev \
    && git clone --depth 1 --branch "${NSJAIL_VERSION}" https://github.com/google/nsjail.git /nsjail \
    && make -C /nsjail \
    && install -m 0755 /nsjail/nsjail /usr/local/bin/nsjail \
    && rm -rf /var/lib/apt/lists/*

FROM 172.30.10.185:15000/common/python:3.13-slim

ARG PYPI_INDEX_URL=https://pypi.org/simple
ENV APP_HOME /dianyi/app/langbot-box
ENV PATH="${APP_HOME}/.venv/bin:$PATH"

WORKDIR $APP_HOME
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY sdk ./sdk
COPY src ./src
COPY docker/box/start.sh $APP_HOME/start.sh
RUN pip install --no-cache-dir --index-url "${PYPI_INDEX_URL}" uv \
    && uv sync --frozen --no-dev --default-index "${PYPI_INDEX_URL}" \
    && chmod 755 $APP_HOME/start.sh

# /usr/local is inside the /usr tree that the nsjail sandbox bind-mounts.
# uv and uvx come from the pip install above and are already on PATH.
COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=node-runtime /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -sfn ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -sfn ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

COPY --from=nsjail-build /usr/local/bin/nsjail /usr/local/bin/nsjail
# Bookworm names the library libprotobuf32; Trixie names it libprotobuf32t64.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libnl-route-3-200 \
    && (apt-get install -y --no-install-recommends libprotobuf32t64 \
        || apt-get install -y --no-install-recommends libprotobuf32) \
    && rm -rf /var/lib/apt/lists/* \
    && python3 --version && node --version && npm --version && npx --version \
    && uv --version && uvx --version && nsjail --help >/dev/null

EXPOSE 5410
CMD ["bash", "-c", "$APP_HOME/start.sh"]
