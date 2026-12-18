"""products.py's rain scoring: Google's segments and our radar's arrival
judged against rain seen at the segments' own times."""
import json
import time
from datetime import datetime, timezone

import config
import products


def _iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")


def test_rain_lines(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    (tmp_path / "cache").mkdir()
    monkeypatch.setattr(products, "FORECASTS", tmp_path / "cache" / "f.jsonl")
    t0 = time.time() - 3 * 3600
    segs = [{"start": _iso(t0 + 900 * k), "end": _iso(t0 + 900 * (k + 1)),
             "type": "RAIN" if k == 2 else "NONE"} for k in range(8)]
    row = {"t": t0, "radar": {"rain_here": False, "arrives_min": 35}, "google": {"segments": segs}}
    products.FORECASTS.write_text(json.dumps(row) + "\n")
    seen = [{"t": t0 + 900 * k + 100, "kind": "rain", "source": "radar", "yes": k == 2} for k in range(8)]
    (tmp_path / "cache" / "sky_seen.jsonl").write_text("".join(json.dumps(s) + "\n" for s in seen))
    lines = products.rain_lines(1)
    g = next(x for x in lines if x.startswith("rain, Google against the radar"))
    assert "1 wet called wet" in g and "0 false alarms" in g
    ours = next(x for x in lines if x.startswith("rain, our radar against the radar"))
    assert "1 wet called wet" in ours            # due at 35 min: wet from the third quarter on
