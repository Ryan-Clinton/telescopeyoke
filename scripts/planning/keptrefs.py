"""Each field's kept references, as their records; reference.py makes them."""
import json

import config
import interface
import records
import stacking

DEFAULT_FILTER = "L"   # the filter of a step that names none (filters.DEFAULT)
CURRENT = object()     # the band of the light path in use (default_band)
VERSION_SHAPE = 1      # a kept version's record shape; a newer one is refused (records.readable)


def default_band():
    """The band references are kept in when none is named: none for a light
    path without the wheel (the 183C's unfiltered references, where they
    always were); L, the patrols' band, through one with the wheel."""
    return DEFAULT_FILTER if config.hardware()["train"].get("filterwheel") else None


def folder(name, band=CURRENT):
    """Each camera its own references, and within a filtered camera each
    band its own (reference/M31/L/): a difference pairs only the same
    camera and band (docs/mono-upgrade.md, item 8)."""
    band = default_band() if band is CURRENT else band
    base = config.camera_folder() / "reference" / stacking.folder_name(name)
    return base / stacking.folder_name(band) if band else base


def kept(name, band=CURRENT):
    """Every version kept for a field, oldest first, as their records."""
    out = []
    versions = [p for p in folder(name, band).glob("v*.json") if p.stem[1:].isdigit()]   # not v1-depth.json
    for path in sorted(versions, key=lambda p: int(p.stem[1:])):
        try:
            out.append(records.readable(json.loads(path.read_text(encoding="utf-8")), f"Reference {path}",
                                        VERSION_SHAPE))
        except records.TooNew as why:
            raise interface.Refusal("INVALID_REQUEST", str(why)) from None
    return out
