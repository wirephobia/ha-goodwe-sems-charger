"""Small client for the GoodWe SEMS+ cloud, just enough to run an EV charger.

Worked out from the SEMS+ website (semsplus.goodwe.com). It is not a published
API and GoodWe can change it at any time.

How it works:
- Log in with POST .../auth/cross-login. The password is sent as
  base64(md5 hex of the password). The reply holds uid, token and "api",
  the regional gateway (for example https://au-gateway.semsportal.com/web/sems).
- Every request carries two headers:
    token:        the login reply as compact JSON, plus "language"
    X-Signature:  base64("<sha256 hex of 'ts@uid@token'>@<ts>"), ts in ms
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import time
from dataclasses import dataclass
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

LOGIN_URL = "https://semsplus.goodwe.com/web/sems/sems-user/api/v1/auth/cross-login"
CLIENT = "semsPlusWeb"
LANGUAGE = "en"
OK_CODES = {"00000", "0", 0}
TIMEOUT = aiohttp.ClientTimeout(total=30)
# SEMS+ answers "parameter error" to requests without a browser User-Agent.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
)


class SemsError(Exception):
    """Anything that went wrong talking to SEMS+."""


class SemsAuthError(SemsError):
    """The account or password was refused."""


class SemsMfaRequired(SemsAuthError):
    """The account has two-step sign-in, which this client can't do."""


@dataclass
class Charger:
    sn: str
    plant_id: str
    model: str
    name: str
    plant_name: str


def _signature(uid: str, token: str) -> str:
    ts = str(int(time.time() * 1000))
    digest = hashlib.sha256(f"{ts}@{uid}@{token}".encode()).hexdigest()
    return base64.b64encode(f"{digest}@{ts}".encode()).decode()


def _compact(obj: dict[str, Any]) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


class SemsClient:
    """Logs in on demand and logs in again once if a call is refused."""

    def __init__(self, session: aiohttp.ClientSession, account: str, password: str) -> None:
        self._session = session
        self._account = account
        self._password = password
        self._login: dict[str, Any] | None = None
        self._lock = asyncio.Lock()

    # ---- login -------------------------------------------------------------

    async def login(self) -> dict[str, Any]:
        pwd_md5 = hashlib.md5(self._password.encode()).hexdigest()
        body = {
            "account": self._account,
            "pwd": base64.b64encode(pwd_md5.encode()).decode(),
            "agreement": 1,
            "isLocal": False,
            "isChinese": False,
        }
        blank = {"uid": "", "timestamp": 0, "token": "", "client": CLIENT, "version": "", "language": LANGUAGE}
        headers = {
            "Content-Type": "application/json",
            "token": _compact(blank),
            "X-Signature": _signature("", ""),
            "currentLang": LANGUAGE,
            "User-Agent": USER_AGENT,
        }
        try:
            async with self._session.post(LOGIN_URL, json=body, headers=headers, timeout=TIMEOUT) as resp:
                payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise SemsError(f"Login request failed: {err}") from err
        code = payload.get("code") if isinstance(payload, dict) else None
        data = payload.get("data") if isinstance(payload, dict) else None
        if code not in OK_CODES or not isinstance(data, dict):
            msg = (payload or {}).get("errorMsg") or (payload or {}).get("description") or code
            _LOGGER.warning(
                "SEMS+ refused the login: code=%s translationCode=%s message=%s",
                code,
                (payload or {}).get("translationCode"),
                msg,
            )
            raise SemsAuthError(f"Login refused ({code}): {msg}")
        if data.get("mfaRequired"):
            raise SemsMfaRequired("This SEMS+ account needs two-step sign-in")
        if not data.get("token") or not data.get("api"):
            raise SemsError("Login reply had no token or gateway address")
        self._login = data
        _LOGGER.debug("Logged in to SEMS+, gateway %s", data.get("api"))
        return data

    # ---- signed calls ------------------------------------------------------

    async def _call(self, method: str, path: str, *, params=None, body=None) -> Any:
        for attempt in (1, 2):
            async with self._lock:
                if self._login is None:
                    await self.login()
                login = self._login
            headers = {
                "Content-Type": "application/json",
                "token": _compact({**login, "language": LANGUAGE}),
                "X-Signature": _signature(str(login.get("uid", "")), str(login.get("token", ""))),
                "currentLang": LANGUAGE,
            "User-Agent": USER_AGENT,
            }
            url = str(login["api"]).rstrip("/") + path
            try:
                async with self._session.request(
                    method, url, params=params, json=body, headers=headers, timeout=TIMEOUT
                ) as resp:
                    status = resp.status
                    payload = await resp.json(content_type=None)
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
                raise SemsError(f"{method} {path} failed: {err}") from err
            code = payload.get("code") if isinstance(payload, dict) else None
            if status == 200 and code in OK_CODES:
                return payload.get("data")
            # Probably an expired login: log in again once and retry.
            if attempt == 1:
                _LOGGER.debug("%s %s returned %s/%s, logging in again", method, path, status, code)
                async with self._lock:
                    self._login = None
                continue
            msg = (payload or {}).get("errorMsg") or (payload or {}).get("description") if isinstance(payload, dict) else payload
            raise SemsError(f"{method} {path} refused ({status}/{code}): {msg}")
        raise SemsError("unreachable")

    # ---- discovery -----------------------------------------------------------

    async def find_chargers(self) -> list[Charger]:
        stations = await self._call(
            "POST", "/sems-plant/api/stations/simple-query", body={"current": 1, "size": 50, "shared": False}
        )
        found: list[Charger] = []
        for st in (stations or {}).get("dataList", []):
            devices = await self._call(
                "POST",
                "/sems-plant/api/web/device/station/page",
                body={"stationId": st["id"], "current": 1, "size": 100},
            )
            for dev in (devices or {}).get("dataList", []):
                if dev.get("deviceType") == "EV_CHARGER":
                    found.append(
                        Charger(
                            sn=dev["sn"],
                            plant_id=st["id"],
                            model=dev.get("model") or "",
                            name=dev.get("name") or dev["sn"],
                            plant_name=st.get("name") or "",
                        )
                    )
        return found

    # ---- charger -------------------------------------------------------------

    async def detail(self, ch: Charger) -> dict[str, Any]:
        data = await self._call(
            "POST", "/sems-remote/api/ev-charger/detail", body={"sn": ch.sn, "productModel": ch.model}
        )
        return data or {}

    async def last_charge(self, ch: Charger) -> dict[str, Any]:
        data = await self._call(
            "GET",
            "/sems-plant/api/v1/chargePile/getLastCharge",
            params={"chargeSn": ch.sn, "pwId": ch.plant_id},
        )
        return data or {}

    async def start_charge(self, ch: Charger) -> Any:
        return await self._call(
            "POST",
            "/sems-remote/api/ev-charger/startCharge",
            body={"sn": ch.sn, "plantId": ch.plant_id, "productModel": ch.model},
        )

    async def stop_charge(self, ch: Charger) -> Any:
        return await self._call(
            "POST",
            "/sems-remote/api/ev-charger/stopCharge",
            body={"sn": ch.sn, "plantId": ch.plant_id, "productModel": ch.model},
        )
