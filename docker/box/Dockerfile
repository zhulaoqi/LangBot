# glibc Node so the sandbox can run npx/npm MCP servers. The musl build from
# node:22-alpine cannot run on this Debian base.
FROM node:22-bookworm-slim AS node-runtime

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
    && ln -sfn ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && python3 --version && node --version && npm --version && npx --version && uv --version && uvx --version

EXPOSE 5410
CMD ["bash", "-c", "$APP_HOME/start.sh"]
