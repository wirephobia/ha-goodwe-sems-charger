"""Config flow: the user enters the SEMS+ login, then picks the charger."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Charger, SemsAuthError, SemsClient, SemsError, SemsMfaRequired
from .const import CONF_MODEL, CONF_NAME, CONF_PLANT_ID, CONF_SN, DOMAIN


class SemsChargerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._login: dict[str, Any] = {}
        self._chargers: list[Charger] = []

    async def _try_login(self, user_input: dict[str, Any]) -> tuple[list[Charger], str | None]:
        client = SemsClient(
            async_get_clientsession(self.hass), user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
        )
        try:
            await client.login()
            return await client.find_chargers(), None
        except SemsMfaRequired:
            return [], "mfa_required"
        except SemsAuthError:
            return [], "invalid_auth"
        except SemsError:
            return [], "cannot_connect"

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            chargers, error = await self._try_login(user_input)
            if error:
                errors["base"] = error
            elif not chargers:
                errors["base"] = "no_chargers"
            else:
                self._login = user_input
                self._chargers = chargers
                if len(chargers) == 1:
                    return await self._create(chargers[0])
                return await self.async_step_pick()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=(user_input or {}).get(CONF_USERNAME, "")): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    async def async_step_pick(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            ch = next(c for c in self._chargers if c.sn == user_input[CONF_SN])
            return await self._create(ch)
        options = {c.sn: f"{c.name} ({c.plant_name})" for c in self._chargers}
        return self.async_show_form(step_id="pick", data_schema=vol.Schema({vol.Required(CONF_SN): vol.In(options)}))

    async def _create(self, ch: Charger) -> ConfigFlowResult:
        await self.async_set_unique_id(ch.sn)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=ch.name,
            data={
                **self._login,
                CONF_SN: ch.sn,
                CONF_PLANT_ID: ch.plant_id,
                CONF_MODEL: ch.model,
                CONF_NAME: ch.name,
            },
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            login = {CONF_USERNAME: entry.data[CONF_USERNAME], CONF_PASSWORD: user_input[CONF_PASSWORD]}
            _, error = await self._try_login(login)
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data_updates=login)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
        )
