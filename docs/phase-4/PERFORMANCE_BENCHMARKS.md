# Performance Benchmarks — Phase 4

Measured directly on local CPU (Windows, Python 3.13.7, `nifty50_v1` dataset, zero GPU/Spark/Redis):

## Training Duration (All 3 Horizons × 8 Candidate Models)

| Metric | Measured Value |
|---|---:|
| Total end-to-end training + calibration + evaluation + artifact save | **67.63 s** |
| Horizons trained | `1h` (`7,550` tr), `2h` (`6,050` tr), `3h` (`3,000` tr) |
| Features selected per horizon | `258` (`1h`), `248` (`2h`), `223` (`3h`) |

## Inference Latency (Cached `QuantPredictor`)

| Benchmark | Predictions Generated | Measured Latency |
|---|---:|---:|
| Model load (all 3 horizon `.joblib` bundles) | — | **20.9 ms** |
| Single stock (`n=1` × 3 horizons) | 3 | **167.9 ms** |
| 10 stocks (`n=10` × 3 horizons) | 30 | **178.2 ms** |
| Full Nifty 50 (`n=50` × 3 horizons) | 150 | **216.7 ms** |

## Assessment
Running full 50-stock × 3-horizon inference takes **~0.22 seconds on CPU**, which is `< 0.1%` of a 5-minute (300-second) update cycle. No GPU, Kubernetes, Spark, or Redis is needed.
