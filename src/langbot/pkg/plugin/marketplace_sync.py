"""Copy selected LangBot Space extensions into this instance's object storage.

``space.url`` stays empty so the plugin runtime is not pointed at Space.
Only this module reads ``plugin.marketplace_sync.source_url``.
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from typing import Any

from . import local_registry

SOURCE_DEFAULT = 'https://space.langbot.app'
PREFIX_DEFAULT = 'marketplace-mirror'
_MAX_PAGE = 10
_PAGE_SIZE = 100
_MAX_SELECTION = 50
_PLUGIN_MAX_BYTES = 64 * 1024 * 1024
_SKILL_MAX_BYTES = 10 * 1024 * 1024
_JSON_MAX_BYTES = 1024 * 1024
_PART = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
_VERSION = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$')
_PREFIX = re.compile(r'^[a-z0-9][a-z0-9-]{0,40}$')
_KINDS = ('plugin', 'mcp', 'skill')
_HIDDEN = {'object_key'}
_JOBS: dict[str, dict] = {}
_JOB_LOCK = asyncio.Lock()
_CATALOG_LOCK = asyncio.Lock()

_STORAGE_MESSAGE = (
    '对象存储还没配好。请在 Apollo 填写 STORAGE__S3__ENDPOINT_URL、'
    'STORAGE__S3__ACCESS_KEY_ID、STORAGE__S3__SECRET_ACCESS_KEY、STORAGE__S3__BUCKET。'
    '不要填写 SPACE__URL。'
)


class MirrorStorageError(RuntimeError):
    """Object storage is missing or rejected the mirror write."""


def source_url(ap) -> str:
    """Space catalog used by the sync button. Never reads ``space.url``."""

    plugin = local_registry.plugin_settings(ap)
    sync = plugin.get('marketplace_sync') if isinstance(plugin.get('marketplace_sync'), dict) else {}
    configured = sync.get('source_url')
    if configured is None or not str(configured).strip():
        return SOURCE_DEFAULT
    return str(configured).strip().rstrip('/')


def prefix_of(ap) -> str:
    plugin = local_registry.plugin_settings(ap)
    sync = plugin.get('marketplace_sync') if isinstance(plugin.get('marketplace_sync'), dict) else {}
    raw = str(sync.get('prefix') or PREFIX_DEFAULT).strip()
    if not _PREFIX.fullmatch(raw):
        raise ValueError('invalid marketplace sync prefix')
    return raw


def _part(value: Any, label: str) -> str:
    text = str(value or '')
    if not _PART.fullmatch(text):
        raise ValueError(f'invalid {label}')
    return text


def _version(value: Any) -> str:
    text = str(value or '')
    if not _VERSION.fullmatch(text):
        raise ValueError('invalid version')
    return text


def identity_of(item: dict) -> tuple[str, str, str] | None:
    kind = str(item.get('type') or 'plugin')
    author = str(item.get('author') or '')
    name = str(item.get('name') or '')
    if kind not in _KINDS or not _PART.fullmatch(author) or not _PART.fullmatch(name):
        return None
    return kind, author, name


def missing_extensions(cloud: list[dict], owned: set[tuple[str, str, str]]) -> list[dict]:
    missing: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for item in cloud:
        if not isinstance(item, dict):
            continue
        identity = identity_of(item)
        if identity is None or identity in owned or identity in seen:
            continue
        seen.add(identity)
        missing.append(slim(item, identity[0]))
    return missing


def merge_records(local: list[dict], mirrored: list[dict]) -> list[dict]:
    """Filesystem plugins win when the same extension was also mirrored."""

    merged = [dict(item) for item in local]
    owned = {identity_of(item) for item in merged}
    owned.discard(None)
    for item in mirrored:
        identity = identity_of(item)
        if identity is None or identity in owned:
            continue
        owned.add(identity)
        merged.append(public_record(item))
    return merged


def public_record(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in _HIDDEN and not str(key).startswith('_')}


def slim(raw: dict, kind: str) -> dict:
    author = str(raw.get('author') or '')
    name = str(raw.get('name') or '')
    version = str(raw.get('compatible_version') or raw.get('latest_version') or raw.get('version') or '')
    label = raw.get('label') if isinstance(raw.get('label'), dict) else {'en_US': name, 'zh_Hans': name}
    description = raw.get('description') if isinstance(raw.get('description'), dict) else {}
    raw_tags = raw.get('tags')
    tags = [str(tag) for tag in raw_tags] if isinstance(raw_tags, list) else []
    components = raw.get('components') if isinstance(raw.get('components'), dict) else {}
    extension_id = f'{author}/{name}'
    record = {
        'type': kind,
        'author': author,
        'name': name,
        'plugin_id': extension_id,
        'label': label,
        'description': description,
        'icon': raw.get('icon') if isinstance(raw.get('icon'), str) else '',
        'repository': raw.get('repository') if isinstance(raw.get('repository'), str) else '',
        'tags': tags,
        # Space publishes its own global install total. This catalog only
        # stores a package; the number shown later is counted on this instance.
        'install_count': 0,
        'like_count': int(raw.get('like_count') or 0),
        'latest_version': version,
        'compatible_version': version,
        'components': components,
        'runner_usages': [str(item) for item in raw.get('runner_usages')]
        if isinstance(raw.get('runner_usages'), list)
        else [],
        'status': 'live',
        'created_at': raw.get('created_at') if isinstance(raw.get('created_at'), str) else '',
        'updated_at': raw.get('updated_at') if isinstance(raw.get('updated_at'), str) else '',
        'certification_status': raw.get('certification_status')
        if isinstance(raw.get('certification_status'), str)
        else '',
    }
    record['hot_score'] = record['install_count'] + record['like_count']
    if kind == 'mcp':
        record['mcp_id'] = extension_id
    elif kind == 'skill':
        record['skill_id'] = extension_id
    return record


def package_key(prefix: str, kind: str, author: str, name: str, version: str = '') -> str:
    author = _part(author, 'author')
    name = _part(name, 'name')
    if kind == 'plugin':
        return f'{prefix}/plugin/{author}/{name}/{_version(version)}.zip'
    if kind == 'skill':
        return f'{prefix}/skill/{author}/{name}.zip'
    if kind == 'mcp':
        return f'{prefix}/mcp/{author}/{name}.json'
    raise ValueError('invalid extension type')


def catalog_key(prefix: str) -> str:
    return f'{prefix}/catalog.json'


def job_key(prefix: str, job_id: str) -> str:
    if not re.fullmatch(r'[a-f0-9]{32}', job_id):
        raise ValueError('invalid sync job')
    return f'{prefix}/jobs/{job_id}.json'


def download_url(base: str, kind: str, author: str, name: str, version: str = '') -> str | None:
    author = _part(author, 'author')
    name = _part(name, 'name')
    root = base.rstrip('/')
    if kind == 'plugin':
        return f'{root}/api/v1/marketplace/plugins/download/{author}/{name}/{_version(version)}'
    if kind == 'skill':
        return f'{root}/api/v1/marketplace/skills/download/{author}/{name}'
    return None


def detail_url(base: str, kind: str, author: str, name: str) -> str:
    author = _part(author, 'author')
    name = _part(name, 'name')
    root = base.rstrip('/')
    folder = {'plugin': 'plugins', 'mcp': 'mcps', 'skill': 'skills'}[kind]
    return f'{root}/api/v1/marketplace/{folder}/{author}/{name}'


def s3_settings(ap) -> dict:
    storage = getattr(getattr(ap, 'instance_config', None), 'data', {}) or {}
    s3 = (storage.get('storage') or {}).get('s3') or {}
    if not isinstance(s3, dict):
        s3 = {}
    endpoint = str(s3.get('endpoint_url') or '').strip()
    access_key = str(s3.get('access_key_id') or '').strip()
    secret = str(s3.get('secret_access_key') or '').strip()
    bucket = str(s3.get('bucket') or '').strip()
    if not endpoint or not access_key or not secret or not bucket:
        raise MirrorStorageError(_STORAGE_MESSAGE)
    return s3


def storage_status(ap) -> tuple[bool, str]:
    try:
        s3_settings(ap)
    except MirrorStorageError as exc:
        return False, str(exc)
    return True, ''


def owned_identities(local: list[dict], mirrored: list[dict]) -> set[tuple[str, str, str]]:
    owned: set[tuple[str, str, str]] = set()
    for item in list(local) + list(mirrored):
        identity = identity_of(item)
        if identity is not None:
            owned.add(identity)
    return owned


async def read_catalog(store, prefix: str) -> list[dict]:
    key = catalog_key(prefix)
    if not await store.exists(key):
        return []
    raw = await store.load(key)
    try:
        loaded = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return []
    if not isinstance(loaded, list):
        return []
    return [item for item in loaded if isinstance(item, dict)]


async def store_extension(store, prefix: str, record: dict, blob: bytes) -> dict:
    identity = identity_of(record)
    if identity is None:
        raise ValueError('invalid extension')
    kind, author, name = identity
    version = str(record.get('latest_version') or '')
    key = package_key(prefix, kind, author, name, version)
    await store.save(key, blob)
    stored = dict(record)
    stored['object_key'] = key
    async with _CATALOG_LOCK:
        catalog = await read_catalog(store, prefix)
        catalog = [item for item in catalog if identity_of(item) != identity]
        catalog.append(stored)
        await store.save(catalog_key(prefix), json.dumps(catalog, ensure_ascii=False).encode('utf-8'))
    return stored


async def public_catalog(ap, store=None) -> list[dict]:
    ready, _message = storage_status(ap)
    if not ready:
        return []
    try:
        bucket = store or await open_store(ap)
        records = await read_catalog(bucket, prefix_of(ap))
    except Exception:
        return []
    return [public_record(item) for item in records]


async def combined_records(ap) -> list[dict]:
    mirrored = await public_catalog(ap)
    return merge_records(local_registry.list_plugins(ap), mirrored)


async def find_record(ap, author: str, name: str) -> dict | None:
    ready, _message = storage_status(ap)
    if not ready:
        return None
    try:
        catalog = await read_catalog(await open_store(ap), prefix_of(ap))
    except Exception:
        return None
    for item in catalog:
        if item.get('author') == author and item.get('name') == name:
            return item
    return None


async def load_install_payload(ap, author: str, name: str):
    """Return a mirrored package for install, or None when this name is only on disk."""

    record = await find_record(ap, author, name)
    if record is None or not record.get('object_key'):
        return None
    blob = await (await open_store(ap)).load(str(record['object_key']))
    kind = str(record.get('type') or 'plugin')
    if kind == 'mcp':
        payload = json.loads(blob.decode('utf-8'))
        if not isinstance(payload, dict):
            raise ValueError('mirrored MCP record is invalid')
        return 'mcp', payload, ''
    version = str(record.get('latest_version') or '')
    return kind, blob, version


def _pages(payload: dict) -> tuple[list[dict], int]:
    data = payload.get('data') if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        raise ValueError('marketplace catalog is invalid')
    items = data.get('extensions') or []
    if not isinstance(items, list):
        raise ValueError('marketplace catalog is invalid')
    total = data.get('total')
    return [item for item in items if isinstance(item, dict)], int(total) if isinstance(total, int) else len(items)


async def fetch_cloud(base_url: str) -> list[dict]:
    import httpx

    collected: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    async with httpx.AsyncClient(timeout=30, follow_redirects=False, trust_env=True) as client:
        for page in range(1, _MAX_PAGE + 1):
            response = await client.post(
                f'{base_url.rstrip("/")}/api/v1/marketplace/extensions/search',
                json={'page': page, 'page_size': _PAGE_SIZE, 'sort_by': 'hot_score', 'sort_order': 'DESC'},
            )
            response.raise_for_status()
            batch, total = _pages(response.json())
            if not batch:
                break
            for item in batch:
                identity = identity_of(item)
                if identity is None or identity in seen:
                    continue
                seen.add(identity)
                collected.append(item)
            if len(collected) >= total or len(batch) < _PAGE_SIZE:
                break
    return collected


async def preview(ap, cloud: list[dict] | None = None) -> dict:
    if cloud is None:
        cloud = await fetch_cloud(source_url(ap))
    ready, message = storage_status(ap)
    mirrored: list[dict] = []
    if ready:
        try:
            mirrored = await read_catalog(await open_store(ap), prefix_of(ap))
        except Exception as exc:
            ready = False
            message = str(exc) or _STORAGE_MESSAGE
            mirrored = []
    owned = owned_identities(local_registry.list_plugins(ap), mirrored)
    missing = missing_extensions(cloud, owned)
    return {
        'missing': missing,
        'cloud_total': len(cloud),
        'owned_total': len(owned),
        'storage_ready': ready,
        'storage_message': message,
    }


def _selection(items: list) -> list[tuple[str, str, str]]:
    if not isinstance(items, list) or not items:
        raise ValueError('select at least one extension')
    if len(items) > _MAX_SELECTION:
        raise ValueError(f'select at most {_MAX_SELECTION} extensions')
    selected: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError('invalid extension')
        identity = identity_of(item)
        if identity is None or identity in seen:
            continue
        seen.add(identity)
        selected.append(identity)
    if not selected:
        raise ValueError('select at least one extension')
    return selected


async def _read_limited(response, max_bytes: int) -> bytes:
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body.extend(chunk)
        if len(body) > max_bytes:
            raise ValueError('remote response is too large')
    return bytes(body)


async def _get_json(client, url: str) -> dict:
    async with client.stream('GET', url) as response:
        response.raise_for_status()
        payload = json.loads(await _read_limited(response, _JSON_MAX_BYTES))
    if not isinstance(payload, dict) or payload.get('code', 0) != 0:
        raise ValueError('marketplace detail is invalid')
    data = payload.get('data')
    return data if isinstance(data, dict) else {}


async def _get_bytes(client, url: str, max_bytes: int) -> bytes:
    async with client.stream('GET', url) as response:
        response.raise_for_status()
        blob = await _read_limited(response, max_bytes)
    if not blob.startswith(b'PK'):
        raise ValueError('marketplace package is not a zip')
    return blob


async def sync_selected(ap, items: list, store=None, on_progress=None) -> dict:
    selected = _selection(items)
    bucket = store or await open_store(ap)
    base = source_url(ap)
    prefix = prefix_of(ap)
    import httpx

    synced: list[dict] = []
    failed: list[dict] = []
    async with httpx.AsyncClient(timeout=60, follow_redirects=False, trust_env=True) as client:
        for kind, author, name in selected:
            try:
                if kind == 'mcp':
                    data = await _get_json(client, detail_url(base, kind, author, name))
                    mcp = data.get('mcp')
                    if not isinstance(mcp, dict) or not mcp.get('mode'):
                        raise ValueError('MCP has no mode')
                    record = slim(mcp, 'mcp')
                    blob = json.dumps(mcp, ensure_ascii=False).encode('utf-8')
                elif kind == 'skill':
                    data = await _get_json(client, detail_url(base, kind, author, name))
                    skill = data.get('skill')
                    if not isinstance(skill, dict):
                        raise ValueError('skill detail is invalid')
                    record = slim(skill, 'skill')
                    blob = await _get_bytes(client, download_url(base, kind, author, name), _SKILL_MAX_BYTES)
                else:
                    data = await _get_json(client, detail_url(base, kind, author, name))
                    plugin = data.get('plugin')
                    if not isinstance(plugin, dict):
                        raise ValueError('plugin detail is invalid')
                    record = slim(plugin, 'plugin')
                    if not record['latest_version']:
                        raise ValueError('plugin has no version')
                    blob = await _get_bytes(
                        client,
                        download_url(base, kind, author, name, record['latest_version']),
                        _PLUGIN_MAX_BYTES,
                    )
                await store_extension(bucket, prefix, record, blob)
                synced.append(public_record(record))
            except Exception as exc:
                failed.append({'type': kind, 'author': author, 'name': name, 'error': str(exc)[:200]})
            if on_progress is not None:
                await on_progress(list(synced), list(failed))
    return {'synced': synced, 'failed': failed}


async def _persist_job(ap, job: dict) -> None:
    try:
        store = await open_store(ap)
        await store.save(job_key(prefix_of(ap), job['id']), json.dumps(job, ensure_ascii=False).encode('utf-8'))
    except Exception:
        return


async def open_store(ap):
    settings = s3_settings(ap)
    from ..storage.providers.s3storage import S3StorageProvider

    existing = getattr(ap, '_marketplace_mirror_store', None)
    if existing is not None:
        return existing
    provider = S3StorageProvider(ap)
    provider.bucket_name = str(settings.get('bucket') or '').strip()
    await provider.initialize()
    ap._marketplace_mirror_store = provider
    return provider


async def begin_sync(ap, items: list) -> dict:
    selected = _selection(items)
    s3_settings(ap)
    job_id = uuid.uuid4().hex
    job = {
        'id': job_id,
        'status': 'running',
        'total': len(selected),
        'done': 0,
        'synced': [],
        'failed': [],
    }
    async with _JOB_LOCK:
        _JOBS[job_id] = job
        if len(_JOBS) > 20:
            for old in list(_JOBS)[:-20]:
                _JOBS.pop(old, None)

    async def run() -> None:
        try:

            async def on_progress(synced: list, failed: list) -> None:
                job['synced'] = synced
                job['failed'] = failed
                job['done'] = len(synced) + len(failed)
                await _persist_job(ap, job)

            result = await sync_selected(ap, items, on_progress=on_progress)
            job['synced'] = result['synced']
            job['failed'] = result['failed']
            job['done'] = job['total']
            job['status'] = 'done'
        except Exception as exc:
            job['status'] = 'failed'
            job['error'] = str(exc)[:200]
        await _persist_job(ap, job)

    await _persist_job(ap, job)
    asyncio.create_task(run())
    return {'id': job_id, 'status': 'running', 'total': job['total']}


async def job_status(ap, job_id: str) -> dict | None:
    if not re.fullmatch(r'[a-f0-9]{32}', str(job_id or '')):
        return None
    job = _JOBS.get(job_id)
    if job is not None:
        return dict(job)
    try:
        raw = await (await open_store(ap)).load(job_key(prefix_of(ap), job_id))
        loaded = json.loads(raw.decode('utf-8'))
    except Exception:
        return None
    return loaded if isinstance(loaded, dict) else None
