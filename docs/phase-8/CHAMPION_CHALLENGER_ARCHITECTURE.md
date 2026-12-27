# Champion-Challenger Architecture — Phase 8

Reuses `ChampionChallengerGate` (`auto_promote = False` always). Previous champion models remain preserved on disk and in Neon `model_registry` for immediate rollback. Challengers never replace the champion on training accuracy alone.
