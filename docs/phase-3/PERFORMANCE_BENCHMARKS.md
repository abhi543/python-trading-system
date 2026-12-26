# Performance Benchmarks — Real Measured (`quant/features/pipeline.py`)

Measured on local Windows laptop (Python `3.13.7`, CPU only, synthetic `5m` 5-session = `375` bars/stock, including all **296 columns** + **3-horizon labels** + validation):

| Universe Size | Feature Rows | Columns | Label Rows | Wall Time | Peak Traced RAM | Validation |
|---:|---:|---:|---:|---:|---:|---|
| `1` stock | `375` | `296` | `1,125` | **`1.81s`** | **`3.2 MB`** | `PASSED` |
| `10` stocks | `3,750` | `296` | `11,250` | **`9.16s`** | **`36.7 MB`** | `PASSED` |
| `50` stocks | `18,750` | `296` | `56,250` | **`47.49s`** | **`181.3 MB`** | `PASSED` |

No GPU, Spark, Kafka, or Redis is required — full 50-stock computation runs comfortably on the laptop.
