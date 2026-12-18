"""Plugins installed from this checkout, not from LangBot Space.

Point ``plugin.package_root`` at a directory of plugin source trees (the
repository ``plugins/`` directory is the usual one). The market list and the
installer read that directory. Nothing here contacts space.langbot.app.
"""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

_SKIP_DIRS = {
    '.git',
    '.mypy_cache',
    '.pytest_cache',
    '.venv',
    '__pycache__',
    'build',
    'dist',
    'node_modules',
    'venv',
}
_COMPONENT_LABELS = {
    'KnowledgeEngine': {'en_US': 'Knowledge', 'zh_Hans': '知识库'},
    'Runner': {'en_US': 'Agents', 'zh_Hans': '智能体'},
    'Tool': {'en_US': 'Tools', 'zh_Hans': '工具'},
    'Command': {'en_US': 'Commands', 'zh_Hans': '命令'},
    'EventListener': {'en_US': 'Events', 'zh_Hans': '事件'},
    'Parser': {'en_US': 'Parsers', 'zh_Hans': '解析'},
    'KnowledgeRetriever': {'en_US': 'Retrievers', 'zh_Hans': '检索'},
    'Page': {'en_US': 'Pages', 'zh_Hans': '页面'},
    'Webhook': {'en_US': 'Webhooks', 'zh_Hans': 'Webhook'},
}
_LIST_ORDER = list(_COMPONENT_LABELS)
_RUNNER_USAGES = ('agent', 'event')

_README_NAMES = {
    'zh-Hans': ('readme/README_zh_Hans.md', 'README.md'),
    'zh_Hans': ('readme/README_zh_Hans.md', 'README.md'),
    'zh-Hant': ('readme/README_zh_Hant.md', 'README.md'),
    'zh_Hant': ('readme/README_zh_Hant.md', 'README.md'),
    'en-US': ('readme/README_en_US.md', 'README.md'),
    'en_US': ('readme/README_en_US.md', 'README.md'),
    'ja-JP': ('readme/README_ja_JP.md', 'README.md'),
    'ja_JP': ('readme/README_ja_JP.md', 'README.md'),
}


def plugin_settings(ap) -> dict:
    data = getattr(getattr(ap, 'instance_config', None), 'data', None) or {}
    plugin = data.get('plugin') or {}
    return plugin if isinstance(plugin, dict) else {}


def is_local_registry(ap) -> bool:
    return str(plugin_settings(ap).get('registry') or '').strip().lower() == 'local'


def package_root(ap) -> Path:
    configured = str(plugin_settings(ap).get('package_root') or '').strip()
    if configured:
        path = Path(configured)
        return path if path.is_absolute() else Path.cwd() / path
    checkout = Path.cwd() / 'plugins'
    if (checkout / 'catalog.json').is_file():
        return checkout
    return Path.cwd() / 'data' / 'plugin-registry'


def _load_manifest(path: Path) -> dict | None:
    try:
        loaded = yaml.safe_load(path.read_text(encoding='utf-8'))
    except OSError:
        return None
    if not isinstance(loaded, dict) or loaded.get('kind') != 'Plugin':
        return None
    metadata = loaded.get('metadata')
    if not isinstance(metadata, dict) or not metadata.get('author') or not metadata.get('name'):
        return None
    return loaded


def _component_counts(manifest: dict) -> dict[str, int]:
    components = (manifest.get('spec') or {}).get('components') or {}
    if not isinstance(components, dict):
        return {}
    counts: dict[str, int] = {}
    for kind, body in components.items():
        count = 1
        if isinstance(body, dict):
            files = body.get('fromFiles') or body.get('fromDirs') or []
            if isinstance(files, list) and files:
                count = len(files)
        counts[str(kind)] = count
    return counts


def _component_paths(directory: Path, group: dict) -> list[Path]:
    paths: list[Path] = []
    for item in group.get('fromFiles') or []:
        relative = item if isinstance(item, str) else item.get('path') if isinstance(item, dict) else ''
        if relative:
            paths.append(directory / str(relative))
    for item in group.get('fromDirs') or []:
        relative = item if isinstance(item, str) else item.get('path') if isinstance(item, dict) else ''
        folder = directory / str(relative) if relative else None
        if folder is not None and folder.is_dir():
            paths.extend(sorted(folder.glob('*.yaml')))
            paths.extend(sorted(folder.glob('*.yml')))
    return paths


def _runner_usages(manifest: dict, directory: Path) -> list[str]:
    """Product usages declared by this plugin's Runner components.

    The Agent and event pickers only offer a plugin when this list contains
    the usage they are choosing for. Counts in the plugin manifest are not
    enough.
    """

    components = (manifest.get('spec') or {}).get('components') or {}
    group = components.get('Runner') if isinstance(components, dict) else None
    if not isinstance(group, dict):
        return []
    usages: list[str] = []
    for path in _component_paths(directory, group):
        if not path.is_file():
            continue
        try:
            loaded = yaml.safe_load(path.read_text(encoding='utf-8'))
        except (OSError, yaml.YAMLError):
            continue
        if not isinstance(loaded, dict) or loaded.get('kind') not in (None, 'Runner'):
            continue
        spec = loaded.get('spec') if isinstance(loaded.get('spec'), dict) else {}
        declared = spec.get('usages')
        if not isinstance(declared, list):
            continue
        for usage in declared:
            text = str(usage)
            if text in _RUNNER_USAGES and text not in usages:
                usages.append(text)
    return usages


def _tags(manifest: dict, extra: list[str] | None = None) -> list[str]:
    metadata = manifest.get('metadata') or {}
    raw = metadata.get('tags')
    tags = [str(item) for item in raw if str(item).strip()] if isinstance(raw, list) else []
    components = (manifest.get('spec') or {}).get('components') or {}
    if isinstance(components, dict):
        tags.extend(str(kind) for kind in components if str(kind) not in tags)
    for item in extra or []:
        text = str(item).strip()
        if text and text not in tags:
            tags.append(text)
    return tags


def _record(manifest: dict, directory: Path, extra_tags: list[str] | None = None) -> dict:
    metadata = manifest['metadata']
    author = str(metadata['author'])
    name = str(metadata['name'])
    modified = datetime.fromtimestamp(directory.stat().st_mtime, timezone.utc).isoformat()
    return {
        'plugin_id': f'{author}/{name}',
        'author': author,
        'name': name,
        'label': metadata.get('label') or {'en_US': name, 'zh_Hans': name},
        'description': metadata.get('description') or {},
        'icon': metadata.get('icon') or '',
        'repository': metadata.get('repository') or '',
        'tags': _tags(manifest, extra_tags),
        'install_count': 0,
        'like_count': 0,
        'hot_score': 0,
        'latest_version': str(metadata.get('version') or '0.0.0'),
        'compatible_version': str(metadata.get('version') or '0.0.0'),
        'components': _component_counts(manifest),
        'runner_usages': _runner_usages(manifest, directory),
        'status': 'live',
        'created_at': modified,
        'updated_at': modified,
        'type': 'plugin',
        '_directory': directory,
    }


def _discover(root: Path) -> list[dict]:
    if not root.is_dir():
        return []
    found: list[tuple[str, dict]] = []
    catalog = root / 'catalog.json'
    if catalog.is_file():
        try:
            entries = json.loads(catalog.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError):
            entries = []
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, dict) or not entry.get('path'):
                    continue
                directory = (root / str(entry['path'])).resolve()
                manifest = _load_manifest(directory / 'manifest.yaml')
                if manifest is not None:
                    category = [str(entry['category'])] if entry.get('category') else None
                    found.append((str(entry['path']), _record(manifest, directory, category)))
    if not found:
        for manifest_path in sorted(root.rglob('manifest.yaml')):
            if any(part in _SKIP_DIRS for part in manifest_path.parts):
                continue
            manifest = _load_manifest(manifest_path)
            if manifest is None:
                continue
            directory = manifest_path.parent
            found.append((str(directory.relative_to(root)), _record(manifest, directory)))
    plugins = []
    for index, (_, record) in enumerate(found, start=1):
        public = {key: value for key, value in record.items() if key != '_directory'}
        public['id'] = index
        public['_directory'] = record['_directory']
        plugins.append(public)
    return plugins


def _public(record: dict) -> dict:
    return {key: value for key, value in record.items() if not key.startswith('_')}


def _matches(
    record: dict,
    query: str,
    component: str,
    tags_filter: list[str] | None = None,
    runner_usage: str = '',
) -> bool:
    if component and component not in (record.get('components') or {}):
        return False
    if runner_usage and runner_usage not in (record.get('runner_usages') or []):
        return False
    if tags_filter:
        owned = set(record.get('tags') or [])
        if not any(tag in owned for tag in tags_filter):
            return False
    if not query:
        return True
    haystack = ' '.join(
        [
            str(record.get('author') or ''),
            str(record.get('name') or ''),
            str(record.get('plugin_id') or ''),
            json.dumps(record.get('label') or {}, ensure_ascii=False),
            json.dumps(record.get('description') or {}, ensure_ascii=False),
        ]
    ).lower()
    return query.lower() in haystack


def list_plugins(ap) -> list[dict]:
    return [_public(item) for item in _discover(package_root(ap))]


def _sort_value(record: dict, sort_by: str):
    if sort_by == 'hot_score':
        return int(record.get('install_count') or 0) + int(record.get('like_count') or 0)
    if sort_by in ('install_count', 'like_count'):
        return int(record.get(sort_by) or 0)
    return str(record.get(sort_by) or '')


def apply_like_counts(plugins: list[dict], counts: dict[tuple[str, str, str], int]) -> None:
    for plugin in plugins:
        key = (str(plugin.get('type') or 'plugin'), str(plugin['author']), str(plugin['name']))
        # A missing row means nobody here has liked it. Keep the count the
        # record already carries (a mirrored cloud catalog has its own).
        if key in counts:
            plugin['like_count'] = int(counts[key])
        plugin['hot_score'] = int(plugin.get('install_count') or 0) + int(plugin.get('like_count') or 0)


def apply_install_counts(plugins: list[dict], counts: dict[tuple[str, str, str], int]) -> None:
    """Replace any copied Space total with installs recorded on this instance."""

    for plugin in plugins:
        key = (str(plugin.get('type') or 'plugin'), str(plugin['author']), str(plugin['name']))
        installs = int(counts.get(key, 0))
        plugin['install_count'] = installs
        plugin['hot_score'] = installs + int(plugin.get('like_count') or 0)


def search_plugins(
    ap,
    *,
    query: str = '',
    component: str = '',
    tags_filter: list[str] | None = None,
    runner_usage: str = '',
    sort_by: str = 'hot_score',
    sort_order: str = 'DESC',
    like_counts: dict[tuple[str, str, str], int] | None = None,
    install_counts: dict[tuple[str, str, str], int] | None = None,
    page: int = 1,
    page_size: int = 24,
    records: list[dict] | None = None,
    type_filter: str = '',
) -> dict:
    selected = [str(tag) for tag in (tags_filter or []) if str(tag).strip()]
    usage = str(runner_usage or '')
    source = _discover(package_root(ap)) if records is None else records
    kind = str(type_filter or '')
    if kind in ('plugin', 'mcp', 'skill'):
        source = [item for item in source if str(item.get('type') or 'plugin') == kind]
    matched = [_public(item) for item in source if _matches(item, query, component, selected, usage)]
    apply_like_counts(matched, like_counts or {})
    apply_install_counts(matched, install_counts or {})
    reverse = str(sort_order or 'DESC').upper() != 'ASC'
    matched.sort(key=lambda item: (_sort_value(item, sort_by), str(item.get('name') or '')), reverse=reverse)
    page = max(int(page or 1), 1)
    page_size = max(int(page_size or 24), 1)
    start = (page - 1) * page_size
    return {'plugins': matched[start : start + page_size], 'total': len(matched)}


def marketplace_tags(ap, records: list[dict] | None = None) -> list[dict]:
    seen: list[str] = []
    source = _discover(package_root(ap)) if records is None else records
    for plugin in source:
        for tag in plugin.get('tags') or []:
            if tag not in seen:
                seen.append(tag)
    return [{'tag': tag, 'display_name': _COMPONENT_LABELS.get(tag, {'en_US': tag, 'zh_Hans': tag})} for tag in seen]


def recommendation_lists(
    ap,
    like_counts: dict[tuple[str, str, str], int] | None = None,
    records: list[dict] | None = None,
    install_counts: dict[tuple[str, str, str], int] | None = None,
) -> list[dict]:
    plugins = [_public(item) for item in (_discover(package_root(ap)) if records is None else records)]
    apply_like_counts(plugins, like_counts or {})
    apply_install_counts(plugins, install_counts or {})
    lists = []
    for index, component in enumerate(_LIST_ORDER):
        members = [plugin for plugin in plugins if component in (plugin.get('components') or {})]
        if not members:
            continue
        members.sort(key=lambda item: int(item.get('hot_score') or 0), reverse=True)
        lists.append(
            {
                'uuid': str(uuid.uuid5(uuid.NAMESPACE_URL, f'langbot:local-market:{component}')),
                'label': _COMPONENT_LABELS[component],
                'sort_order': index,
                'plugins': members,
            }
        )
    return lists


def find_plugin(ap, author: str, name: str) -> dict | None:
    for item in _discover(package_root(ap)):
        if item['author'] == author and item['name'] == name:
            return item
    return None


def readme_text(ap, author: str, name: str, language: str = 'zh-Hans') -> str | None:
    plugin = find_plugin(ap, author, name)
    if plugin is None:
        return None
    directory: Path = plugin['_directory']
    for relative in _README_NAMES.get(language, ()) + ('README.md',):
        candidate = directory / relative
        if candidate.is_file():
            return candidate.read_text(encoding='utf-8')
    return ''


def icon_file(ap, author: str, name: str) -> Path | None:
    plugin = find_plugin(ap, author, name)
    if plugin is None:
        return None
    icon = str(plugin.get('icon') or '')
    if not icon or '://' in icon:
        return None
    candidate = plugin['_directory'] / icon
    return candidate if candidate.is_file() else None


def package_bytes(ap, author: str, name: str) -> bytes | None:
    plugin = find_plugin(ap, author, name)
    if plugin is None:
        return None
    directory: Path = plugin['_directory']
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in directory.rglob('*'):
            if not path.is_file() or any(part in _SKIP_DIRS for part in path.relative_to(directory).parts):
                continue
            archive.write(path, path.relative_to(directory).as_posix())
    return buffer.getvalue()
