"""Market-context (index, breadth, sector, correlation/beta) and timestamp-aligned cross-sectional features."""
import numpy as np
import pandas as pd

from quant.features.base import safe_div


def compute_index_context(stock_df: pd.DataFrame, index_df: pd.DataFrame | None, prefix: str = 'nifty') -> pd.DataFrame:
    """Align market index context strictly by matching `timestamp_utc`."""
    out = pd.DataFrame(index=stock_df.index)
    if index_df is None or index_df.empty or 'timestamp_utc' not in stock_df.columns:
        for col in (f'{prefix}_ret_1', f'{prefix}_ret_6', f'{prefix}_vol_20', f'{prefix}_beta_20', f'{prefix}_corr_20', f'{prefix}_rel_str_6'):
            out[col] = np.nan
        return out

    idx = index_df[['timestamp_utc', 'close']].copy()
    idx['timestamp_utc'] = pd.to_datetime(idx['timestamp_utc'], utc=True)
    idx = idx.sort_values('timestamp_utc').drop_duplicates('timestamp_utc')
    idx[f'{prefix}_ret_1'] = idx['close'].astype(float).pct_change(1)
    idx[f'{prefix}_ret_6'] = idx['close'].astype(float).pct_change(6)
    idx[f'{prefix}_vol_20'] = idx[f'{prefix}_ret_1'].rolling(20, min_periods=10).std()

    merged = stock_df[['timestamp_utc', 'close']].copy()
    merged['timestamp_utc'] = pd.to_datetime(merged['timestamp_utc'], utc=True)
    merged['s_ret_1'] = merged['close'].astype(float).pct_change(1)
    merged['s_ret_6'] = merged['close'].astype(float).pct_change(6)
    merged = merged.merge(
        idx[['timestamp_utc', f'{prefix}_ret_1', f'{prefix}_ret_6', f'{prefix}_vol_20']],
        on='timestamp_utc',
        how='left',
    )

    cov = merged['s_ret_1'].rolling(20, min_periods=10).cov(merged[f'{prefix}_ret_1'])
    mvar = merged[f'{prefix}_ret_1'].rolling(20, min_periods=10).var()
    out[f'{prefix}_ret_1'] = merged[f'{prefix}_ret_1'].to_numpy()
    out[f'{prefix}_ret_6'] = merged[f'{prefix}_ret_6'].to_numpy()
    out[f'{prefix}_vol_20'] = merged[f'{prefix}_vol_20'].to_numpy()
    out[f'{prefix}_corr_20'] = merged['s_ret_1'].rolling(20, min_periods=10).corr(merged[f'{prefix}_ret_1']).to_numpy()
    out[f'{prefix}_beta_20'] = safe_div(cov, mvar).to_numpy()
    out[f'{prefix}_rel_str_6'] = (merged['s_ret_6'] - merged[f'{prefix}_ret_6']).to_numpy()
    return out


def compute_cross_sectional_and_breadth(panel: pd.DataFrame) -> pd.DataFrame:
    """
    Compute timestamp-aligned market breadth, sector strength, and cross-sectional ranks.
    Excludes missing observations (never zero-fills missing stocks) and records `xs_valid_count`.
    """
    out = panel.copy()
    if 'timestamp_utc' not in out.columns:
        return out

    grp = out.groupby('timestamp_utc', sort=False)
    out['xs_valid_count'] = grp['symbol'].transform('count')

    if 'ret_1' in out.columns:
        out['xs_ret_1_rank'] = grp['ret_1'].rank(pct=True)
        out['xs_median_ret_1'] = grp['ret_1'].transform('median')
        out['xs_disp_ret_1'] = grp['ret_1'].transform('std')
        out['xs_dev_ret_1'] = out['ret_1'] - out['xs_median_ret_1']

        adv = out['ret_1'].gt(0).groupby(out['timestamp_utc']).transform('sum')
        dec = out['ret_1'].lt(0).groupby(out['timestamp_utc']).transform('sum')
        out['breadth_advancing'] = adv
        out['breadth_declining'] = dec
        out['ad_ratio'] = safe_div(adv, np.maximum(dec, 1.0))
        out['breadth_pct_pos'] = safe_div(adv, out['xs_valid_count'])

    for col, rank_name in (
        ('ret_5', 'xs_mom_5_rank'),
        ('rsi_14', 'xs_rsi_14_rank'),
        ('rvol_20', 'xs_rvol_20_rank'),
        ('ret_std_20', 'xs_vol_20_rank'),
        ('vwap_dist', 'xs_vwap_dist_rank'),
    ):
        if col in out.columns:
            out[rank_name] = grp[col].rank(pct=True)

    for ema_col, b_name in (('ema_9', 'pct_above_ema9'), ('ema_20', 'pct_above_ema20'), ('ema_50', 'pct_above_ema50')):
        if ema_col in out.columns and 'close' in out.columns:
            valid = out[ema_col].notna()
            above = (out['close'] > out[ema_col]) & valid
            out[b_name] = safe_div(
                above.groupby(out['timestamp_utc']).transform('sum'),
                valid.groupby(out['timestamp_utc']).transform('sum'),
            )

    if 'sector' in out.columns and 'ret_1' in out.columns:
        sgrp = out.groupby(['timestamp_utc', 'sector'], sort=False)
        out['sector_ret_1_mean'] = sgrp['ret_1'].transform('mean')
        out['stock_minus_sector_ret_1'] = out['ret_1'] - out['sector_ret_1_mean']

    return out
