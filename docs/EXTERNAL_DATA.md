# External Data Sources

This document records external datasets used by FleetPulse, including their
sources, retrieval methods, usage terms and transformation considerations.

## 1. Foreign Exchange Rates

| Attribute | Details |
|---|---|
| Dataset | Historical foreign exchange reference rates |
| Provider | Frankfurter |
| API | Frankfurter API v2 |
| Endpoint | `https://api.frankfurter.dev/v2/rates` |
| Base currency | USD |
| Quote currencies | EGP, GHS, KES, NGN, ZAR |
| Extraction window | 2025-10-31 to 2026-11-19 |
| Required reporting window | 2025-11-01 to 2026-11-19 |
| Destination | `raw.fx_rates` |
| Retrieval method | Python script using the standard library |
| Script | `src/external/fetch_fx_rates.py` |

### Rate Convention

Rates represent quote-currency units per one unit of the base currency (USD).

For example, a USD-to-NGN rate of 1,440 means one US dollar is equivalent
to 1,440 Nigerian naira.

To convert a transaction amount from a quote currency into USD:

`amount_usd = amount_local / exchange_rate`

USD transactions require no external conversion and use an identity rate
of 1.

### Date Handling

Frankfurter does not necessarily publish an observation for every calendar
day or currency.

The extraction includes 2025-10-31 as a seed date. For each required
calendar date and quote currency, the loader uses the most recent available
observation on or before that date.

Two dates are retained:

- `requested_date`: the calendar date for which the rate is required.
- `rate_date`: the actual observation date supplied by Frankfurter.

Rates are never carried backwards from a future observation.

### Database Structure

Rates are loaded directly into `raw.fx_rates`.

| Column | Description |
|---|---|
| `requested_date` | Date for which the rate is required |
| `rate_date` | Actual source observation date |
| `base_currency` | Base currency (USD) |
| `quote_currency` | Currency being quoted |
| `exchange_rate` | Quote-currency units per USD |
| `_source` | Source endpoint |
| `_loaded_at` | UTC timestamp of the database load |

The table is fully replaced on each successful load using the project's
`replace_raw_table()` utility.

### Usage Terms and Attribution

Frankfurter documents its default blended exchange rates as available for
commercial use and permits caching and storage in an application's own
database.

Source: https://frankfurter.dev/
API documentation: https://frankfurter.dev/docs/

The rates are reference data, not guaranteed executable market rates.
Historical blended rates may be revised as underlying data or methodology
changes.

FleetPulse stores the retrieved values and their actual observation dates
to preserve the loaded snapshot.

### Validation

The initial load was validated with the following results:

- 1,920 records loaded.
- 384 requested calendar dates.
- Five quote currencies, with 384 records each.
- No duplicate requested-date/currency combinations.
- No null, non-positive or future-dated rates.
- 60 GHS records used the latest available prior observation.
- All other currencies had same-day observations for every requested date.

### Refresh

To retrieve and reload the configured historical window:

`PYTHONPATH=src python src/external/fetch_fx_rates.py`

The script replaces the existing `raw.fx_rates` table rather than appending
duplicate records.
