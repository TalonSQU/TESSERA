# Customer Value Assessment changelog

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.6

- Added paired pilot result evaluation.

## 0.0.5

- Added a price ceiling for a solution after accounting for other costs over the full period.

## 0.0.4

- Added demand-constrained incremental contribution calculation.

## 0.0.3

- Exposed scenario comparison and linear break-even through the CLI.

## 0.0.2

- Added linear break-even volume and scenario currency and horizon checks.

## 0.0.1 — Added project value calculation

- Portable business-case and pilot workflow; exact integer money arithmetic, explicit monthly flows, unknowns and negative outcomes, duplicate-ID checks and payback reversals. Freed time is not automatically monetized.
- Targeted Linux fixture: Python 3.13.5, 12/12 PASS, 3.818 s; source blob 8a29fa75cf4af8377db23680cdee92e365199baa, test blob 5e92ca03c2b5425813bef9b87ca17b12e1dc4405. Full CI/Windows, actual pilot and independent economic input verification NOT_VERIFIED. #139 #183.
