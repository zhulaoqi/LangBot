"""Resolve /docs either from files shipped with this image or an optional upstream."""

from __future__ import annotations

import os


def docs_proxy_target(upstream: str, request_path: str, query: str = '') -> str:
    """Build an upstream URL for a browser request under /docs."""

    base = upstream.strip().rstrip('/')
    path = request_path if request_path.startswith('/docs') else f'/docs/{request_path.lstrip("/")}'
    if path != '/docs' and not path.startswith('/docs/'):
        path = '/docs'
    target = f'{base}{path}'
    if query:
        target = f'{target}?{query}'
    return target


def local_docs_root() -> str:
    """Return the built documentation directory when this image contains it."""

    candidate = 'docs/dist/public'
    if os.path.isdir(candidate):
        return candidate
    return ''


def resolve_docs_file(root: str, request_path: str) -> str | None:
    """Map a /docs URL onto a file inside the built documentation tree."""

    relative = request_path[len('/docs') :] if request_path.startswith('/docs') else request_path
    relative = relative.strip('/')
    if relative.startswith('..') or '/..' in f'/{relative}':
        return None
    base = os.path.realpath(root)
    candidates = ['index.html'] if not relative else [relative, f'{relative}.html', os.path.join(relative, 'index.html')]
    for candidate in candidates:
        full = os.path.realpath(os.path.join(base, candidate))
        if os.path.commonpath((base, full)) != base:
            continue
        if os.path.isfile(full):
            return full
    return None
