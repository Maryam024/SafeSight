"""Rule-based baseline detectors (the comparison point for the personalized model)."""
import pandas as pd


def rule_based_flags(df: pd.DataFrame, inactive_minutes=120, night=(0, 5 * 60), floor_minutes=2) -> pd.Series:
    """Return a boolean Series aligned with df (one row per minute, one person at a time, sorted)."""
    flags = pd.Series(False, index=df.index)
    state = (df["activity"] + "|" + df["zone"])
    run_id = (state != state.shift()).cumsum()
    run_len = state.groupby(run_id).transform("size")
    run_pos = state.groupby(run_id).cumcount() + 1

    inactive = df["activity"].isin(["sitting", "standing"]) & (run_len >= inactive_minutes) & (run_pos >= inactive_minutes)
    on_floor = (df["zone"] == "floor") & (run_pos >= floor_minutes)
    night_walk = (df["activity"] == "walking") & df["minute_of_day"].between(*night)
    return flags | inactive | on_floor | night_walk
