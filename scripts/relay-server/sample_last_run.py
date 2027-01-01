"""The reviewer's sample put in step with itself. Its runs were made by day on the pretend telescope, so they are moved EARLIER hours back, into
the night: their folders, every time and name in the files that say them, and their frames' headers. Once: .moved says it is done. Each run's files carry the time it was made (copying and renaming gave all of them one time,
so that the "last run" was whichever came first), and the two pictures a chat is shown are of the last run. TY_DEMO=1 TY_DATA=FOLDER python3 THIS FOLDER"""
import os
import re
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snap                                     # noqa: E402
from astropy.io import fits                     # noqa: E402

EARLIER = 5                                     # hours: 09:44 becomes 04:44, and 00:14 19:14 the evening before
NAME = re.compile(r"(?<!\d)(202\d{5}-\d{6})(?!\d)")
ISO = re.compile(r"(?<!\d)(202\d-\d\d-\d\dT\d\d:\d\d:\d\d)")
EPOCH = re.compile(r"(?<![\d.])(17\d{8})(?=[.,}\]\s]|$)")


def earlier(text):
    """`text` with every run's name, date and time EARLIER hours back."""
    for shape, how in ((NAME, "%Y%m%d-%H%M%S"), (ISO, "%Y-%m-%dT%H:%M:%S")):
        text = shape.sub(lambda m: (datetime.strptime(m[1], how) - timedelta(hours=EARLIER)).strftime(how), text)
    return EPOCH.sub(lambda m: str(int(m[1]) - EARLIER * 3600), text)


def into_the_night(folder):
    for kind in ("json", "jsonl", "csv"):
        for part in ("frames", "candidates", "web"):
            for one in (folder / part).rglob(f"*.{kind}"):
                said = one.read_text(encoding="utf-8")
                one.write_text(earlier(said), encoding="utf-8")
    for one in (folder / "frames").rglob("*.fits"):
        with fits.open(one, mode="update") as held:
            for part in held:
                if "DATE-OBS" in part.header:
                    part.header["DATE-OBS"] = earlier(str(part.header["DATE-OBS"]))
    for run in list((folder / "frames").glob("*/202*-*")):
        run.rename(run.with_name(earlier(run.name)))
    (folder / ".moved").touch()


folder = Path(sys.argv[1]).resolve()
if not (folder / ".moved").exists():
    into_the_night(folder)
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
