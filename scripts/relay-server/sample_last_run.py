"""The reviewer's sample put in step with itself: each run's files carry the time it was made (copying and renaming gave all of them one time,
so that the "last run" was whichever came first), and the two pictures a chat is shown are of the last run. TY_DEMO=1 TY_DATA=FOLDER python3 THIS FOLDER"""
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snap                                     # noqa: E402
from astropy.io import fits                     # noqa: E402

folder = Path(sys.argv[1]).resolve()
runs = sorted({p.parent for p in (folder / "frames").glob("*/*/session.json")}, key=lambda p: p.name)
for run in runs:
    when = datetime.strptime(run.name, "%Y%m%d-%H%M%S").timestamp()
    for one in run.iterdir():
        os.utime(one, (when, when), follow_symlinks=False)
last = runs[-1]
shutil.copyfile(last / "final.jpg", folder / "web" / "stack.jpg")
with fits.open(sorted(last.glob("light-*.fits"))[-1]) as frame:
    light = next(part for part in frame if part.data is not None)      # a compressed frame is in its second part
    snap.publish(light.data, folder / "web" / "latest.jpg", mono=snap.is_mono(light.header))
print(f"The last run is {last.parent.name} {last.name}: its stack and newest frame are the pictures shown.")
