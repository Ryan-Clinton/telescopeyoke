"""Where focusing and polar alignment leave what they are doing, for whoever shows it.

focus.py and polaralign.py write these; onair.py reads them.
"""
import config

FOCUS_STREAM = config.DATA / "cache" / "focus_stream.json"
POLAR_STREAM = config.DATA / "cache" / "polar_stream.json"
POLAR_NIGHT_S = 6 * 3600       # a polar round further back than this is from another night: the history starts again
