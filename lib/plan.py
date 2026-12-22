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
            r["source_file"] = f.name
            rows.append(r)
    return rows


def build_plan(radio_cfg):
    """Channels for one radio, in profile group order, limited to the radio's groups and bands.

    TX channels must fit `bands_mhz`. Receive-only channels (groups with `rx_only` in profile.toml, air band
    and CB, or any channel transmitting outside `bands_mhz`) must fit `rx_bands_mhz`; they come back with
    rx_only set. A radio with `modes` only gets channels in those modes."""
    profile = load_profile()
    order = [g["id"] for g in profile["groups"]]
    listen = {g["id"] for g in profile["groups"] if g.get("rx_only")}
    wanted = radio_cfg.get("groups", order)
    bands = radio_cfg.get("bands_mhz", [[0, 1e9]])
    rx_bands = radio_cfg.get("rx_bands_mhz", bands)
    modes = radio_cfg.get("modes")
    within = lambda mhz, bs: any(lo <= mhz <= hi for lo, hi in bs)
    chans = [dict(c, rx_only=c["group"] in listen or not within(c["tx_mhz"], bands)) for c in load_channels()]
    chans = [c for c in chans
             if c["group"] in wanted and (modes is None or c["mode"] in modes)
             and within(c["rx_mhz"], rx_bands if c["rx_only"] else bands)]
    chans.sort(key=lambda c: order.index(c["group"]))  # stable: keeps CSV order inside a group
    if radio_cfg.get("dedupe_favourites"):
        same = lambda c: (c["rx_mhz"], c["tx_mhz"], c["tone_tx"], c["tone_rx"], c["mode"])
        favs = {same(c) for c in chans if c["group"] == "favourites"}
        chans = [c for c in chans if c["group"] == "favourites" or same(c) not in favs]
    return profile, chans
