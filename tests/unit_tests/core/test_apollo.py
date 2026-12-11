import json
import os
from urllib.error import URLError

import pytest

from langbot.pkg import apollo


class _Response:
    def __init__(self, payload: object) -> None:
        self._body = json.dumps(payload).encode('utf-8')

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> '_Response':
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_unset_profile_does_not_call_apollo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('LANGBOT_APOLLO_ENV', raising=False)
    called = False

    def boom(url: str, timeout: int) -> object:
        nonlocal called
        called = True
        raise AssertionError(url)

    monkeypatch.setattr(apollo, 'urlopen', boom)
    apollo.reset_for_tests()
    apollo.load_apollo()
    assert called is False


def test_dev_profile_fills_missing_env_and_keeps_existing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('LANGBOT_APOLLO_ENV', 'dev')
    monkeypatch.setenv('APOLLO_ACCESS_KEY_SECRET', 'secret')
    monkeypatch.setenv('DATABASE__POSTGRESQL__HOST', 'already-set')

    def fake_open(target: object, timeout: int) -> _Response:
        assert timeout == apollo._TIMEOUT_SECONDS
        url = target.full_url if hasattr(target, 'full_url') else str(target)
        if url.endswith('/services/config'):
            assert url.startswith('http://172.30.10.48:8080/')
            return _Response([{'homepageUrl': 'http://config.internal:8080/'}])
        assert url == 'http://config.internal:8080/configs/LangBot/default/application'
        return _Response(
            {
                'configurations': {
                    'DATABASE__POSTGRESQL__HOST': 'from-apollo',
                    'PLUGIN__RUNTIME_WS_URL': 'ws://langbot-plugin-runtime:5400/control/ws',
                    'ignored': 1,
                }
            }
        )

    monkeypatch.setattr(apollo, 'urlopen', fake_open)
    apollo.reset_for_tests()
    apollo.load_apollo()
    assert os.environ['DATABASE__POSTGRESQL__HOST'] == 'already-set'
    assert os.environ['PLUGIN__RUNTIME_WS_URL'] == 'ws://langbot-plugin-runtime:5400/control/ws'
    apollo.load_apollo()


def test_pro_signs_the_config_request_and_not_the_meta_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('LANGBOT_APOLLO_ENV', 'pro')
    monkeypatch.setenv('APOLLO_ACCESS_KEY_SECRET', 'secret')
    seen: list[object] = []

    def fake_open(target: object, timeout: int) -> _Response:
        seen.append(target)
        url = target.full_url if hasattr(target, 'full_url') else str(target)
        if url.endswith('/services/config'):
            assert url.startswith('http://confcenter.spellso.com/')
            return _Response([{'homepageUrl': 'http://config.internal:8080/'}])
        return _Response({'configurations': {}})

    monkeypatch.setattr(apollo, 'urlopen', fake_open)
    apollo.reset_for_tests()
    apollo.load_apollo()
    assert isinstance(seen[0], str)
    signed = seen[1]
    assert signed.full_url == 'http://config.internal:8080/configs/LangBot/default/application'
    assert signed.headers['Timestamp']
    assert signed.headers['Authorization'].startswith('Apollo LangBot:')


def test_missing_access_key_fails_before_the_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('LANGBOT_APOLLO_ENV', 'dev')
    monkeypatch.delenv('APOLLO_ACCESS_KEY_SECRET', raising=False)
    called = False

    def boom(*args: object, **kwargs: object) -> object:
        nonlocal called
        called = True
        raise AssertionError(args)

    monkeypatch.setattr(apollo, 'urlopen', boom)
    apollo.reset_for_tests()
    with pytest.raises(RuntimeError, match='APOLLO_ACCESS_KEY_SECRET'):
        apollo.load_apollo()
    assert called is False


def test_unreachable_apollo_fails_without_leaking_the_body(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('LANGBOT_APOLLO_ENV', 'pro')
    monkeypatch.setenv('APOLLO_ACCESS_KEY_SECRET', 'secret')

    def fake_open(url: str, timeout: int) -> object:
        raise URLError('secret-body-should-not-surface')

    monkeypatch.setattr(apollo, 'urlopen', fake_open)
    apollo.reset_for_tests()
    with pytest.raises(RuntimeError, match='LangBot/application') as raised:
        apollo.load_apollo()
    assert 'secret-body' not in str(raised.value)
