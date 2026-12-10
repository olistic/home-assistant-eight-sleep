"""Turning the bed on must leave it in Autopilot.

On turn-on, the thermostat re-applied its last known target, which is the
level the side last ran at (often the alarm's warm-up) rather than the level
Autopilot would choose now. The Eight Sleep app turns the side on at
Autopilot's level. Only a temperature set while the side was off is applied.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.components.climate import HVACMode

from custom_components.eight_sleep.climate import EightSleepThermostat


def _thermostat(off_setpoint=None):
    entity = MagicMock()
    entity._command_lock = asyncio.Lock()
    entity._pending_hvac_mode_request_id = 1
    entity._attr_native_target_temperature = 35
    entity._off_setpoint = off_setpoint
    entity._user_obj.turn_on_side = AsyncMock()
    entity._async_apply_heating_level = AsyncMock()
    entity.coordinator.async_request_refresh = AsyncMock()
    entity.min_temp = 13
    entity.max_temp = 43
    return entity


@pytest.mark.asyncio
async def test_turning_on_keeps_autopilot_level():
    entity = _thermostat()

    await EightSleepThermostat._async_set_hvac_mode(entity, HVACMode.HEAT_COOL, 1)

    entity._user_obj.turn_on_side.assert_awaited_once()
    entity._async_apply_heating_level.assert_not_awaited()


@pytest.mark.asyncio
async def test_turning_on_applies_a_temperature_set_while_off():
    entity = _thermostat(off_setpoint=30)

    await EightSleepThermostat._async_set_hvac_mode(entity, HVACMode.HEAT_COOL, 1)

    entity._async_apply_heating_level.assert_awaited_once_with(30)
    assert entity._off_setpoint is None


@pytest.mark.asyncio
async def test_setting_a_temperature_while_off_stores_it_for_turn_on():
    entity = _thermostat()
    entity._should_defer_temperature = MagicMock(return_value=True)

    await EightSleepThermostat.async_set_temperature(entity, temperature=30)

    assert entity._off_setpoint == 30
    entity._async_apply_heating_level.assert_not_awaited()
