from pathlib import Path

from langbot.pkg.plugin import local_registry


class _InstanceConfig:
    def __init__(self, root: Path):
        self.data = {'plugin': {'registry': 'local', 'package_root': str(root)}}


class _Config:
    def __init__(self, root: Path):
        self.instance_config = _InstanceConfig(root)


def test_local_registry_lists_and_packs_a_source_plugin(tmp_path: Path):
    plugin = tmp_path / 'Demo'
    plugin.mkdir()
    (plugin / 'manifest.yaml').write_text(
        """
apiVersion: v1
kind: Plugin
metadata:
  author: yeahmobi
  name: Demo
  version: 1.2.3
  label:
    zh_Hans: 示例
  description:
    zh_Hans: 本地插件
spec:
  components:
    KnowledgeEngine:
      fromFiles:
        - components/engine.yaml
""",
        encoding='utf-8',
    )
    (plugin / 'README.md').write_text('hello registry', encoding='utf-8')
    ap = _Config(tmp_path)

    assert local_registry.is_local_registry(ap)
    listed = local_registry.list_plugins(ap)
    assert [item['plugin_id'] for item in listed] == ['yeahmobi/Demo']
    assert local_registry.readme_text(ap, 'yeahmobi', 'Demo') == 'hello registry'
    package = local_registry.package_bytes(ap, 'yeahmobi', 'Demo')
    assert package is not None and package.startswith(b'PK')
    assert local_registry.marketplace_tags(ap)[0]['tag'] == 'KnowledgeEngine'


def test_runner_usages_come_from_component_manifests(tmp_path: Path):
    directory = tmp_path / 'LocalAgent'
    (directory / 'components' / 'runner').mkdir(parents=True)
    (directory / 'components' / 'runner' / 'default.yaml').write_text(
        """
apiVersion: langbot/v1
kind: Runner
metadata:
  name: default
spec:
  usages: [agent]
""",
        encoding='utf-8',
    )
    (directory / 'manifest.yaml').write_text(
        """
apiVersion: v1
kind: Plugin
metadata:
  author: langbot-team
  name: LocalAgent
  version: 0.2.22
spec:
  components:
    Runner:
      fromDirs:
        - path: components/runner/
""",
        encoding='utf-8',
    )
    ap = _Config(tmp_path)

    agents = local_registry.search_plugins(ap, component='Runner', runner_usage='agent')
    assert agents['total'] == 1
    assert agents['plugins'][0]['runner_usages'] == ['agent']
    assert local_registry.search_plugins(ap, component='Runner', runner_usage='event')['total'] == 0


def test_local_market_filters_sorts_and_groups(tmp_path: Path):
    _write_plugin(tmp_path / 'Runner', 'yeahmobi', 'Agent', 'Runner', tags=['推荐'])
    _write_plugin(tmp_path / 'Engine', 'yeahmobi', 'Rag', 'KnowledgeEngine')
    ap = _Config(tmp_path)
    counts = {('plugin', 'yeahmobi', 'Rag'): 3}

    ranked = local_registry.search_plugins(ap, sort_by='like_count', like_counts=counts)
    assert [item['name'] for item in ranked['plugins']] == ['Rag', 'Agent']
    assert ranked['plugins'][0]['hot_score'] == 3
    ranked['plugins'][0]['install_count'] = 173
    local_registry.apply_install_counts(ranked['plugins'], {('plugin', 'yeahmobi', 'Rag'): 2})
    assert ranked['plugins'][0]['install_count'] == 2
    assert ranked['plugins'][0]['hot_score'] == 5

    tagged = local_registry.search_plugins(ap, tags_filter=['推荐'])
    assert [item['name'] for item in tagged['plugins']] == ['Agent']

    lists = local_registry.recommendation_lists(ap, counts)
    assert [item['label']['zh_Hans'] for item in lists] == ['知识库', '智能体']
    assert lists[0]['plugins'][0]['name'] == 'Rag'


def _write_plugin(directory: Path, author: str, name: str, component: str, tags: list[str] | None = None):
    directory.mkdir()
    tag_yaml = ''
    if tags:
        tag_yaml = '  tags:\n' + ''.join(f'    - {tag}\n' for tag in tags)
    (directory / 'manifest.yaml').write_text(
        f"""
apiVersion: v1
kind: Plugin
metadata:
  author: {author}
  name: {name}
  version: 1.0.0
{tag_yaml}spec:
  components:
    {component}:
      fromFiles:
        - components/main.yaml
""",
        encoding='utf-8',
    )
