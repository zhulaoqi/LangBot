"""Feishu enterprise OAuth for the WebUI.

The app secret stays in Apollo. The browser only receives the authorize URL
and, after the callback, a LangBot session token.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
import typing
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

AUTHORIZE_URL = 'https://accounts.feishu.cn/open-apis/authen/v1/authorize'
APP_TOKEN_URL = 'https://open.feishu.cn/open-apis/auth/v3/app_access_token/internal'
USER_TOKEN_URL = 'https://open.feishu.cn/open-apis/authen/v2/oauth/token'
USER_INFO_URL = 'https://open.feishu.cn/open-apis/authen/v1/user_info'
_STATE_TTL_SECONDS = 600
_TIMEOUT_SECONDS = 10


class FeishuLoginError(Exception):
    """Feishu rejected the login or the deployment is not configured."""


def feishu_config(ap: typing.Any) -> dict[str, str]:
    data = getattr(getattr(ap, 'instance_config', None), 'data', {}) or {}
    section = data.get('feishu', {}) if isinstance(data.get('feishu'), dict) else {}
    return {
        'enabled': str(section.get('enabled', '')).strip().lower(),
        'app_id': str(section.get('app_id', '') or '').strip(),
        'app_secret': str(section.get('app_secret', '') or '').strip(),
    }


def feishu_enabled(ap: typing.Any) -> bool:
    config = feishu_config(ap)
    return bool(config['app_id'] and config['app_secret']) and config['enabled'] not in {'false', '0', 'off'}


def public_origin(ap: typing.Any) -> str:
    data = getattr(getattr(ap, 'instance_config', None), 'data', {}) or {}
    api = data.get('api', {}) if isinstance(data.get('api'), dict) else {}
    for key in ('webui_url', 'webhook_prefix'):
        candidate = str(api.get(key, '') or '').strip().rstrip('/')
        if candidate.startswith('http://') or candidate.startswith('https://'):
            return candidate
    port = api.get('port', 5300)
    return f'http://127.0.0.1:{port}'


def callback_url(ap: typing.Any) -> str:
    return public_origin(ap) + '/api/v1/user/feishu/callback'


def _signing_key(ap: typing.Any) -> str:
    secret = feishu_config(ap)['app_secret']
    if not secret:
        raise FeishuLoginError('Feishu login is not configured')
    return secret


def make_state(ap: typing.Any) -> str:
    issued_at = str(int(time.time()))
    nonce = secrets.token_urlsafe(18)
    payload = f'{issued_at}.{nonce}'
    signature = hmac.new(_signing_key(ap).encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f'{payload}.{signature}'


def verify_state(ap: typing.Any, state: str) -> None:
    parts = (state or '').split('.')
    if len(parts) != 3:
        raise FeishuLoginError('Invalid Feishu login state')
    issued_at, nonce, signature = parts
    payload = f'{issued_at}.{nonce}'
    expected = hmac.new(_signing_key(ap).encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise FeishuLoginError('Invalid Feishu login state')
    try:
        issued = int(issued_at)
    except ValueError as error:
        raise FeishuLoginError('Invalid Feishu login state') from error
    if abs(int(time.time()) - issued) > _STATE_TTL_SECONDS:
        raise FeishuLoginError('Feishu login expired, try again')


def authorize_url(ap: typing.Any) -> str:
    if not feishu_enabled(ap):
        raise FeishuLoginError('Feishu login is not configured')
    query = urlencode(
        {
            'client_id': feishu_config(ap)['app_id'],
            'redirect_uri': callback_url(ap),
            'response_type': 'code',
            'state': make_state(ap),
        }
    )
    return f'{AUTHORIZE_URL}?{query}'


def _request_json(url: str, *, body: dict | None = None, bearer: str = '') -> dict:
    headers = {'Content-Type': 'application/json; charset=utf-8'}
    if bearer:
        headers['Authorization'] = f'Bearer {bearer}'
    data = None if body is None else json.dumps(body).encode()
    request = Request(url, data=data, headers=headers, method='POST' if body is not None else 'GET')
    try:
        with urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode())
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as error:
        raise FeishuLoginError('Feishu request failed') from error
    if not isinstance(payload, dict):
        raise FeishuLoginError('Feishu response was not an object')
    code = payload.get('code', 0)
    if code not in (0, None):
        raise FeishuLoginError('Feishu rejected the login')
    return payload


def exchange_profile(ap: typing.Any, code: str) -> dict[str, str]:
    config = feishu_config(ap)
    app_token_payload = _request_json(
        APP_TOKEN_URL,
        body={'app_id': config['app_id'], 'app_secret': config['app_secret']},
    )
    app_access_token = str(app_token_payload.get('app_access_token') or '').strip()
    if not app_access_token:
        raise FeishuLoginError('Feishu app token missing')

    user_token_payload = _request_json(
        USER_TOKEN_URL,
        body={
            'grant_type': 'authorization_code',
            'client_id': config['app_id'],
            'client_secret': config['app_secret'],
            'code': code,
            'redirect_uri': callback_url(ap),
        },
        bearer=app_access_token,
    )
    access_token = str(user_token_payload.get('access_token') or '').strip()
    if not access_token:
        raise FeishuLoginError('Feishu user token missing')

    info_payload = _request_json(USER_INFO_URL, bearer=access_token)
    data = info_payload.get('data') if isinstance(info_payload.get('data'), dict) else info_payload
    if not isinstance(data, dict):
        raise FeishuLoginError('Feishu user profile missing')
    open_id = str(data.get('open_id') or '').strip()
    if not open_id:
        raise FeishuLoginError('Feishu user profile missing')
    email = str(data.get('enterprise_email') or data.get('email') or '').strip()
    return {
        'open_id': open_id,
        'union_id': str(data.get('union_id') or '').strip(),
        'tenant_key': str(data.get('tenant_key') or '').strip(),
        'name': str(data.get('name') or data.get('en_name') or '').strip(),
        'email': email,
    }


def browser_success_url(ap: typing.Any, token: str) -> str:
    return public_origin(ap) + '/auth/feishu/callback?token=' + quote(token, safe='')


def browser_failure_url(ap: typing.Any) -> str:
    return public_origin(ap) + '/login?feishu_error=1'
