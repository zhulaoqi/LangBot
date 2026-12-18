"""Marketplace package access is not performed by this runtime.

LangBot Core downloads a package and sends the bytes over the control
connection. This process does not open a connection to LangBot Space or any
other marketplace host.
"""

from __future__ import annotations

import typing

from langbot_plugin.entities import marketplace as entities_marketplace

_DISABLED = "Plugin runtime does not call the marketplace"


async def get_plugin_info(
    plugin_author: str, plugin_name: str
) -> entities_marketplace.PluginInfo:
    del plugin_author, plugin_name
    raise RuntimeError(_DISABLED)


async def download_plugin(
    plugin_author: str, plugin_name: str, plugin_version: str
) -> bytes:
    del plugin_author, plugin_name, plugin_version
    raise RuntimeError(_DISABLED)


async def download_plugin_streaming(
    plugin_author: str, plugin_name: str, plugin_version: str
) -> typing.AsyncGenerator[dict[str, typing.Any], None]:
    del plugin_author, plugin_name, plugin_version
    if False:
        yield {}
    raise RuntimeError(_DISABLED)


async def list_plugins() -> list[entities_marketplace.PluginInfo]:
    raise RuntimeError(_DISABLED)
