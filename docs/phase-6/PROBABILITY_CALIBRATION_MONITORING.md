# Probability Calibration Monitoring — Phase 6

`reliability_diagram_bins()` compares predicted confidence against observed outcome frequency across 10 bins. Rolling monitoring requires sufficient completed samples (`>= 30`–`100`) before adjusting confidence displays or triggering validation-only recalibration. The untouched test set is never used for recalibration.
