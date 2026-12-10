"""A network error while logging in must make Home Assistant retry setup.

After a power cut, Home Assistant often starts before DNS is ready. The login
request then raised a raw httpx error, and the entry failed for good.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from homeassistant.exceptions import ConfigEntryNotReady

from custom_components.eight_sleep import async_setup_entry


@pytest.mark.asyncio
async def test_a_dns_failure_at_login_retries_setup():
    entry = SimpleNamespace(
        entry_id="entry", title="Pod", data={"username": "user", "password": "password"}
    )
    httpx_client = MagicMock()
    httpx_client.post = AsyncMock(
        side_effect=httpx.ConnectError("[Errno -3] Temporary failure in name resolution")
    )

    with (
        patch("custom_components.eight_sleep.async_get_clientsession"),
        patch("custom_components.eight_sleep.get_async_client", return_value=httpx_client),
        pytest.raises(ConfigEntryNotReady),
    ):
        await async_setup_entry(MagicMock(), entry)
