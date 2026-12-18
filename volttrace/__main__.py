"""Command line entry point for offline demonstrations and complete lab runs."""

import argparse
import json
from pathlib import Path

from .calibrate import fit
from .data import prepare
from .evaluate import run
from .pack import SCENARIOS


def main():
    parser = argparse.ArgumentParser(prog="volttrace", description=__doc__)
    parser.add_argument("action", choices=["demo", "fetch", "fit", "study", "report"])
    parser.add_argument(
        "--data", type=Path, default=Path("data"), help="Verified archive cache"
    )
    parser.add_argument(
        "--out", type=Path, help="Output directory (default runs/demo or runs/study)"
    )
    parser.add_argument(
        "--scenario",
        choices=SCENARIOS,
        action="append",
        help="Pack cases to include, repeatable",
    )
    parser.add_argument("--seconds", type=int, default=1200)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--refit", action="store_true", help="Refit before study")
    parser.add_argument("--params", type=Path, help="Alternative fitted JSON")
    a = parser.parse_args()
    out = a.out or Path("runs") / ("demo" if a.action == "demo" else "study")
    if a.refit and (a.action != "study" or a.params):
        parser.error("--refit requires study and excludes --params")
    if a.action in ["fetch", "study", "fit"]:
        prepare(a.data, a.action == "fetch")
    if a.action == "fetch":
        print("All five checksums verified.")
        return
    if a.action == "fit" or a.refit:
        out.mkdir(parents=True, exist_ok=True)
        a.params = out / "fit.json"
        a.params.write_text(json.dumps(fit(a.data), indent=2) + "\n")
        print(a.params)
        if a.action == "fit":
            return
    if a.action != "report":
        cases = a.scenario or (["recovery"] if a.action == "demo" else None)
        run(
            out,
            a.data if a.action == "study" else None,
            a.params,
            cases,
            a.seconds,
            a.seed,
        )
    from .report import build

    build(out)
    print((out / "dashboard.html").resolve())


if __name__ == "__main__":
    main()
