# Phase 16 Conflict Resolution
- `major_conflict`: `>= 2` bullish sources AND `>= 2` bearish sources → forces `NO_TRADE` with explicit conflicting source lists.
- Minor conflict (`1` vs many) is recorded in `conflicts[]` and cuts the conflict component of the Trade Quality Score in half.
