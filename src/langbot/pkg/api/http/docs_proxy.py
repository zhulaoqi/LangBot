"""Same-origin /docs proxy target for the separate documentation site."""

from __future__ import annotations


def docs_proxy_target(upstream: str, request_path: str, query: str = '') -> str:
    """Build the documentation site URL for a browser request under /docs."""

    base = upstream.strip().rstrip('/')
    path = request_path if request_path.startswith('/docs') else f'/docs/{request_path.lstrip("/")}'
    if path != '/docs' and not path.startswith('/docs/'):
        path = '/docs'
    target = f'{base}{path}'
    if query:
        target = f'{target}?{query}'
    return target
