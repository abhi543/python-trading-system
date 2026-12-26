"""
Adaptive Model Selection Engine (Phase 5).
Selects best validated model/ensemble per horizon & regime using validation-ONLY metrics,
strict minimum-sample thresholds, smoothing, and safe fallback to global validated model.
"""
from typing import Any
from quant.intelligence.config import IntelligenceConfig


class AdaptiveModelSelector:
    def __init__(self, config: IntelligenceConfig | None = None):
        self.config = config or IntelligenceConfig()

    def select(
        self,
        horizon: str,
        regime: str,
        global_val_losses: dict[str, float],
        regime_val_losses: dict[str, dict[str, float]] | None = None,
        regime_sample_counts: dict[str, int] | None = None,
        prefer_ensemble: bool = True,
    ) -> dict[str, Any]:
        """Return selected strategy ('ensemble' or model name), reason, and fallback flag."""
        counts = regime_sample_counts or {}
        n_reg = int(counts.get(regime, 0))

        # Check if we have enough validated observations in this specific regime
        if (
            regime != 'TRANSITION'
            and regime_val_losses
            and regime in regime_val_losses
            and n_reg >= self.config.min_regime_samples
        ):
            r_losses = {k: v for k, v in regime_val_losses[regime].items() if k != 'baseline_majority'}
            if r_losses:
                best_name = min(r_losses, key=r_losses.get)
                return {
                    'horizon': horizon,
                    'regime': regime,
                    'selected': best_name,
                    'selection_mode': 'REGIME_SPECIALIZED',
                    'sample_count': n_reg,
                    'fallback_used': False,
                    'reason': f'Selected {best_name} based on {n_reg} validated {regime} samples',
                }

        # Safe fallback to global validated model or ensemble
        eligible = {k: v for k, v in global_val_losses.items() if k != 'baseline_majority'}
        if not eligible:
            return {
                'horizon': horizon,
                'regime': regime,
                'selected': 'NO_TRADE',
                'selection_mode': 'NONE_AVAILABLE',
                'sample_count': n_reg,
                'fallback_used': True,
                'reason': 'No validated model available',
            }

        best_global = min(eligible, key=eligible.get)
        selected = 'ensemble_weighted' if prefer_ensemble and len(eligible) >= 2 else best_global
        return {
            'horizon': horizon,
            'regime': regime,
            'selected': selected,
            'selection_mode': 'GLOBAL_FALLBACK',
            'sample_count': n_reg,
            'fallback_used': True,
            'reason': f'Regime sample count ({n_reg}) below threshold ({self.config.min_regime_samples}); using global validated {selected}',
        }
