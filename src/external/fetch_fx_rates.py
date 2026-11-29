
import json
from datetime import date, timedelta
from decimal import Decimal
from itertools import groupby
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from load_utils import replace_raw_table


# Frankfurter's v2 endpoint provides historical exchange-rate observations.
API_URL = "https://api.frankfurter.dev/v2/rates"

# Rates are expressed as quote-currency units per one unit of the base currency.
BASE_CURRENCY = "USD"
QUOTE_CURRENCIES = ("EGP", "GHS", "KES", "NGN", "ZAR")

# Fetch one day before the required window to seed carry-forward.
# This allows a rate to be available on the first requested date even if
# Frankfurter has no observation for that currency on that particular day.
FETCH_FROM = date(2025, 10, 31)
START_DATE = date(2025, 11, 1)
END_DATE = date(2026, 11, 19)

SOURCE = (
    "Frankfurter API v2 blended reference rates "
    "(https://api.frankfurter.dev/v2/rates)"
)


def fetch_observations():
    """Fetch and validate historical FX observations from Frankfurter."""

    # Request all required currencies and dates in a single API call.
    params = urlencode({
        "from": FETCH_FROM.isoformat(),
        "to": END_DATE.isoformat(),
        "base": BASE_CURRENCY,
        "quotes": ",".join(QUOTE_CURRENCIES),
    })

    request = Request(
        f"{API_URL}?{params}",
        headers={"User-Agent": "FleetPulse-FX-loader/1.0"},
    )

    try:
        with urlopen(request, timeout=60) as response:
            records = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Frankfurter request failed: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Frankfurter returned invalid JSON") from exc

    # Do not proceed with an empty or unexpected API response.
    if not isinstance(records, list) or not records:
        raise ValueError("Frankfurter returned no rate observations")

    observations = {currency: [] for currency in QUOTE_CURRENCIES}
    seen = set()

    for record in records:
        if record.get("base") != BASE_CURRENCY:
            raise ValueError(f"Unexpected base currency: {record.get('base')}")

        quote = record.get("quote")
        if quote not in observations:
            raise ValueError(f"Unexpected quote currency: {quote}")

        rate_date = date.fromisoformat(record["date"])
        rate = Decimal(str(record["rate"]))

        # Reject observations outside the requested extraction window.
        if not FETCH_FROM <= rate_date <= END_DATE:
            raise ValueError(f"Observation date outside requested range: {rate_date}")

        # Exchange rates must be valid positive numbers.
        if not rate.is_finite() or rate <= 0:
            raise ValueError(f"Invalid exchange rate for {quote} on {rate_date}")

        # A currency should have no more than one observation per date.
        key = (rate_date, quote)
        if key in seen:
            raise ValueError(f"Duplicate observation: {key}")

        seen.add(key)
        observations[quote].append((rate_date, rate))

    # Sort each currency's observations chronologically.
    # Each currency is checked independently because publication frequency
    # can differ between currencies.
    for currency, rates in observations.items():
        if not rates:
            raise ValueError(f"No observations returned for {currency}")

        rates.sort(key=lambda item: item[0])

        # We need an observation on or before the first requested date.
        # Otherwise, carrying a rate forward would require using a future rate.
        if rates[0][0] > START_DATE:
            raise ValueError(
                f"No observation available on or before {START_DATE} for {currency}"
            )

    return observations


def build_daily_rates(observations):
    """Build one FX record per requested date and quote currency.

    When a currency has no observation on a requested date, use its most
    recent observation on or before that date. Preserve the actual
    observation date separately from the requested date.
    """

    rows = []
    requested_date = START_DATE

    while requested_date <= END_DATE:
        for currency in QUOTE_CURRENCIES:
            # Find observations available on or before the requested date.
            eligible = [
                observation
                for observation in observations[currency]
                if observation[0] <= requested_date
            ]

            if not eligible:
                raise ValueError(
                    f"No rate available for {currency} on {requested_date}"
                )

            # The last eligible observation is the most recent available rate.
            rate_date, rate = eligible[-1]

            rows.append((
                requested_date,
                rate_date,
                BASE_CURRENCY,
                currency,
                rate,
            ))

        requested_date += timedelta(days=1)

    # Expect one record for each calendar date and quote currency.
    expected_rows = 384 * len(QUOTE_CURRENCIES)
    if len(rows) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows:,} daily rates, got {len(rows):,}"
        )

    return rows


def main():
    print("Fetching historical FX observations...")
    observations = fetch_observations()

    # Log the actual number and date range of source observations per currency.
    for currency, rates in observations.items():
        print(
            f"  {currency}: {len(rates):,} observations "
            f"({rates[0][0]} to {rates[-1][0]})"
        )

    print("Building daily rates with carry-forward...")
    rows = build_daily_rates(observations)
    print(f"Prepared {len(rows):,} daily FX records.")

    # Use the project's existing raw-table loader.
    # It replaces raw.fx_rates atomically and adds _source and _loaded_at.
    print("Replacing raw.fx_rates...")
    replace_raw_table(
        table="fx_rates",
        columns=[
            "requested_date",
            "rate_date",
            "base_currency",
            "quote_currency",
            "exchange_rate",
        ],
        rows=rows,
        source=SOURCE,
        column_types={
            "requested_date": "DATE",
            "rate_date": "DATE",
            "base_currency": "VARCHAR(3)",
            "quote_currency": "VARCHAR(3)",
            "exchange_rate": "NUMERIC(20,10)",
        },
    )

    print("raw.fx_rates loaded successfully.")


if __name__ == "__main__":
    main()
