"""Load the company Apollo namespace into this process.

App id is ``LangBot``, namespace ``application``, cluster ``default``.
``LANGBOT_APOLLO_ENV=dev`` reads the test meta server. ``pro`` reads production.
Both require ``APOLLO_ACCESS_KEY_SECRET`` and sign the config request with
Apollo's access-key header. A variable already present in the environment is
left as-is. Unset, ``off`` and ``local`` skip Apollo.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

APP_ID = 'LangBot'
NAMESPACE = 'application'
CLUSTER = 'default'
METAS = {
    'dev': 'http://172.30.10.48:8080',
    'pro': 'http://confcenter.spellso.com',
}
_TIMEOUT_SECONDS = 5
_loaded = False


def load_apollo() -> None:
    """Fetch Apollo once when ``LANGBOT_APOLLO_ENV`` selects DEV or PRO."""

    global _loaded
    if _loaded:
        return
    selected = _selection()
    if selected is None:
        return
    _access_key()
    meta = METAS[selected]
    try:
        configurations = _configurations(meta)
    except (URLError, TimeoutError, OSError, ValueError) as error:
        raise RuntimeError(f'无法从 Apollo 读取 {APP_ID}/{NAMESPACE}（{selected}）') from error
    for key, value in configurations.items():
        if not key or key in os.environ or not isinstance(value, str):
            continue
        os.environ[key] = value
    _loaded = True


def reset_for_tests() -> None:
    """Allow another load in the same process. Tests only."""

    global _loaded
    _loaded = False


def _selection() -> str | None:
    raw = os.environ.get('LANGBOT_APOLLO_ENV', '').strip().lower()
    if raw in ('', 'off', 'local'):
        return None
    if raw in ('test', 'fat'):
        raw = 'dev'
    if raw in ('prod', 'production'):
        raw = 'pro'
    if raw not in METAS:
        raise RuntimeError('LANGBOT_APOLLO_ENV 只能是 dev 或 pro')
    return raw


def _configurations(meta: str) -> dict[str, str]:
    services = _get_json(_meta_url(meta) + '/services/config', '')
    if not isinstance(services, list) or not services:
        raise ValueError('config service list is empty')
    homepage = ''
    for item in services:
        if isinstance(item, dict) and isinstance(item.get('homepageUrl'), str):
            homepage = item['homepageUrl']
            break
    if not homepage:
        raise ValueError('config service homepage missing')
    secret = _access_key()
    payload = _get_json(
        homepage.rstrip('/') + f'/configs/{APP_ID}/{CLUSTER}/{NAMESPACE}',
        secret,
    )
    configurations = payload.get('configurations') if isinstance(payload, dict) else None
    if not isinstance(configurations, dict):
        raise ValueError('configurations missing')
    return {str(key): value for key, value in configurations.items() if isinstance(value, str)}


def _meta_url(meta: str) -> str:
    if meta.startswith('http://') or meta.startswith('https://'):
        return meta.rstrip('/')
    return 'http://' + meta.rstrip('/')


def _access_key() -> str:
    secret = os.environ.get('APOLLO_ACCESS_KEY_SECRET', '').strip()
    if not secret:
        raise RuntimeError('读取 Apollo 需要环境变量 APOLLO_ACCESS_KEY_SECRET')
    return secret


def _get_json(url: str, secret: str) -> object:
    if secret and '/configs/' in urlsplit(url).path:
        request = Request(url, headers=_sign_headers(url, secret))
        opener = urlopen(request, timeout=_TIMEOUT_SECONDS)
    else:
        opener = urlopen(url, timeout=_TIMEOUT_SECONDS)
    with opener as response:
        body = response.read().decode('utf-8')
    return json.loads(body)


def _sign_headers(url: str, secret: str) -> dict[str, str]:
    """Apollo access key: Timestamp + HMAC-SHA1(timestamp + newline + path?query)."""

    timestamp = str(int(time.time() * 1000))
    parts = urlsplit(url)
    path = parts.path or '/'
    if parts.query:
        path = f'{path}?{parts.query}'
    digest = hmac.new(secret.encode('utf-8'), f'{timestamp}\n{path}'.encode('utf-8'), hashlib.sha1).digest()
    signature = base64.b64encode(digest).decode('ascii')
    return {'Authorization': f'Apollo {APP_ID}:{signature}', 'Timestamp': timestamp}


def main() -> None:
    """Load Apollo, then replace this process with the real component command."""

    load_apollo()
    argv = sys.argv[1:]
    if argv and argv[0] == '--':
        argv = argv[1:]
    if not argv:
        return
    os.execvp(argv[0], argv)


if __name__ == '__main__':
    main()
