"""Marketplace-shaped routes backed by the local plugin directory and the OSS mirror."""

from __future__ import annotations

import quart

from .....plugin import local_registry, marketplace_installs, marketplace_likes, marketplace_sync
from ...authz import Permission
from .. import group


@group.group_class('plugin_registry', '/api/v1/marketplace')
class PluginRegistryGroup(group.RouterGroup):
    async def initialize(self) -> None:
        @self.route('/plugins', methods=['GET'], auth_type=group.AuthType.NONE)
        async def plugins():
            page = int(quart.request.args.get('page') or 1)
            page_size = int(quart.request.args.get('page_size') or 100)
            result = await _catalog(self.ap, page=page, page_size=page_size, type_filter='plugin')
            return self.success(data=result)

        @self.route('/plugins/search', methods=['POST'], auth_type=group.AuthType.NONE)
        async def plugin_search():
            return self.success(data=await _search(self.ap))

        @self.route('/extensions/search', methods=['POST'], auth_type=group.AuthType.NONE)
        async def extension_search():
            body = await _body()
            result = await _catalog(self.ap, body)
            return self.success(data={'extensions': result['plugins'], 'total': result['total']})

        @self.route('/mcps/search', methods=['POST'], auth_type=group.AuthType.NONE)
        async def mcp_search():
            body = await _body()
            body['type_filter'] = 'mcp'
            result = await _catalog(self.ap, body)
            return self.success(data={'mcps': result['plugins'], 'total': result['total']})

        @self.route('/skills/search', methods=['POST'], auth_type=group.AuthType.NONE)
        async def skill_search():
            body = await _body()
            body['type_filter'] = 'skill'
            result = await _catalog(self.ap, body)
            return self.success(data={'skills': result['plugins'], 'total': result['total']})

        @self.route(
            '/sync/preview',
            methods=['POST'],
            auth_type=group.AuthType.USER_TOKEN,
            permission=Permission.RESOURCE_MANAGE,
        )
        async def sync_preview(request_context):
            del request_context
            try:
                return self.success(data=await marketplace_sync.preview(self.ap))
            except Exception as exc:
                return self.http_status(502, -1, str(exc)[:200] or 'marketplace sync failed')

        @self.route(
            '/sync',
            methods=['POST'],
            auth_type=group.AuthType.USER_TOKEN,
            permission=Permission.RESOURCE_MANAGE,
        )
        async def sync_start(request_context):
            del request_context
            body = await _body()
            try:
                return self.success(data=await marketplace_sync.begin_sync(self.ap, body.get('items') or []))
            except marketplace_sync.MirrorStorageError as exc:
                return self.http_status(503, -1, str(exc))
            except ValueError as exc:
                return self.http_status(400, -1, str(exc))

        @self.route(
            '/sync/<job_id>',
            methods=['GET'],
            auth_type=group.AuthType.USER_TOKEN,
            permission=Permission.RESOURCE_MANAGE,
        )
        async def sync_status(request_context, job_id: str):
            del request_context
            job = await marketplace_sync.job_status(self.ap, job_id)
            if job is None:
                return self.http_status(404, -1, 'sync job not found')
            return self.success(data=job)

        @self.route(
            '/plugins/<author>/<plugin_name>/resources/README',
            methods=['GET'],
            auth_type=group.AuthType.NONE,
        )
        async def readme(author: str, plugin_name: str):
            text = local_registry.readme_text(
                self.ap,
                author,
                plugin_name,
                str(quart.request.args.get('language') or 'zh-Hans'),
            )
            if text is None:
                mirrored = await marketplace_sync.find_record(self.ap, author, plugin_name)
                if mirrored is None:
                    return self.http_status(404, -1, 'plugin not found')
                text = ''
            return self.success(data={'readme': text})

        @self.route(
            '/plugins/<author>/<plugin_name>/resources/icon',
            methods=['GET'],
            auth_type=group.AuthType.NONE,
        )
        async def icon(author: str, plugin_name: str):
            path = local_registry.icon_file(self.ap, author, plugin_name)
            if path is None:
                return self.http_status(404, -1, 'icon not found')
            return await quart.send_file(path)

        @self.route(
            '/plugins/<author>/<plugin_name>/versions',
            methods=['GET'],
            auth_type=group.AuthType.NONE,
        )
        async def versions(author: str, plugin_name: str):
            plugin = local_registry.find_plugin(self.ap, author, plugin_name)
            if plugin is None:
                plugin = await marketplace_sync.find_record(self.ap, author, plugin_name)
            if plugin is None:
                return self.http_status(404, -1, 'plugin not found')
            version = plugin['latest_version']
            return self.success(
                data={
                    'versions': [{'version': version, 'compatible': True, 'created_at': plugin.get('updated_at') or ''}]
                }
            )

        @self.route(
            '/plugins/download/<author>/<plugin_name>/<version>',
            methods=['GET'],
            auth_type=group.AuthType.NONE,
        )
        async def download(author: str, plugin_name: str, version: str):
            del version
            package = local_registry.package_bytes(self.ap, author, plugin_name)
            if package is None:
                mirrored = await marketplace_sync.load_install_payload(self.ap, author, plugin_name)
                if mirrored is not None and mirrored[0] == 'plugin' and isinstance(mirrored[1], bytes):
                    package = mirrored[1]
            if package is None:
                return self.http_status(404, -1, 'plugin not found')
            await marketplace_installs.record(self.ap, 'plugin', author, plugin_name)
            return quart.Response(package, mimetype='application/zip')

        @self.route('/plugins/<author>/<plugin_name>', methods=['GET'], auth_type=group.AuthType.NONE)
        async def detail(author: str, plugin_name: str):
            plugin = local_registry.find_plugin(self.ap, author, plugin_name)
            if plugin is None:
                plugin = await marketplace_sync.find_record(self.ap, author, plugin_name)
            if plugin is None:
                return self.http_status(404, -1, 'plugin not found')
            public = marketplace_sync.public_record(plugin)
            counts = await marketplace_likes.counts(self.ap)
            local_registry.apply_like_counts([public], counts)
            local_registry.apply_install_counts([public], await marketplace_installs.counts(self.ap))
            return self.success(data={'plugin': public})

        @self.route('/tags', methods=['GET'], auth_type=group.AuthType.NONE)
        async def tags():
            records = await marketplace_sync.combined_records(self.ap)
            return self.success(data={'tags': local_registry.marketplace_tags(self.ap, records)})

        @self.route('/recommendation-lists', methods=['GET'], auth_type=group.AuthType.NONE)
        async def recommendation_lists():
            counts = await marketplace_likes.counts(self.ap)
            installs = await marketplace_installs.counts(self.ap)
            records = await marketplace_sync.combined_records(self.ap)
            return self.success(data={'lists': local_registry.recommendation_lists(self.ap, counts, records, installs)})

        @self.route('/extensions/likes/status', methods=['POST'], auth_type=group.AuthType.NONE)
        async def like_status():
            body = await _body()
            try:
                extensions = await marketplace_likes.liked(self.ap, body.get('fingerprint'))
            except ValueError:
                return self.http_status(400, -1, 'fingerprint')
            return self.success(data={'extensions': extensions})

        @self.route(
            '/extensions/<extension_type>/<author>/<name>/like',
            methods=['PUT'],
            auth_type=group.AuthType.NONE,
        )
        async def like(extension_type: str, author: str, name: str):
            if (
                local_registry.find_plugin(self.ap, author, name) is None
                and (await marketplace_sync.find_record(self.ap, author, name)) is None
            ):
                return self.http_status(404, -1, 'plugin not found')
            body = await _body()
            try:
                total = await marketplace_likes.set_like(
                    self.ap,
                    extension_type,
                    author,
                    name,
                    body.get('fingerprint'),
                    bool(body.get('liked')),
                )
            except ValueError:
                return self.http_status(400, -1, 'fingerprint')
            return self.success(
                data={
                    'type': extension_type,
                    'extension_id': f'{author}/{name}',
                    'liked': bool(body.get('liked')),
                    'like_count': total,
                }
            )


async def _body() -> dict:
    payload = await quart.request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


async def _catalog(
    ap,
    body: dict | None = None,
    *,
    page: int | None = None,
    page_size: int | None = None,
    type_filter: str | None = None,
) -> dict:
    payload = body or {}
    tags = payload.get('tags_filter') or []
    counts = await marketplace_likes.counts(ap)
    installs = await marketplace_installs.counts(ap)
    records = await marketplace_sync.combined_records(ap)
    return local_registry.search_plugins(
        ap,
        query=str(payload.get('query') or ''),
        component=str(payload.get('component_filter') or ''),
        tags_filter=[str(tag) for tag in tags] if isinstance(tags, list) else [],
        runner_usage=str(payload.get('runner_usage') or ''),
        sort_by=str(payload.get('sort_by') or 'hot_score'),
        sort_order=str(payload.get('sort_order') or 'DESC'),
        like_counts=counts,
        install_counts=installs,
        page=int(page if page is not None else payload.get('page') or 1),
        page_size=int(page_size if page_size is not None else payload.get('page_size') or 24),
        records=records,
        type_filter=str(type_filter if type_filter is not None else payload.get('type_filter') or ''),
    )


async def _search(ap) -> dict:
    return await _catalog(ap, await _body())
