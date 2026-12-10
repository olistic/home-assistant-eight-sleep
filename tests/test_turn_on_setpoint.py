"""Turning the bed on must leave it in Autopilot.

On turn-on, the thermostat re-applied its last known target, which is the
level the side last ran at (often the alarm's warm-up) rather than the level
Autopilot would choose now. The Eight Sleep app turns the side on at
Autopilot's level. Only a temperature set while the side was off is applied.

HomeKit sends the displayed temperature along with every power change, as a
separate concurrent call, so these tests drive a real entity concurrently.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.components.climate import HVACMode

from custom_components.eight_sleep.climate import EightSleepThermostat

AUTOPILOT = 25.0
OLD_LEVEL = 35.0


def _thermostat(bed_state="off", target_level=None, autopilot=AUTOPILOT):
    hass = SimpleNamespace(
        config=SimpleNamespace(units=SimpleNamespace(temperature_unit="°C")),
        async_create_task=lambda coro: asyncio.get_running_loop().create_task(coro),
    )
    user = MagicMock()
    user.bed_state_type = bed_state
    user.corrected_side_for_key = "left"
    user.get_autopilot_target_temp.return_value = autopilot
    user.turn_on_side = AsyncMock()
    user.turn_off_side = AsyncMock()
    user.set_heating_level = AsyncMock()
    eight = MagicMock()
    eight.device_data = {} if target_level is None else {"leftTargetHeatingLevel": target_level}
    eight.update_device_data = AsyncMock()
    coordinator = MagicMock()
    coordinator.async_refresh = AsyncMock()
    coordinator.async_request_refresh = AsyncMock()
    entity = EightSleepThermostat(MagicMock(), coordinator, eight, user, "bed_state", hass)
    entity.hass = hass
    entity.async_write_ha_state = MagicMock()
    entity._attr_native_target_temperature = OLD_LEVEL
    return entity, user


@pytest.mark.asyncio
async def test_turning_on_keeps_autopilot_level():
    entity, user = _thermostat()

    await entity.async_set_hvac_mode(HVACMode.HEAT_COOL)

    user.turn_on_side.assert_awaited_once()
    user.set_heating_level.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("autopilot", [AUTOPILOT, None])
async def test_homekit_turning_on_with_the_shown_temperature_keeps_autopilot(autopilot):
    entity, user = _thermostat(autopilot=autopilot)
    shown = entity.target_temperature

    await asyncio.gather(
        entity.async_set_hvac_mode(HVACMode.HEAT_COOL),
        entity.async_set_temperature(temperature=shown),
    )

    user.turn_on_side.assert_awaited_once()
    user.set_heating_level.assert_not_awaited()


@pytest.mark.asyncio
async def test_homekit_turning_off_does_not_store_the_shown_temperature():
    entity, user = _thermostat(bed_state="smart:bedtime", target_level=50)
    shown = entity.target_temperature

    await asyncio.gather(
        entity.async_set_hvac_mode(HVACMode.OFF),
        entity.async_set_temperature(temperature=shown),
    )

    user.turn_off_side.assert_awaited_once()
    assert entity._off_setpoint is None
    user.set_heating_level.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_temperature_set_while_off_is_applied_once_at_turn_on():
    entity, user = _thermostat()

    await entity.async_set_temperature(temperature=30)
    assert entity._off_setpoint == 30
    assert entity.target_temperature == 30
    user.set_heating_level.assert_not_awaited()

    await entity.async_set_hvac_mode(HVACMode.HEAT_COOL)

    user.set_heating_level.assert_awaited_once()
    assert entity._off_setpoint is None


@pytest.mark.asyncio
async def test_turning_on_with_a_new_temperature_applies_it():
    entity, user = _thermostat()

    await entity.async_set_temperature(hvac_mode=HVACMode.HEAT_COOL, temperature=30)

    user.turn_on_side.assert_awaited_once()
    user.set_heating_level.assert_awaited_once()


@pytest.mark.asyncio
async def test_turning_on_elsewhere_drops_a_temperature_set_while_off():
    entity, user = _thermostat()
    await entity.async_set_temperature(temperature=30)

    user.bed_state_type = "smart:bedtime"
    entity._handle_coordinator_update()

    assert entity._off_setpoint is None
