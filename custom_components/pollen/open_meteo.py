"""Open-Meteo Air Quality API client + parser for pollen."""

from __future__ import annotations

import json
import math
import unicodedata
from http import HTTPStatus
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    API_KEYS,
    API_TO_SPECIES,
    ATTRIBUTION,
    FORECAST_DAYS,
    OPEN_METEO_URL,
    PROVIDER_OPEN_METEO,
    UNIT_GRAINS,
)
from .levels import LEVEL_NONE, level_for_grains, level_label
from .models import DailyPeak, ForecastPoint, PollenSnapshot, SpeciesReading
from .times import generated_at_iso

COORDINATE_DECIMALS = 2
MAX_ERROR_BYTES = 512
MAX_REASON_CHARS = 120
MAX_UTC_OFFSET_SECONDS = 86400


class OpenMeteoError(Exception):
    """Raised when the Open-Meteo request fails."""


class OutOfCoverageError(OpenMeteoError):
    """Raised when the location has no CAMS pollen data."""


def _as_finite_float(value: Any) -> float | None:
    """Return a finite float, or None for missing / non-numeric / non-finite values.

    Rejects bool (which is a subclass of int) and NaN/Inf so they never become
    sensor state.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if math.isfinite(number):
            return number
    return None


def _as_coord(value: Any, fallback: float) -> float:
    """Coerce API lat/lon to float, falling back to the requested coordinate."""
    number = _as_finite_float(value)
    return number if number is not None else float(fallback)


def daily_peaks(times: list[str], values: list[float | None]) -> list[DailyPeak]:
    """Collapse an hourly series into per-calendar-day maxima."""
    by_date: dict[str, list[float]] = {}
    for t, value in zip(times, values, strict=False):
        if value is None:
            continue
        date = t[:10]
        by_date.setdefault(date, []).append(value)
    return [
        DailyPeak(date=date, value=max(vals)) for date, vals in sorted(by_date.items())
    ]


def _utc_offset(value: Any) -> int:
    """UTC offset in seconds, or 0 when missing, non-numeric or out of range."""
    number = _as_finite_float(value)
    if number is None or abs(number) >= MAX_UTC_OFFSET_SECONDS:
        return 0
    return int(number)


def _as_list(value: Any, what: str) -> list[Any]:
    """A JSON array, treating absent/null as empty; anything else is an error."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise OpenMeteoError(f"Unexpected Open-Meteo response ({what})")
    return value


def _clean(text: str, limit: int = MAX_REASON_CHARS) -> str:
    """Printable, single-line, length-capped text safe for state and logs."""
    printable = "".join(
        ch if not unicodedata.category(ch).startswith("C") else " " for ch in text
    )
    return " ".join(printable.split())[:limit]


def _error_reason(raw: bytes) -> str | None:
    """The sanitized ``reason`` of an Open-Meteo ``{"error": true}`` body, if any."""
    try:
        body = json.loads(raw)
    except ValueError:
        return None
    if isinstance(body, dict) and body.get("error"):
        reason = body.get("reason")
        if isinstance(reason, str):
            return _clean(reason) or None
    return None


def _overall(readings: dict[str, SpeciesReading]) -> tuple[int, str | None]:
    """Highest severity level and the dominant species at that level."""
    overall_level = LEVEL_NONE
    dominant: str | None = None
    for species, reading in readings.items():
        if reading.level is None:
            continue
        if reading.level > overall_level:
            overall_level = reading.level
            dominant = species
        elif (
            reading.level == overall_level
            and reading.level > LEVEL_NONE
            and reading.current is not None
            and dominant is not None
        ):
            prev = readings[dominant]
            if prev.current is None or reading.current > prev.current:
                dominant = species
            elif reading.current == prev.current and species < dominant:
                # Same grains: alphabetical species key wins.
                dominant = species
    if overall_level == LEVEL_NONE:
        dominant = None
    return overall_level, dominant


def parse_response(
    data: dict[str, Any],
    *,
    requested_lat: float,
    requested_lon: float,
) -> PollenSnapshot:
    """Parse an Open-Meteo air-quality JSON payload into a snapshot."""
    current_raw = data.get("current")
    hourly_raw = data.get("hourly")
    if current_raw is None:
        current_raw = {}
    if hourly_raw is None:
        hourly_raw = {}
    if not isinstance(current_raw, dict) or not isinstance(hourly_raw, dict):
        raise OpenMeteoError("Unexpected Open-Meteo response shape")

    current: dict[str, Any] = current_raw
    hourly: dict[str, Any] = hourly_raw
    times = _as_list(hourly.get("time"), "time")
    if not all(isinstance(t, str) for t in times):
        raise OpenMeteoError("Unexpected Open-Meteo response (time)")

    any_value = False
    readings: dict[str, SpeciesReading] = {}

    for api_key in API_KEYS:
        species = API_TO_SPECIES[api_key]
        cur = _as_finite_float(current.get(api_key))
        if cur is not None:
            any_value = True
        series_raw = _as_list(hourly.get(api_key), api_key)
        # Pad / trim to times length
        if len(series_raw) < len(times):
            series_raw = series_raw + [None] * (len(times) - len(series_raw))
        elif len(series_raw) > len(times):
            series_raw = series_raw[: len(times)]

        series: list[float | None] = [_as_finite_float(v) for v in series_raw]
        if any(v is not None for v in series):
            any_value = True

        lvl = level_for_grains(species, cur)
        hourly_points = tuple(
            ForecastPoint(t=t, value=v) for t, v in zip(times, series, strict=False)
        )
        readings[species] = SpeciesReading(
            species=species,
            current=cur,
            unit=UNIT_GRAINS,
            level=lvl,
            level_label=level_label(lvl),
            forecast_hourly=hourly_points,
            forecast_daily=tuple(daily_peaks(times, series)),
        )

    if not any_value:
        raise OutOfCoverageError(
            "Open-Meteo returned no pollen data for this location "
            "(CAMS European coverage only)."
        )

    overall_level, dominant = _overall(readings)

    generated = current.get("time")
    offset = _utc_offset(data.get("utc_offset_seconds"))
    generated_at = (
        generated_at_iso(generated, utc_offset_seconds=offset)
        if isinstance(generated, str)
        else None
    )

    return PollenSnapshot(
        provider=PROVIDER_OPEN_METEO,
        latitude=_as_coord(data.get("latitude"), requested_lat),
        longitude=_as_coord(data.get("longitude"), requested_lon),
        generated_at=generated_at,
        readings=readings,
        overall_level=overall_level,
        overall_level_label=level_label(overall_level),
        dominant_species=dominant,
        in_coverage=True,
        attribution=ATTRIBUTION,
    )


async def fetch_pollen(
    session: ClientSession,
    latitude: float,
    longitude: float,
) -> PollenSnapshot:
    """Fetch and parse pollen from Open-Meteo."""
    params: dict[str, str | int | float] = {
        # ~1 km precision is plenty for the ~11 km CAMS grid; avoids sending the
        # exact home location to a third party.
        "latitude": round(latitude, COORDINATE_DECIMALS),
        "longitude": round(longitude, COORDINATE_DECIMALS),
        "current": ",".join(API_KEYS),
        "hourly": ",".join(API_KEYS),
        "forecast_days": FORECAST_DAYS,
        "timezone": "auto",
    }
    try:
        async with session.get(
            OPEN_METEO_URL,
            params=params,
            timeout=ClientTimeout(total=30),
        ) as resp:
            if resp.status != HTTPStatus.OK:
                reason = _error_reason(await resp.content.read(MAX_ERROR_BYTES))
                message = f"Open-Meteo returned HTTP {resp.status}"
                raise OpenMeteoError(f"{message}: {reason}" if reason else message)
            data = await resp.json(content_type=None)
    except TimeoutError as err:
        raise OpenMeteoError("Open-Meteo request timed out") from err
    except ClientError as err:
        # Only the exception class: aiohttp messages can embed the request URL.
        raise OpenMeteoError(
            f"Open-Meteo request failed ({type(err).__name__})"
        ) from err
    except ValueError as err:
        raise OpenMeteoError("Open-Meteo returned an unreadable response") from err

    if not isinstance(data, dict):
        raise OpenMeteoError("Unexpected Open-Meteo response")
    if data.get("error"):
        reason = data.get("reason")
        raise OpenMeteoError(
            (_clean(reason) if isinstance(reason, str) else "") or "Open-Meteo error"
        )

    return parse_response(data, requested_lat=latitude, requested_lon=longitude)
