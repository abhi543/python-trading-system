# Phase 15 Historical Performance by Regime
Sampled strictly chronologically every 6 bars (30m) within the same `Asia/Kolkata` session on `nifty50_v1` (5 trading days):

| Regime | Sample Count | Mean Fwd 1H Return | Median Fwd 1H Return | Positive Rate | Sufficient Sample (`>=200`) |
|---|---:|---:|---:|---:|---|
| `SIDEWAYS` | 412 | `+0.0752%` | `+0.0469%` | `57.3%` | Yes |
| `STRONG_BEARISH` | 1,040 | `-0.0509%` | `-0.0499%` | `44.2%` | Yes |
| `STRONG_BULLISH` | 531 | `-0.0298%` | `-0.0470%` | `43.7%` | Yes |
| `WEAK_BEARISH` | 288 | `+0.0351%` | `+0.0271%` | `53.1%` | Yes |
| `WEAK_BULLISH` | 370 | `+0.0216%` | `-0.0141%` | `46.8%` | Yes |
| `TRANSITION` | 9 | `+0.0459%` | `+0.1215%` | `66.7%` | **No** |

*(These are short 5-day observational metrics, NOT evidence to disable strategies automatically.)*
