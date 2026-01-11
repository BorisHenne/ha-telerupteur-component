"""Light platform for telerupteur."""
import logging
import asyncio
import voluptuous as vol

from homeassistant.components.light import (
    LightEntity,
    PLATFORM_SCHEMA,
    COLOR_MODE_ONOFF,
)
from homeassistant.util import slugify
from homeassistant.core import DOMAIN as HA_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    CONF_NAME,
    CONF_UNIQUE_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.helpers.reload import async_setup_reload_service
import homeassistant.helpers.config_validation as cv

from .const import (
    DEFAULT_NAME,
    DOMAIN,
    PLATFORMS,
    CONF_INPUT,
    CONF_OUTPUT,
    ICON,
    OUPTUT_DURATION,
)

_LOGGER: logging.Logger = logging.getLogger(__package__)

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_OUTPUT): cv.entity_id,
        vol.Required(CONF_INPUT): cv.entity_id,  # kept for config compatibility
        vol.Optional(CONF_NAME, default=DEFAULT_NAME): cv.string,
        vol.Optional(CONF_UNIQUE_ID, default="none"): cv.string,
    }
)


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up the telerupteur platform."""
    await async_setup_reload_service(hass, DOMAIN, PLATFORMS)

    parameters = {
        "name": config.get(CONF_NAME),
        "unique_id": config.get(CONF_UNIQUE_ID),
        "light_command_id": config.get(CONF_OUTPUT),
        "light_state_id": config.get(CONF_INPUT),
    }

    telerupteur = TelerupteurLight(**parameters)
    async_add_entities([telerupteur])


class TelerupteurLight(LightEntity):
    """Telerupteur light class."""

    _attr_supported_color_modes = {COLOR_MODE_ONOFF}

    def __init__(self, **kwargs):
        self._name = kwargs.get("name")
        self._unique_id = kwargs.get("unique_id")
        self._light_command_id = kwargs.get("light_command_id")
        self._light_state_id = kwargs.get("light_state_id")

        # Internal state (assume OFF at startup)
        self._is_on: bool = False

        if self._unique_id == "none":
            self._unique_id = slugify(f"{DOMAIN}_{self._name}_{self._light_command_id}")

        self._lock = asyncio.Lock()

    # === Base properties ===

    @property
    def should_poll(self) -> bool:
        return False

    @property
    def name(self):
        return self._name

    @property
    def unique_id(self):
        return self._unique_id

    @property
    def is_on(self):
        return self._is_on

    @property
    def icon(self):
        return ICON

    # === Telerupteur impulse ===

    async def _toggle_light(self):
        """Send impulse to the telerupteur."""
        async with self._lock:
            data = {ATTR_ENTITY_ID: self._light_command_id}

            _LOGGER.debug("Telerupteur SEND PULSE ON %s", self._light_command_id)
            await self.hass.services.async_call(
                "switch", SERVICE_TURN_ON, data, blocking=False
            )
            await asyncio.sleep(OUPTUT_DURATION)
            await self.hass.services.async_call(
                "switch", SERVICE_TURN_OFF, data, blocking=False
            )

    # === ON / OFF commands ===

    async def async_turn_on(self, **kwargs):
        """Turn ON -> send impulse, set internal state to ON."""
        self.hass.async_create_task(self._toggle_light())
        self._is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        """Turn OFF -> send impulse, set internal state to OFF."""
        self.hass.async_create_task(self._toggle_light())
        self._is_on = False
        self.async_write_ha_state()
