"""Tests for Open-Meteo pollen parsing and HTTP client."""

from __future__ import annotations

from typing import Any

import pytest
from aiohttp import ClientConnectionError
from custom_components.pollen.const import OPEN_METEO_URL
from custom_components.pollen.open_meteo import (
    OpenMeteoError,
    OutOfCoverageError,
    daily_peaks,
    fetch_pollen,
    parse_response,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from .conftest import build_payload


def _payload(
    *,
    current: dict,
    hourly_times: list[str],
    hourly: dict[str, list],
    latitude: float = 52.5,
    longitude: float = 13.4,
) -> dict:
    return {
        "latitude": latitude,
        "longitude": longitude,
        "current": {"time": "2026-06-19T12:00", **current},
        "hourly": {"time": hourly_times, **hourly},
    }


def _null_species() -> dict[str, None]:
    return {
        "alder_pollen": None,
        "birch_pollen": None,
        "grass_pollen": None,
        "mugwort_pollen": None,
        "olive_pollen": None,
        "ragweed_pollen": None,
    }


def _zero_species() -> dict[str, float]:
    return {
        "alder_pollen": 0.0,
        "birch_pollen": 0.0,
        "grass_pollen": 0.0,
        "mugwort_pollen": 0.0,
        "olive_pollen": 0.0,
        "ragweed_pollen": 0.0,
    }


def test_daily_peaks_take_max_per_day() -> None:
    times = [
        "2026-06-19T00:00",
        "2026-06-19T12:00",
        "2026-06-20T00:00",
        "2026-06-20T18:00",
    ]
    values = [10.0, 40.0, None, 15.0]
    peaks = daily_peaks(times, values)
    assert [(p.date, p.value) for p in peaks] == [
        ("2026-06-19", 40.0),
        ("2026-06-20", 15.0),
    ]


def test_parse_in_coverage_builds_readings_and_overall() -> None:
    times = ["2026-06-19T00:00", "2026-06-19T01:00", "2026-06-20T00:00"]
    data = _payload(
        current={
            "alder_pollen": 0.0,
            "birch_pollen": 25.0,
            "grass_pollen": 60.0,
            "mugwort_pollen": 0.0,
            "olive_pollen": 0.0,
            "ragweed_pollen": 0.0,
        },
        hourly_times=times,
        hourly={
            "alder_pollen": [0.0, 0.0, 0.0],
            "birch_pollen": [20.0, 30.0, 10.0],
            "grass_pollen": [40.0, 60.0, 55.0],
            "mugwort_pollen": [0.0, 0.0, 0.0],
            "olive_pollen": [0.0, 0.0, 0.0],
            "ragweed_pollen": [0.0, 0.0, 0.0],
        },
    )
    snap = parse_response(data, requested_lat=52.52, requested_lon=13.41)
    assert snap.provider == "open_meteo"
    assert snap.in_coverage is True
    assert snap.readings["grass"].current == 60.0
    assert snap.readings["grass"].level_label == "high"
    assert snap.readings["birch"].level_label == "low"
    assert snap.overall_level_label == "high"
    assert snap.dominant_species == "grass"
    assert len(snap.readings["grass"].forecast_hourly) == 3
    assert snap.readings["grass"].forecast_daily[0].value == 60.0
    assert snap.overall_hourly()[1].value == 60.0
    assert "Open-Meteo" in snap.attribution


def test_parse_all_null_is_out_of_coverage() -> None:
    times = ["2026-06-19T00:00"]
    nulls = _null_species()
    data = _payload(
        current=nulls,
        hourly_times=times,
        hourly={k: [None] for k in nulls},
    )
    with pytest.raises(OutOfCoverageError):
        parse_response(data, requested_lat=40.71, requested_lon=-74.01)


def test_parse_all_zero_is_in_coverage_none() -> None:
    times = ["2026-06-19T00:00"]
    zeros = _zero_species()
    data = _payload(
        current=zeros,
        hourly_times=times,
        hourly={k: [0.0] for k in zeros},
    )
    snap = parse_response(data, requested_lat=52.52, requested_lon=13.41)
    assert snap.in_coverage is True
    assert snap.overall_level == 0
    assert snap.overall_level_label == "none"
    assert snap.dominant_species is None


def test_parse_rejects_non_dict_current() -> None:
    data = {
        "latitude": 52.5,
        "longitude": 13.4,
        "current": ["not", "a", "dict"],
        "hourly": {"time": ["2026-06-19T00:00"]},
    }
    with pytest.raises(OpenMeteoError, match="shape"):
        parse_response(data, requested_lat=52.5, requested_lon=13.4)


def test_parse_rejects_non_dict_hourly() -> None:
    data = {
        "latitude": 52.5,
        "longitude": 13.4,
        "current": {},
        "hourly": "nope",
    }
    with pytest.raises(OpenMeteoError, match="shape"):
        parse_response(data, requested_lat=52.5, requested_lon=13.4)


def test_parse_rejects_bool_and_nan_as_missing() -> None:
    times = ["2026-06-19T00:00"]
    current = _null_species()
    current["grass_pollen"] = True  # type: ignore[assignment]
    current["birch_pollen"] = float("nan")  # type: ignore[assignment]
    hourly = {k: [None] for k in _null_species()}
    hourly["grass_pollen"] = [True]  # type: ignore[list-item]
    hourly["birch_pollen"] = [float("nan")]
    # All non-finite / bool → treated as null → out of coverage
    data = _payload(current=current, hourly_times=times, hourly=hourly)
    with pytest.raises(OutOfCoverageError):
        parse_response(data, requested_lat=52.5, requested_lon=13.4)


def test_parse_generated_at_is_timezone_aware() -> None:
    times = ["2026-06-19T00:00"]
    zeros = _zero_species()
    data = _payload(
        current=zeros,
        hourly_times=times,
        hourly={k: [0.0] for k in zeros},
    )
    data["utc_offset_seconds"] = 7200
    snap = parse_response(data, requested_lat=52.5, requested_lon=13.4)
    assert snap.generated_at == "2026-06-19T12:00:00+02:00"


def test_parse_falls_back_to_requested_coords() -> None:
    times = ["2026-06-19T00:00"]
    zeros = _zero_species()
    data = _payload(
        current=zeros,
        hourly_times=times,
        hourly={k: [0.0] for k in zeros},
        latitude="bad",  # type: ignore[arg-type]
        longitude=float("nan"),
    )
    snap = parse_response(data, requested_lat=52.52, requested_lon=13.41)
    assert snap.latitude == 52.52
    assert snap.longitude == 13.41


def test_dominant_higher_grains_wins_same_level() -> None:
    """Equal severity: higher grains wins (both birch/alder in low band)."""
    times = ["2026-06-19T00:00"]
    # birch onset 20 peak 100 → 30 is low; alder onset 45 peak 80 → 50 is low
    current = _zero_species()
    current["birch_pollen"] = 30.0
    current["alder_pollen"] = 50.0
    data = _payload(
        current=current,
        hourly_times=times,
        hourly={k: [current[k]] for k in current},
    )
    snap = parse_response(data, requested_lat=52.5, requested_lon=13.4)
    assert snap.readings["birch"].level == snap.readings["alder"].level == 1
    assert snap.dominant_species == "alder"


def test_dominant_alphabetical_tie_break() -> None:
    """Equal level and equal grains → alphabetical species key."""
    times = ["2026-06-19T00:00"]
    # grass and mugwort share onset 3 / peak 50 → 10 is low for both
    current = _zero_species()
    current["grass_pollen"] = 10.0
    current["mugwort_pollen"] = 10.0
    data = _payload(
        current=current,
        hourly_times=times,
        hourly={k: [current[k]] for k in current},
    )
    snap = parse_response(data, requested_lat=52.5, requested_lon=13.4)
    assert snap.readings["grass"].level == snap.readings["mugwort"].level == 1
    assert snap.dominant_species == "grass"


def test_overall_forecast_is_max_grains_not_severity() -> None:
    """Birch 90 (medium) beats grass 20 (low) for state; forecast value is 90."""
    times = ["2026-06-19T00:00", "2026-06-19T01:00"]
    current = _zero_species()
    current["birch_pollen"] = 90.0  # medium (mid=60, peak=100)
    current["grass_pollen"] = 20.0  # low (mid=26.5, peak=50)
    data = _payload(
        current=current,
        hourly_times=times,
        hourly={
            **{k: [0.0, 0.0] for k in current},
            "birch_pollen": [90.0, 80.0],
            "grass_pollen": [20.0, 25.0],
        },
    )
    snap = parse_response(data, requested_lat=52.5, requested_lon=13.4)
    assert snap.overall_level_label == "medium"
    assert snap.dominant_species == "birch"
    assert snap.overall_hourly()[0].value == 90.0
    assert snap.overall_hourly()[1].value == 80.0
    assert snap.overall_daily()[0].value == 90.0


# --- malformed payloads (parser) --------------------------------------------


def _valid(**patch: Any) -> dict[str, Any]:
    data = build_payload()
    data.update(patch)
    return data


def _parse(data: dict[str, Any]) -> Any:
    return parse_response(data, requested_lat=52.5, requested_lon=13.4)


@pytest.mark.parametrize(
    "offset", [10**9, -(10**9), 86400, float("nan"), float("inf"), True, "x", None]
)
def test_parse_malformed_offset_falls_back_to_utc(offset: Any) -> None:
    snap = _parse(_valid(utc_offset_seconds=offset))
    assert snap.generated_at is not None
    assert snap.generated_at.endswith("+00:00")


def test_parse_valid_offset_is_applied() -> None:
    snap = _parse(_valid(utc_offset_seconds=3600))
    assert snap.generated_at == "2026-11-29T10:00:00+01:00"


@pytest.mark.parametrize("times", [[1, 2], [None], 5, "abc", {"a": 1}])
def test_parse_malformed_times_raise_provider_error(times: Any) -> None:
    data = _valid()
    data["hourly"]["time"] = times
    with pytest.raises(OpenMeteoError):
        _parse(data)


@pytest.mark.parametrize("series", [5, "abc", {"a": 1}, True])
def test_parse_malformed_series_raise_provider_error(series: Any) -> None:
    data = _valid()
    data["hourly"]["birch_pollen"] = series
    with pytest.raises(OpenMeteoError):
        _parse(data)


@pytest.mark.parametrize("hourly", [[], "x", 5])
def test_parse_malformed_hourly_container_raises(hourly: Any) -> None:
    data = _valid()
    data["hourly"] = hourly
    with pytest.raises(OpenMeteoError):
        _parse(data)


@pytest.mark.parametrize("missing", [None, "absent"])
def test_parse_absent_or_null_series_is_valid_and_empty(missing: Any) -> None:
    data = _valid()
    if missing is None:
        data["hourly"]["olive_pollen"] = None
    else:
        del data["hourly"]["olive_pollen"]
    snap = _parse(data)
    assert snap.readings["olive"].forecast_daily == ()
    assert len(snap.readings["olive"].forecast_hourly) == len(data["hourly"]["time"])


# --- fetch_pollen (HTTP layer) ----------------------------------------------


async def test_fetch_pollen_success(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    snap = await fetch_pollen(async_get_clientsession(hass), 52.52, 13.41)
    assert snap.overall_level_label == "low"
    assert snap.dominant_species == "birch"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"text": "<html>captive portal</html>"},
        {"text": ""},
        {"json": ["not", "a", "dict"]},
        {"json": "just a string"},
    ],
)
async def test_fetch_pollen_undecodable_200_is_provider_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, kwargs: dict[str, Any]
) -> None:
    if "text" in kwargs:
        aioclient_mock.get(OPEN_METEO_URL, text=kwargs["text"])
    else:
        aioclient_mock.get(OPEN_METEO_URL, json=kwargs["json"])
    with pytest.raises(OpenMeteoError):
        await fetch_pollen(async_get_clientsession(hass), 52.52, 13.41)


async def test_fetch_pollen_http_error_message_has_no_body(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(
        OPEN_METEO_URL, status=502, text="<html>secret upstream detail</html>"
    )
    with pytest.raises(OpenMeteoError) as err:
        await fetch_pollen(async_get_clientsession(hass), 52.52, 13.41)
    assert str(err.value) == "Open-Meteo returned HTTP 502"


async def test_fetch_pollen_http_error_uses_json_reason(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(
        OPEN_METEO_URL,
        status=400,
        json={"error": True, "reason": "Latitude must be in range of -90 to 90"},
    )
    with pytest.raises(OpenMeteoError) as err:
        await fetch_pollen(async_get_clientsession(hass), 52.52, 13.41)
    assert str(err.value) == (
        "Open-Meteo returned HTTP 400: Latitude must be in range of -90 to 90"
    )


@pytest.mark.parametrize("exc", [TimeoutError(), ClientConnectionError("boom")])
async def test_fetch_pollen_transport_errors_leak_no_url_or_coordinates(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, exc: Exception
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, exc=exc)
    with pytest.raises(OpenMeteoError) as err:
        await fetch_pollen(async_get_clientsession(hass), 52.520008, 13.404954)
    message = str(err.value)
    assert "http" not in message.lower()
    assert "latitude" not in message.lower()
    assert "52.5" not in message


async def test_fetch_pollen_api_error_flag_reason_is_capped_and_stripped(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    reason = "bad\n\x1b[31mthing\t" + "x" * 1000
    aioclient_mock.get(OPEN_METEO_URL, json={"error": True, "reason": reason})
    with pytest.raises(OpenMeteoError) as err:
        await fetch_pollen(async_get_clientsession(hass), 52.52, 13.41)
    message = str(err.value)
    assert len(message) <= 255
    assert all(ch.isprintable() for ch in message)


async def test_fetch_pollen_api_error_flag_without_reason(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json={"error": True})
    with pytest.raises(OpenMeteoError, match="Open-Meteo error"):
        await fetch_pollen(async_get_clientsession(hass), 52.52, 13.41)


class _CountingContent:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.requested: list[int] = []

    async def read(self, n: int = -1) -> bytes:
        self.requested.append(n)
        return self.body[:n] if n >= 0 else self.body


class _HugeErrorResponse:
    status = 500

    def __init__(self) -> None:
        self.content = _CountingContent(b"x" * 5_000_000)

    async def text(self) -> str:  # pragma: no cover - must never be called
        raise AssertionError("unbounded read of the error body")

    async def read(self) -> bytes:  # pragma: no cover - must never be called
        raise AssertionError("unbounded read of the error body")

    async def __aenter__(self) -> _HugeErrorResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _HugeErrorSession:
    def __init__(self) -> None:
        self.response = _HugeErrorResponse()

    def get(self, url: str, **kwargs: Any) -> _HugeErrorResponse:
        return self.response


async def test_fetch_pollen_error_body_read_is_bounded() -> None:
    session = _HugeErrorSession()
    with pytest.raises(OpenMeteoError, match="HTTP 500"):
        await fetch_pollen(session, 52.52, 13.41)  # type: ignore[arg-type]
    assert session.response.content.requested == [512]


# --- location privacy --------------------------------------------------------


@pytest.mark.parametrize(
    ("lat", "lon", "sent_lat", "sent_lon"),
    [
        (52.520008, 13.404954, "52.52", "13.4"),
        (-33.868819, 151.209296, "-33.87", "151.21"),
        (0.004999, -0.005001, "0.0", "-0.01"),
    ],
)
async def test_provider_request_rounds_coordinates_to_two_decimals(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    lat: float,
    lon: float,
    sent_lat: str,
    sent_lon: str,
) -> None:
    aioclient_mock.get(OPEN_METEO_URL, json=build_payload())
    await fetch_pollen(async_get_clientsession(hass), lat, lon)
    query = aioclient_mock.mock_calls[0][1].query
    assert query["latitude"] == sent_lat
    assert query["longitude"] == sent_lon
