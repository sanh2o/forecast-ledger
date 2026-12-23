# Forecast ledger
**Live page: https://sanh2o.github.io/forecast-ledger/**

How well was India's 2025 monsoon rain forecast? Two free global models, scored against the India Meteorological Department's (IMD) gridded rain for 752 districts on 121 days (2 June to 30 September 2025), plus a daily record of official district warnings since 13 December 2026.

| | Heavy-rain days caught | Heavy forecasts that came true | Caught with equal alarms |
|---|---|---|---|
| ECMWF, 0.25 degree | 15% | 45% | 31% |
| GFS | 14% | 22% | 22% |
| Guess: same rain as yesterday | 17% | 17% | 17% |

Heavy rain means 64.5 mm or more in a day. On 65% of heavy-rain days ECMWF had forecast 15.6 to 64.4 mm: real rain, but not enough.

**The rain day matters.** IMD's figure for a date covers the 24 hours to 08:30 that morning. Comparing it with calendar-day forecasts lowers ECMWF's correlation from 0.57 to 0.43 on the same rain (`results/day_check.json`).

## Paper
[Aligning the Monsoon Clock](web/paper/monsoon2025_forecast_verification_audit.pdf) (8 pages) covers the rain-day test hour by hour, heavy rain with each month held out in turn, seven monsoon zones, and how fresh the official warnings were. Its numbers are in `web/paper/study_results.json`; `paper/` holds the code that made them. It has not been peer reviewed.

## Limits
- One season. Forecasts made hours ahead, not days ahead.
- One 0.25 degree grid point stands for a district; some neighbours share one. A grid shows fewer extremes than single gauges.
- IMD's own rain forecasts are not scored. The live warnings are recorded, not yet scored.
- This is not a forecast or a warning. For warnings, use [IMD](https://mausam.imd.gov.in/).

## Use
The page and its tests need only Node: `node --test tests/ledger.test.mjs`, then `python3 -m http.server -d web`.

`src/`, `paper/` and `tests/check_ledger.py` show how the numbers were made. They read a local database of IMD's gridded rain and saved warnings that is not included here, so they will not run as they are. Get the rain from [IMD Pune](https://imdpune.gov.in/cmpg/Griddata/RF25.php) and the hourly forecasts from [Open-Meteo](https://open-meteo.com/en/docs/historical-forecast-api) (CC BY 4.0).

Code MIT, text and derived figures CC BY 4.0.
