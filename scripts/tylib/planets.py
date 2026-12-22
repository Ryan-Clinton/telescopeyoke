"""The kept list of transiting planets (transits.py fetches it), read as a table."""
import csv
import io


def err(text):
    return abs(float(text)) if text else None


def table(text):
    """Each planet with what its transits need, from the archive's CSV."""
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        try:
            rows.append({"planet": r["pl_name"], "star": r["hostname"], "ra": float(r["ra"]), "dec": float(r["dec"]),
                         "v": float(r["sy_vmag"]) if r["sy_vmag"] else None, "period": float(r["pl_orbper"]),
                         "epoch": float(r["pl_tranmid"]), "hours": float(r["pl_trandur"]),
                         "depth": float(r["pl_trandep"]),
                         "period_error": err(r.get("pl_orbpererr1")), "epoch_error": err(r.get("pl_tranmiderr1")),
                         # The archive does not put every middle in one standard
                         # (20 Nov 2026: 2,733 BJD, 796 BJD-TDB, 1,436 JD, 112 HJD, 49 blank).
                         "epoch_standard": (r.get("pl_tranmid_systemref") or "").strip() or None})
        except (KeyError, ValueError):
            continue
    return rows
