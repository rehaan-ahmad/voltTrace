"""Compare both full-resolution score tables with the release reference."""

import argparse
from pathlib import Path

import pandas as pd


def check(folder):
    reference = Path(__file__).resolve().parents[1] / "results"
    for table in ("scores.csv", "ablation.csv"):
        expected = pd.read_csv(reference / table)
        got = pd.read_csv(folder / table)
        pd.testing.assert_frame_equal(
            expected, got, check_exact=False, rtol=1e-5, atol=1e-7
        )
        print(f"{table}: matched {len(got)} rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/study"))
    check(parser.parse_args().out)
