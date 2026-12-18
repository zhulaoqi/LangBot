from __future__ import annotations

import pytest

from langbot_plugin.runtime.helper import marketplace


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "call",
    [
        lambda: marketplace.get_plugin_info("tester", "demo"),
        lambda: marketplace.download_plugin("tester", "demo", "0.1.0"),
        lambda: marketplace.list_plugins(),
    ],
)
async def test_marketplace_helpers_do_not_call_out(call):
    with pytest.raises(RuntimeError, match="does not call the marketplace"):
        await call()


@pytest.mark.asyncio
async def test_marketplace_download_stream_does_not_call_out():
    with pytest.raises(RuntimeError, match="does not call the marketplace"):
        async for _ in marketplace.download_plugin_streaming("tester", "demo", "0.1.0"):
            pass
