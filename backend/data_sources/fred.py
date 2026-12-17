import os
import re
import requests
import pandas as pd

from dotenv import load_dotenv


# Project root ki .env file load karo
PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

FRED_API_KEY = os.getenv("FRED_API_KEY")

FRED_BASE_URL = "https://api.stlouisfed.org/fred"


def _validate_api_key():
    """FRED API key configuration validate karta hai."""

    if not FRED_API_KEY:
        raise RuntimeError(
            "FRED_API_KEY missing. Add it to the project root .env file."
        )

    if not re.fullmatch(r"[a-z0-9]{32}", FRED_API_KEY):
        raise RuntimeError(
            "FRED_API_KEY format invalid. "
            "It must be 32 lowercase alphanumeric characters."
        )


def _fred_request(endpoint, params):
    """FRED API se JSON response fetch karta hai."""

    _validate_api_key()

    request_params = {
        **params,
        "api_key": FRED_API_KEY,
        "file_type": "json"
    }

    url = f"{FRED_BASE_URL}/{endpoint.lstrip('/')}"

    try:
        response = requests.get(
            url,
            params=request_params,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        if "error_code" in data:
            raise RuntimeError(
                f"FRED API error: {data.get('error_message')}"
            )

        return data

    except requests.exceptions.Timeout as exc:
        raise RuntimeError("FRED API request timed out.") from exc

    except requests.exceptions.HTTPError as exc:
        raise RuntimeError(
            f"FRED API HTTP error: {response.status_code}"
        ) from exc

    except requests.exceptions.RequestException as exc:
        raise RuntimeError(
            f"FRED API connection failed: {exc}"
        ) from exc

    except ValueError as exc:
        raise RuntimeError(
            "FRED returned an invalid JSON response."
        ) from exc


def get_series_metadata(series_id):
    """Economic series ki metadata retrieve karta hai."""

    series_id = series_id.strip().upper()

    if not series_id:
        raise ValueError("Series ID cannot be empty.")

    data = _fred_request(
        "series",
        {"series_id": series_id}
    )

    series_list = data.get("seriess", [])

    if not series_list:
        raise ValueError(f"No FRED series found: {series_id}")

    return series_list[0]


def get_series_observations(
    series_id,
    observation_start=None,
    observation_end=None,
    limit=1000,
    sort_order="desc"
):
    """
    FRED se economic observations retrieve karke
    Pandas DataFrame return karta hai.
    """

    series_id = series_id.strip().upper()

    if not series_id:
        raise ValueError("Series ID cannot be empty.")

    if not isinstance(limit, int) or not 1 <= limit <= 100000:
        raise ValueError("Limit must be between 1 and 100000.")

    if sort_order not in ("asc", "desc"):
        raise ValueError("sort_order must be 'asc' or 'desc'.")

    params = {
        "series_id": series_id,
        "limit": limit,
        "sort_order": sort_order
    }

    if observation_start:
        params["observation_start"] = observation_start

    if observation_end:
        params["observation_end"] = observation_end

    data = _fred_request(
        "series/observations",
        params
    )

    observations = data.get("observations", [])

    df = pd.DataFrame(observations)

    if df.empty:
        raise ValueError(
            f"No observations returned for {series_id}."
        )

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    # FRED missing observations ko "." se represent karta hai.
    df["value"] = pd.to_numeric(
        df["value"],
        errors="coerce"
    )

    # Invalid dates aur missing values remove karo.
    df = df.dropna(subset=["date", "value"])

    df = df.sort_values("date").reset_index(drop=True)

    if df.empty:
        raise ValueError(
            f"No valid numeric observations for {series_id}."
        )

    return df