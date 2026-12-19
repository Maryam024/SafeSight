from safesight_ml.simulator import simulate
from safesight_ml.baselines import rule_based_flags


def test_shape_and_clean_profile_days():
    df = simulate(n_days=20, seed=1)
    assert len(df) == 6 * 20 * 1440
    assert (df[df.day < 14].anomaly == "").all()


def test_anomalies_injected_later():
    df = simulate(n_days=40, anomaly_rate=0.5, seed=2)
    assert (df.anomaly != "").any()


def test_rule_baseline_runs():
    df = simulate(n_days=20, seed=3)
    one = df[df.person == "p0"].reset_index(drop=True)
    flags = rule_based_flags(one)
    assert len(flags) == len(one)
