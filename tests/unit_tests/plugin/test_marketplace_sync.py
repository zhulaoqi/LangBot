import asyncio
import json

from langbot.pkg.plugin import marketplace_sync


class _Config:
    def __init__(self, data):
        self.instance_config = self
        self.data = data


class _Memory:
    def __init__(self):
        self.objects = {}

    async def exists(self, key):
        return key in self.objects

    async def load(self, key):
        return self.objects[key]

    async def save(self, key, value):
        self.objects[key] = value


def test_source_url_ignores_empty_space_url():
    ap = _Config({'space': {'url': ''}, 'plugin': {}})
    assert marketplace_sync.source_url(ap) == 'https://space.langbot.app'
    ap.data['plugin'] = {'marketplace_sync': {'source_url': 'https://mirror.example'}}
    assert marketplace_sync.source_url(ap) == 'https://mirror.example'


def test_missing_extensions_skip_local_and_mirrored():
    cloud = [
        {'type': 'plugin', 'author': 'langbot-team', 'name': 'LocalAgent', 'label': {'zh_Hans': '内置'}},
        {'type': 'plugin', 'author': 'langbot-team', 'name': 'XmasHat', 'compatible_version': '0.1.1'},
        {'type': 'mcp', 'author': 'tavily', 'name': 'tavily', 'label': {'zh_Hans': '搜索'}},
        {'type': 'skill', 'author': '../x', 'name': 'bad'},
    ]
    owned = {('plugin', 'langbot-team', 'LocalAgent')}
    missing = marketplace_sync.missing_extensions(cloud, owned)
    assert [(item['type'], item['name']) for item in missing] == [('plugin', 'XmasHat'), ('mcp', 'tavily')]
    assert missing[0]['latest_version'] == '0.1.1'


def test_merge_keeps_local_plugin_and_adds_mirror():
    local = [{'type': 'plugin', 'author': 'yeahmobi', 'name': 'Demo', 'label': {'zh_Hans': '本地'}}]
    mirrored = [
        {'type': 'plugin', 'author': 'yeahmobi', 'name': 'Demo', 'label': {'zh_Hans': '云上'}, 'object_key': 'secret'},
        {'type': 'mcp', 'author': 'tavily', 'name': 'tavily', 'object_key': 'mcp-key'},
    ]
    merged = marketplace_sync.merge_records(local, mirrored)
    assert [item['name'] for item in merged] == ['Demo', 'tavily']
    assert merged[0]['label']['zh_Hans'] == '本地'
    assert 'object_key' not in merged[1]


def test_package_key_rejects_path_traversal():
    assert marketplace_sync.package_key('marketplace-mirror', 'plugin', 'langbot-team', 'XmasHat', '0.1.1').endswith(
        'XmasHat/0.1.1.zip'
    )
    try:
        marketplace_sync.package_key('marketplace-mirror', 'plugin', '../x', 'XmasHat', '0.1.1')
    except ValueError:
        return
    raise AssertionError('path traversal was accepted')


def test_store_extension_appends_catalog_and_zip():
    store = _Memory()
    record = marketplace_sync.slim(
        {
            'author': 'langbot-team',
            'name': 'XmasHat',
            'compatible_version': '0.1.1',
            'label': {'zh_Hans': '帽'},
            'install_count': 173,
        },
        'plugin',
    )
    assert record['install_count'] == 0

    async def run():
        await marketplace_sync.store_extension(store, 'marketplace-mirror', record, b'PK\x03\x04hat')
        catalog = json.loads(store.objects['marketplace-mirror/catalog.json'])
        assert catalog[0]['name'] == 'XmasHat'
        assert store.objects[catalog[0]['object_key']].startswith(b'PK')

    asyncio.run(run())
