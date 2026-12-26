"""Generate a simulation-only Pages artifact from a clean demo run."""

import csv
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from volttrace.pack import SCENARIOS


def build(folder):
    command = [sys.executable, "-m", "volttrace", "demo", "--out", str(folder)]
    for name in SCENARIOS:
        command.extend(["--scenario", name])
    subprocess.run(command, check=True)
    dashboard = (folder / "dashboard.html").read_text()
    payload, _ = json.JSONDecoder().raw_decode(dashboard.split("const D = ", 1)[1])
    expected = {"pack-" + name for name in SCENARIOS}
    for key in ("series", "results"):
        if set(payload[key]) != expected:
            raise ValueError("Unexpected public scenarios")
    dashboard = dashboard.replace(
        ">VoltTrace\n      </div>",
        '><a href="./" style="color:inherit;text-decoration:none">VoltTrace</a></div>',
    ).replace(
        "    go(0);\n  </script>",
        """    const requested = "pack-" + location.hash.slice(1);
    go(0, keys.includes(requested) ? requested : key);
  </script>""",
    )
    if "const requested =" not in dashboard or 'href="./"' not in dashboard:
        raise ValueError("Update the dashboard navigation for the current template")
    with (folder / "pack-recovery.csv").open() as stream:
        frames = [
            [int(row["time"]), round(float(row["kw"]), 1)]
            + [round(float(row[f"m{i}"]), 1) for i in range(1, 13)]
            for row in csv.DictReader(stream)
        ]
    page = Path("site/index.html").read_text()
    for name in SCENARIOS:
        if f'simulator.html#{name}"' not in page:
            raise ValueError(f"Missing link for {name}")
    out = Path("runs/site")
    out.mkdir(parents=True, exist_ok=True)
    allowed = {"index.html", "simulator.html", "og.png"}
    if any(p.name not in allowed for p in out.iterdir()):
        raise ValueError("Unexpected files in public output")
    (out / "index.html").write_text(page.replace("/*FRAMES*/[]", json.dumps(frames)))
    (out / "simulator.html").write_text(dashboard)
    (out / "og.png").write_bytes(Path("site/og.png").read_bytes())


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        build(Path(temp))
