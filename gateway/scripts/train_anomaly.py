"""Train the IsolationForest anomaly model (T09, owner: B).

Usage (from repository root):
    python gateway/scripts/train_anomaly.py --data gateway/data/readings_*.csv

Flow: CSV -> sliding windows -> build_features() -> IsolationForest -> joblib.
Skeleton: the pipeline runs, but the feature choice / hyper-parameters are for B
to tune with real data (docs/DECISIONS.md).
"""

from __future__ import annotations

import argparse
import sys
from collections import deque
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

GATEWAY_ROOT = Path(__file__).resolve().parents[1]
if str(GATEWAY_ROOT) not in sys.path:
    sys.path.insert(0, str(GATEWAY_ROOT))

from gateway.anomaly import WINDOW_SIZE, build_features  # noqa: E402

DEFAULT_MODEL = GATEWAY_ROOT / "models" / "anomaly.joblib"


def load_windows(csv_paths: list[Path]) -> np.ndarray:
    """Turn every CSV into a matrix of sliding-window feature rows."""
    samples: list[np.ndarray] = []
    seen_sources: set[str] = set()

    for path in csv_paths:
        df = pd.read_csv(path)
        if df.empty:
            print(f"Skip empty file: {path}")
            continue
        if "source" in df.columns:
            seen_sources.update(df["source"].dropna().unique())
        rows = df.to_dict("records")
        window: deque[dict] = deque(maxlen=WINDOW_SIZE)
        for row in rows:
            window.append(row)
            if len(window) == WINDOW_SIZE:
                samples.append(build_features(window))
        print(f"{path}: {len(rows)} rows -> {len(samples)} windows (cumulative)")

    if "realtime" in seen_sources and "reference" in seen_sources:
        print("WARNING: Dataset mixes 'realtime' and 'reference' data. It is strongly recommended to train separate models.")

    if not samples:
        raise SystemExit("No usable rows found. Run collect_data.py first.")
    return np.vstack(samples)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train IsolationForest")
    parser.add_argument("--data", nargs="*", type=Path, default=None,
                        help="CSV file(s); default: gateway/data/*.csv")
    parser.add_argument("--out", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--contamination", type=float, default=0.05,
                        help="expected fraction of anomalies (tune with B)")
    parser.add_argument("--n-estimators", type=int, default=200)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args(argv)

    data_dir = GATEWAY_ROOT / "data"
    csv_paths = args.data or sorted(data_dir.glob("*.csv"))
    if not csv_paths:
        raise SystemExit(
            f"No CSV in {data_dir}. Run collect_data.py first or pass --data."
        )

    features = load_windows([Path(p) for p in csv_paths])
    print(f"Feature matrix: {features.shape}")

    # TODO(B): compare contamination/feature sets, record precision/recall on
    # the ~20 deliberate anomalies (plan section 10, test #7).
    model = IsolationForest(
        n_estimators=args.n_estimators,
        contamination=args.contamination,
        random_state=args.random_state,
        n_jobs=1,
    )
    model.fit(features)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.out)
    print(f"Saved model -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
