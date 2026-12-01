"""Where the files more than one module reads are kept, each once.

A file only one module uses is named there. What the camera decides is a
function, since the camera in use may change.
"""
import config

CACHE = config.DATA / "cache"

# The mount
HANDSET_CLOCK = CACHE / "handset_clock.json"
LAST_SOLVE = CACHE / "last_solve.json"
POINTING = CACHE / "pointing.json"
DRIFT_MODEL = CACHE / "drift_model.json"
DEMO_DIRECT_MOUNT = CACHE / "demo_direct_mount.json"

# What procedures are doing, for whoever shows it
FOCUS_STREAM = CACHE / "focus_stream.json"
POLAR_STREAM = CACHE / "polar_stream.json"
POLAR_NIGHT_S = 6 * 3600       # a polar round further back than this is from another night: the history starts again

# The camera and the guider
KEEPER = CACHE / "keeper.json"
GUIDE = CACHE / "guide.json"
GUIDE_RUN_LOG = CACHE / "guide-run.log"
GUIDE_CAL_STEPS = CACHE / "guide-cal-steps.json"

# The night
SCHEDULE_RUNNER = CACHE / "schedule.runner"     # the process id of `schedule.py run` while it runs
STEP_REFUSAL = CACHE / "step-refusal.json"
SKY_SEEN = CACHE / "sky_seen.jsonl"
TRANSIENTS = CACHE / "transients.json"          # objects kept by name


def focus_log():
    """Every finished motor focus, a line each: each camera its own."""
    return config.camera_folder() / "cache" / "focus-log.jsonl"
