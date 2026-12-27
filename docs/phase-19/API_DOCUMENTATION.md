# Phase 19 API Documentation
| Endpoint | Method | Purpose |
|---|---|---|
| `/api/portfolio/v2/overview` | GET | Capital KPIs, shadow allocations, rankings & horizon conflicts. |
| `/api/portfolio/v2/rankings` | GET | Ranked Phase 16 opportunities for a horizon. |
| `/api/portfolio/v2/allocate` | GET | Shadow capital allocation recommendation (`NO_ALLOCATION` supported). |
| `/api/portfolio/v2/reservations` | GET | Active/released capital reservations. |
| `/api/portfolio/v2/reserve` | POST | Thread-safe idempotent capital reservation. |
| `/api/portfolio/v2/health` | GET | Shadow mode, config version, Zerodha funds status. |
