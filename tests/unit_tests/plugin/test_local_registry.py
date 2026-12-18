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
