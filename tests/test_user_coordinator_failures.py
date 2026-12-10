"""A cloud outage must make the user coordinator fail with UpdateFailed.

UpdateFailed marks the entities unavailable and is logged once per outage by
the coordinator; any other exception logs a traceback on every poll.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.eight_sleep import async_setup_entry
from custom_components.eight_sleep.pyEight.exceptions import RequestError


@pytest.mark.asyncio
async def test_a_failed_user_update_raises_update_failed():
    entry = SimpleNamespace(
        entry_id="entry", title="Pod", data={"username": "user", "password": "password"}
    )
    hass = MagicMock()
    hass.data = {}
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    eight = MagicMock()
    eight.start = AsyncMock(return_value=True)
    eight.device_id = "pod"
    eight.device_data = {}
    eight.has_speaker = False
    eight.users = {}
    eight.update_user_data = AsyncMock(side_effect=RequestError("timeout"))
    coordinator = MagicMock()
    coordinator.async_config_entry_first_refresh = AsyncMock()

    with (
        patch("custom_components.eight_sleep.EightSleep", return_value=eight),
        patch("custom_components.eight_sleep.async_get_clientsession"),
        patch("custom_components.eight_sleep.get_async_client"),
        patch(
            "custom_components.eight_sleep.DataUpdateCoordinator",
            return_value=coordinator,
        ) as coordinator_class,
    ):
        await async_setup_entry(hass, entry)

    update_methods = {
        call.kwargs["name"]: call.kwargs["update_method"]
        for call in coordinator_class.call_args_list
    }
    with pytest.raises(UpdateFailed):
        await update_methods["eight_sleep_user"]()
