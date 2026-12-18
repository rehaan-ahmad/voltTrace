"""Read only verified lab archives. Keep original experiments outside version control."""

import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy.io import loadmat

SOURCES = json.loads(Path(__file__).with_name("sources.json").read_text())


def verify(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCES[path.name]["sha256"]:
        raise ValueError(
            f"Checksum mismatch for {path}. Inspect the source before updating the manifest."
        )


def prepare(folder, download=False):
    folder.mkdir(parents=True, exist_ok=True)
    for name, meta in SOURCES.items():
        path = folder / name
        if not path.exists():
            if not download:
                raise FileNotFoundError(
                    f"{path} missing. Run python -m volttrace fetch first."
                )
            with urlopen(meta["url"], timeout=120) as response:
                content = response.read(40_000_000)
            if hashlib.sha256(content).hexdigest() != meta["sha256"]:
                raise ValueError(f"Unexpected archive: {name}")
            path.write_bytes(content)
        verify(path)


def calce(folder, profile, start):
    """Nominal charge reference from Arbin counters, anchored at protocol start."""
    path = folder / f"SP2_25C_{profile}.zip"
    verify(path)
    with ZipFile(path) as z:
        (name,) = [s for s in z.namelist() if s.endswith(f"_{start}SOC.xls")]
        d = pd.read_excel(io.BytesIO(z.read(name)), sheet_name=1, engine="openpyxl")
    d = d.loc[d.Step_Index >= 7]
    t = d["Test_Time(s)"].to_numpy()
    net = (d["Discharge_Capacity(Ah)"] - d["Charge_Capacity(Ah)"]).to_numpy()
    soc = start / 100 - (net - net[0]) / 2
    # Limit to contiguous trace before the low-charge knee.
    stop = np.flatnonzero(soc < 0.05)[0]
    x = (
        pd.DataFrame(
            {
                "time": t - t[0],
                "current": -d["Current(A)"].to_numpy(),
                "voltage": d["Voltage(V)"].to_numpy(),
                "reference": soc,
            }
        )
        .iloc[:stop]
        .copy()
    )
    if (
        not np.isfinite(x).all().all()
        or np.any(np.diff(x.time) <= 0)
        or not x.voltage.between(2, 4.4).all()
    ):
        raise ValueError(f"Invalid CALCE trace {name}")
    return x


def oxford(folder, cycle):
    """Common 1 s grid over overlap, after Richardson & Howey. No impedance used."""
    path = folder / "oxford.zip"
    verify(path)
    with ZipFile(path) as z:

        def record(file, key):
            (member,) = [
                s
                for s in z.namelist()
                if s.endswith("/MainScriptData/" + file + "_data.mat")
            ]
            return loadmat(io.BytesIO(z.read(member)))[f"{key}_data_{cycle}"]

        vc = record("Voltage_current", "VC")
        temp = record("Temperature", "T")
    for a in (vc, temp):
        if not np.isfinite(a).all() or min(np.diff(a[:, 0])) <= 0:
            raise ValueError("Invalid time series")
    t = np.arange(0, int(min(vc[-1, 0], temp[-1, 0])) + 1)

    def interp(a, c):
        return np.interp(t, a[:, 0], a[:, c])

    return pd.DataFrame(
        {
            "time": t,
            "current": -interp(vc, 1),
            "voltage": interp(vc, 2),
            "surface": interp(temp, 1),
            "target": interp(temp, 2),
            "ambient": interp(temp, 3),
        }
    )
