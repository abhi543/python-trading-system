# Capital Reservation System (Phase 19)
Thread-safe `CapitalReservationLedger` prevents concurrent workers from allocating the same capital twice (`duplicate_blocked = True` on replay; `REJECTED` when free capital insufficient).
