"""What a block of observing takes from the night, in one place: the planner's
report, the check of a recommendation and schedule.fill all count it here, so
none offers a step that the next one finds too long (20 December 2026).

Each part is the median measured over our own nights where there are enough
(history.py, as last kept), else a stated default; `from` says which. The
mount follows a target past the meridian (mount.MAX_HOUR_ANGLE), so a block
that crosses it pays nothing more: the swing over the pole is in the GoTo.
"""

GUIDING_MIN = 4.0     # starting the guider, until enough guided runs are measured
NARROWBAND_MIN = 3.0  # a narrowband filter is not parfocal with L: the change and its refocus. An estimate
DITHER_MIN = 0.5      # each dither's re-centre and settling (programmes/m31-novae.toml: "half a minute or so")


def kept_costs():
    import history
    return history.kept()


def block(minutes, guided=False, band=None, dithers=0, fields=1, costs=None, lost=True):
    """{"minutes": the whole block, "overhead": what is not light, "parts",
    "from"} for `minutes` of light in each of `fields`. An event is watched
    for as long as it lasts, so its lost frames add no time (`lost` False)."""
    import patrol
    import sky
    move = (costs or {}).get("move_s")
    measured = bool(move and move["n"] >= patrol.MEASURED_LEAST)
    parts = {"GoTo, solve and camera": patrol.overhead(costs)}
    # A measured move runs from one run's last frame to the next one's first, so the guider's start is in it.
    if guided and not measured:
        parts["guiding"] = GUIDING_MIN
    if band in sky.NARROWBAND:
        parts["filter and focus"] = NARROWBAND_MIN
    if dithers:
        parts["dithers"] = DITHER_MIN * dithers
    if lost:
        parts["lost frames"] = minutes * patrol.STALL_SHARE
    parts = {k: round(v, 1) for k, v in parts.items()}
    over = sum(parts.values()) * fields
    return {"minutes": round(minutes * fields + over, 1), "overhead": round(over, 1), "parts": parts,
            "from": f"the median of {move['n']} measured moves" if measured else "defaults: too few nights measured"}
