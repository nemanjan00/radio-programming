"""Shared loader: profile.toml + channels/*.csv -> ordered channel plan for one radio."""
import csv, tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_profile():
    return tomllib.loads((ROOT / "profile.toml").read_text())


def load_channels():
    rows = []
    for f in sorted((ROOT / "channels").glob("*.csv")):
        for r in csv.DictReader(f.open()):
            r["rx_mhz"] = float(r["rx_mhz"])
            r["tx_mhz"] = float(r["tx_mhz"])
            r["tone_tx"] = float(r["tone_tx"]) if r["tone_tx"] else None
            r["tone_rx"] = float(r["tone_rx"]) if r["tone_rx"] else None
            r["rx_only"] = r["mode"] == "AM"  # air band: listen only
            r["source_file"] = f.name
            rows.append(r)
    return rows


def build_plan(radio_cfg):
    """Channels for one radio, in profile group order, limited to the radio's groups and bands.

    TX channels must fit `bands_mhz`; receive-only channels (air band) must fit `rx_bands_mhz`."""
    profile = load_profile()
    order = [g["id"] for g in profile["groups"]]
    wanted = radio_cfg.get("groups", order)
    bands = radio_cfg.get("bands_mhz", [[0, 1e9]])
    rx_bands = radio_cfg.get("rx_bands_mhz", bands)
    chans = [c for c in load_channels()
             if c["group"] in wanted
             and any(lo <= c["rx_mhz"] <= hi for lo, hi in (rx_bands if c["rx_only"] else bands))]
    chans.sort(key=lambda c: order.index(c["group"]))  # stable: keeps CSV order inside a group
    return profile, chans
