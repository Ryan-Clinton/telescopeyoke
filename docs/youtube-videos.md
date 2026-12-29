# The videos on YouTube

The films of tests put on the channel [@TelescopeYoke](https://www.youtube.com/@TelescopeYoke): the address, title and description of each, as they were given. A new one goes in here the day it is made public, and a change to one (`./ty youtube details ID --details FILE.json`) changes it here too. How a film is made: [streaming](streaming.md), "A film of a test, with the conversation".

A film of a fix to other people's software is planned with the finding ([bug-hunting.md](agents/bug-hunting.md), "What we can show"): the fault, in
simulation where it could move the mount wrongly; the mended software on the telescope; a check that is not the driver's own; the test and the link upstream.

## Polar aligning by ear

- Address: https://youtu.be/p2TGYgYq55w
- Public since: 28 December 2026
- Title: Polar Alignment by Ear with KStars & Ekos (Sky-Watcher EQ3 Pro)
- Tags: polar alignment, how to polar align a telescope, Ekos polar alignment, KStars, Ekos, INDI, equatorial mount, Sky-Watcher EQ3 Pro, astrophotography, TelescopeYoke
- The test it shows: [ekos-sky-test.md](development/ekos-sky-test.md), "Passed already"
- Description:

> Polar aligning an equatorial telescope mount without looking at a screen: KStars and Ekos photograph the stars, and the laptop says which way to move the mount and how far while the bolts are turned by hand.
>
> What happens: the numbers are arcminutes, sixtieths of a degree. The mount starts about 6 too high and 3 too far east, and ends about half an arcminute out both ways by KStars's own reading. A separate program checked it twice afterwards with the bolts untouched: 0.3 and 0.3, then 1.5 sideways and 0.2 up-down.
>
> The spoken directions are our own addition to KStars, being tested here. They are not in the released version. Offered to KStars on 28 December 2026, waiting for review: https://invent.kde.org/education/kstars/-/merge_requests/1935
>
> TelescopeYoke, open-source tools for an ordinary Sky-Watcher telescope: https://ryanclinton.uk/projects/telescopeyoke/
>
> Equipment: Sky-Watcher 150P Newtonian on an EQ3 Pro mount, with KStars, Ekos and INDI on a Linux laptop. Filmed by a night vision security camera on 28 December 2026, with the sound from a phone.

## Focusing by ear

- Address: https://youtu.be/vDUNKJdxB9c
- Public since: 28 December 2026
- Title: Manual Telescope Focusing by Ear with KStars & Ekos (No Screen Needed)
- Tags: manual telescope focusing, how to focus a telescope, KStars, Ekos, INDI, HFR, astrophotography focus, Newtonian telescope, Sky-Watcher 150P, EQ3 Pro, TelescopeYoke
- The test it shows: [ekos-sky-test.md](development/ekos-sky-test.md), "Passed already"
- Description:

> How to focus a telescope by hand without looking at a screen: KStars and Ekos measure the stars in each picture and the laptop speaks the number. Smaller is sharper, so you turn the focus knob and listen.
>
> What happens: the focus was put well out on purpose. The spoken star size (HFR) starts at 28, climbs to 53 when the knob goes the wrong way, then comes down to about 3, with a lowest of 2.4, on a gusty night. Measured again afterwards the stars were still a little soft, at 3.8 where 1.9 is usual. How much of that was the wind isn't known.
>
> The spoken numbers are our own addition to KStars, being tested here. They are not in the released version. Offered to KStars on 28 December 2026, waiting for review: https://invent.kde.org/education/kstars/-/merge_requests/1935
>
> TelescopeYoke, open-source tools for an ordinary Sky-Watcher telescope: https://ryanclinton.uk/projects/telescopeyoke/
>
> Equipment: Sky-Watcher 150P Newtonian on an EQ3 Pro mount, with KStars, Ekos and INDI on a Linux laptop. Filmed by a night vision security camera on 28 December 2026, with the sound from a phone.

## This is home, part 1 (the retake)

- Address: https://youtu.be/KvZlCx4VVfI
- Public since: 28 December 2026
- Title: New Set Home Button for INDI EQMod, Tested on a Real Sky-Watcher EQ3 Mount
- Tags: INDI EQMod, EQMod, INDI, Sky-Watcher EQ3 Pro, telescope mount home position, set home position, EQDIR cable, equatorial mount, KStars, Ekos, astrophotography, TelescopeYoke
- The test it shows: [ekos-sky-test.md](development/ekos-sky-test.md), C2
- Description:

> A telescope mount only knows where it points by counting from its home position. This is a test of a new "This is home" button for INDI's EQMod driver, which tells the mount: home is where you are now.
>
> Pressed away from home, the numbers must change and the telescope must not move. Pressed while the mount is parked, tracking or turning, the button must refuse.
>
> What happens: all 13 checks passed. About 4 degrees from home, both counts were set to home and no motor was started. The button refused all six times it should. The mount was then driven back to where it began, and home was set again there.
>
> Part 2, the mount switched off and its USB lead pulled out: https://youtu.be/ju8cFz9dDsk
>
> Still to test: a stop during a guide pulse, and a night under the stars.
>
> The button is our own addition to INDI's EQMod driver 1.8 (our commit ec33793), being tested here. It is not in the released version.
>
> TelescopeYoke, open-source tools for an ordinary Sky-Watcher telescope: https://ryanclinton.uk/projects/telescopeyoke/
>
> Equipment: Sky-Watcher 150P Newtonian on an EQ3 Pro mount, with INDI on a Linux laptop. Filmed by a night vision security camera on 28 December 2026, with its own sound.

## This is home, part 2: the leads

- Address: https://youtu.be/ju8cFz9dDsk
- Public since: 28 December 2026
- Title: INDI EQMod Set Home Test: Mount Power Cut & USB Cable Pulled (Sky-Watcher EQ3)
- Tags: INDI EQMod, EQMod, INDI, Sky-Watcher EQ3 Pro, telescope mount home position, set home position, EQDIR cable, equatorial mount, KStars, Ekos, astrophotography, TelescopeYoke
- The test it shows: [ekos-sky-test.md](development/ekos-sky-test.md), C2
- Description:

> What happens when a telescope mount loses power, or its USB lead comes out, while INDI's EQMod driver is running? This is part 2 of the test of a new "This is home" button, on a real Sky-Watcher EQ3 mount.
>
> The button tells the mount that where it points now is home. Here the mount is switched off and on, and its lead is pulled out twice, once as the button is pressed. The driver must notice, come back knowing where the mount is, and never move it by itself.
>
> What happens: all 13 checks passed. With the power off it could not connect, then came back at home. With the lead out it said so and kept its place, and the button refused. An old star alignment was cleared, the mount parked at the new home, and home was remembered after a restart.
>
> Part 1, the button itself: https://youtu.be/KvZlCx4VVfI
>
> Still to test: a stop during a guide pulse, and a night under the stars.
>
> The button is our own addition to INDI's EQMod driver 1.8 (our commit ec33793), being tested here. It is not in the released version.
>
> TelescopeYoke, open-source tools for an ordinary Sky-Watcher telescope: https://ryanclinton.uk/projects/telescopeyoke/
>
> Equipment: Sky-Watcher 150P Newtonian on an EQ3 Pro mount, with INDI on a Linux laptop. Filmed by a night vision security camera on 28 December 2026, with the sound from a phone.

## Told to stop, it started again: the motor's sound

- Address: https://youtu.be/GeO_vk3t9R8
- Public since: 28 December 2026
- Title: Telescope Mount Won't Stay Stopped: INDI EQMod Guide Pulse Bug, Heard at the Motor
- Tags: INDI EQMod, EQMod, INDI, Sky-Watcher EQ3 Pro, telescope mount, autoguiding, guide pulse, RA motor sound, equatorial mount, EQDIR cable, KStars, Ekos, astrophotography, TelescopeYoke
- The test it shows: [ekos-sky-test.md](development/ekos-sky-test.md), C4
- Description:

> A telescope mount is told to stop, goes quiet, and then starts its motor again by itself. This is the sound of a fault we found in INDI's EQMod driver, and of the same test with it mended, on a real Sky-Watcher EQ3 Pro.
>
> A mount follows the stars with one motor, and guiding nudges it with short pulses. If the mount was told to stop during a west pulse, the pulse's timer carried on, and when it ran out the driver started the motor again, while saying tracking was off.
>
> What happens: with the driver as it was, the motor goes quiet for 0.9 seconds, then runs on for 20 more until it is stopped again. With the mend it goes quiet and stays quiet. A north pulse does not bring the fault out with either.
>
> There is no film: a phone was held to the RA motor, and the picture is drawn from its sound. The panel is the mount's own log. The motor's tones are 53.09 Hz apart, and following the stars this mount turns 53.11 counts a second. The low rumble in places is heating boilers nearby. The sound was turned up by the same amount all the way through, with only the loudest peaks held down.
>
> Not tested: other mounts. The mend is our own change to INDI's EQMod driver 1.8 (our commit b34d130; before it, 6ee08b9). It is not in the released version.
>
> TelescopeYoke, open-source tools for an ordinary Sky-Watcher telescope: https://ryanclinton.uk/projects/telescopeyoke/
>
> Equipment: Sky-Watcher EQ3 Pro mount on an EQDIR lead, with INDI on a Linux laptop. Recorded on 28 December 2026.
