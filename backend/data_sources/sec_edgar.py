import os
import requests

from dotenv import load_dotenv

# Project root ki .env file load karo
load_dotenv(
    dotenv_path=os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        ".env"
    )
)

SEC_BASE_URL = "https://data.sec.gov"

SEC_USER_AGENT = os.getenv("SEC_USER_AGENT")

if not SEC_USER_AGENT:
    raise RuntimeError(
        "SEC_USER_AGENT missing. "
        "Please configure it in the project root .env file."
    )

HEADERS = {
    "User-Agent": SEC_USER_AGENT,
    "Accept-Encoding": "gzip, deflate",
    "Accept": "application/json"
}


def get_cik(company_cik):
    """
    SEC CIK ko 10-digit format mein convert karta hai.
    """

    cik = str(company_cik).strip()

    if not cik.isdigit():
        raise ValueError("CIK must contain only digits.")

    if len(cik) > 10:
        raise ValueError("CIK cannot exceed 10 digits.")

    return cik.zfill(10)


def _get_json(endpoint):
    """
    SEC endpoint se JSON response fetch karta hai.
    """

    url = f"{SEC_BASE_URL}/{endpoint.lstrip('/')}"

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=30
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.Timeout as exc:
        raise RuntimeError("SEC API request timed out.") from exc

    except requests.exceptions.HTTPError as exc:
        raise RuntimeError(
            f"SEC API HTTP error: {response.status_code}"
        ) from exc

    except requests.exceptions.RequestException as exc:
        raise RuntimeError(
            f"SEC API connection failed: {exc}"
        ) from exc


def get_company_submissions(company_cik):
    """
    Company profile and filing history retrieve karta hai.
    """

    cik = get_cik(company_cik)

    endpoint = f"submissions/CIK{cik}.json"

    return _get_json(endpoint)


def get_company_facts(company_cik):
    """
    Company ke reported XBRL financial facts retrieve karta hai.
    """

    cik = get_cik(company_cik)

    endpoint = f"api/xbrl/companyfacts/CIK{cik}.json"

    return _get_json(endpoint)