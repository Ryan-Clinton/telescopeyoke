# 21 December 2026: the rain alarm that rang while the owner was out

## What happened (UT, from the rain watch's own log and the session)

| Time | Event |
|---|---|
| 17:15 | Rain warning; ntfy wake pushed 10 times, no answer, bedroom light flashed. |
| 17:47 | Owner: going out for a couple of hours; park, warm the camera, the scope goes in its bag. |
| 17:48-17:51 | Parked and warmed. The rain watch left as it was: kit still recorded "out", wake and light on. |
| 18:00 | Owner: "yeah its bagged". Nothing changed. |
| 18:22 | Rain warning: wake pushes while the owner was driving, light flashed; answered at the third push. |
| 18:36 | Owner complained about being alerted while driving. I explained and offered a "bagged" state, then **asked and waited** instead of acting. |
| 19:04 | Rain warning: wake push while the owner was shopping, light flashed. |
| 19:06 | I replaced the watch with one without wake or light. |
| 19:08 | schedule.py's rain guard saw no watch with `--wake`, took the quiet one for none, and started a wake watch again (and said so on the phone). |
| 19:09-19:10 | Stopped; kit recorded bagged on the owner's word; the code fixed. |

## Why

1. **The owner's word was not acted on.** "Bagged" was read as "still out, so the watch stays as it is". Nobody
   asked what the alarm was for once the scope was covered and its owner away: it is for covering the scope,
   which could not be done from a car or a shop.
2. **A complaint was answered with a question.** The rule is to offer fixes, never to disable; a quiet watch
   that still warns is a fix, not a disabling, and it could have been applied at 18:36 and offered afterwards.
   Asking left it ringing for another half hour.
3. **The code had no state for a covered kit.** kitwatch knew only "out" and "in", and the guard restarts any
   watch without `--wake` while the kit is "out", so even a quiet watch was undone within two minutes.

## Fixed (commit "A bagged kit: rain gives one plain notice...")

- `./kitwatch.py --bagged`, on the owner's word: rain gives one plain phone notice per warning, no wake pushes,
  no light; the guard starts no wake watch. `--out` brings the full alarm back, `--in` ends it.
- In use now: recorded bagged at 19:10.
