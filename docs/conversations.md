# Conversations at the telescope

<!-- The pictures are drawn by scripts, not taken as screenshots. The owner's sessions: how to add or change one is readme-pictures/README.md in the private repo Ryan-Clinton/telescopeyoke-logs (~/telescopeyoke-logs). -->

[README](../README.md) · [Documentation](README.md) · [How the agent runs a night](ai-operated-night.md)

What it is like to use: real questions asked on observing nights in November
and December 2026, and what the agent (Claude Code, running TelescopeYoke)
answered. They are redrawn from the saved sessions, not screenshots.

- **The replies are word for word.** Anything cut is marked `[…]`; the
  questions have only had their typing tidied.
- **Each was checked afterwards** against that night's logs. The line under a
  picture gives its date and, where there is more to tell, how it turned out,
  right or wrong.
- **They show one telescope**: a 150 mm Newtonian on an EQ3 mount, in a garden
  in Northern Ireland. Times are UT. Commands are as they were typed that
  night; today every one is `./ty NAME`.
- **They are examples, not proof.** What is proven is in
  [Validation](validation.md).

[Planning and setup](#planning-and-setup) · [Observing](#observing) · [Cloud and rain](#cloud-and-rain) · [Night end](#night-end)

## Planning and setup

### Give me the rest of the night in full.

![Give me the rest of the night in full: the question and the agent's reply](conversations/rest-of-the-night.png)

*5 December, 22:53. The night didn't follow it to the end: the Flaming Star kept 14 of 17 frames, the Monkey Head only 6, and cloud came from 05:00.*

### After 2, if it stays clear, does the Moon set and allow a nova patrol?

![After 2, if it stays clear, does the Moon set and allow a nova patrol?: the question and the agent's reply](conversations/moon-and-novae.png)

*21 November, 20:43. The order was changed after midnight, and cloud ended the night at 02:20.*

### Why can we not start Tabby now?

![Why can we not start Tabby now?: the question and the agent's reply](conversations/why-not-start-now.png)

*20 December, 17:56. The first guiding calibration lost its star and was repeated. Tabby's star then kept 34 of 34 frames.*

### What's the focus like?

![What's the focus like?: the question and the agent's reply](conversations/focus.png)

*5 December, 17:19. The best focus was kept, though the program crashed just after the sweep and was fixed that evening.*

### Polar alignment, one turn at a time

![Polar alignment, one turn at a time: the question and the agent's reply](conversations/polar-alignment.png)

*5 December, 18:34. The first "Go" is after turning the tripod. The replies' conversions from degrees on the sky to degrees of azimuth were rough: 1.73° is nearer 3.0° than 2.5°.*

### What were our last polar alignment figures?

![What were our last polar alignment figures?: the question and the agent's reply](conversations/last-polar-figures.png)

*18 December, 01:01.*

### Is the polar alignment not close enough, or should we spend time in this gap adjusting it?

![Is the polar alignment not close enough, or should we spend time in this gap adjusting it?: the question and the agent's reply](conversations/close-enough.png)

*12 December, 17:28. Cloud came, and no frames were taken that night.*

## Observing

### How's it going?

![How's it going?: the question and the agent's reply](conversations/how-is-it-going.png)

*5 December, 22:49. M33 finished with all 74 of its frames kept.*

### How is the guiding looking?

![How is the guiding looking?: the question and the agent's reply](conversations/guiding.png)

*5 December, 22:17.*

### Does M31 end at 00:41, or does it disappear at that time?

![Does M31 end at 00:41, or does it disappear at that time?: the question and the agent's reply](conversations/ends-or-disappears.png)

*5 December, 22:52.*

### Why so long on one filter?

![Why so long on one filter?: the question and the agent's reply](conversations/one-filter.png)

*22 November, 00:09. The SII ran, with 39 of 40 frames kept. Overcast at 02:20 stopped the rest.*

### Grab something that doesn't mind the Moon for a bit first.

![Grab something that doesn't mind the Moon for a bit first: the question and the agent's reply](conversations/round-the-moon.png)

*16 December, 21:28. IC 405 kept 4 frames in Ha and 15 of 20 in OIII. Cloud from 01:00 stopped the two galaxies.*

### Why not IC 405?

![Why not IC 405?: the question and the agent's reply](conversations/behind-something.png)

*18 December, 01:09. The telescope was parked after the polar check, with rain about.*

### Is it the kitchen light?

![Is it the kitchen light?: the question and the agent's reply](conversations/kitchen-light.png)

*21 November, 22:39. What did cause the swings was never settled.*

## Cloud and rain

### I think the rain will have passed us by about 21:15. What do you think?

![I think the rain will have passed us by about 21:15. What do you think?: the question and the agent's reply](conversations/will-the-rain-pass.png)

*21 December, 21:01. The radar was clear by 22:00. The 2½ clear hours didn't happen: cloud was back by 22:50 and rain by 23:10.*

### What are the airport cloud sensors saying?

![What are the airport cloud sensors saying?: the question and the agent's reply](conversations/airport-sensors.png)

*21 December, 21:02. The same evening as the one above.*

### How's the cloud and rain?

![How's the cloud and rain?: the question and the agent's reply](conversations/cloud-and-rain.png)

*5 December, 22:18. Right for the hours it called safe. One slip: it says the forecasts agree until 23:00, but one of them had cloud throughout.*

### It's getting a bit cloudy. How's the cloud data looking?

![It's getting a bit cloudy. How's the cloud data looking?: the question and the agent's reply](conversations/getting-cloudy.png)

*22 November, 20:41. Right: cloud reached the target within minutes, and the run lost its guide star.*

### Can you see a gap in the clouds coming?

![Can you see a gap in the clouds coming?: the question and the agent's reply](conversations/gap-in-the-cloud.png)

*22 November, 21:27. The person was right and the estimate was late: stars came back at 21:40, too thinly to use, and had gone by about 21:50.*

### Seeing any gaps now?

![Seeing any gaps now?: the question and the agent's reply](conversations/any-gaps-now.png)

*22 November, 22:07. No stars were seen again that night.*

## Night end

### I take it we had no dew?

![I take it we had no dew?: the question and the agent's reply](conversations/no-dew.png)

*21 November, 09:18.*

### I'm calling it.

![I'm calling it: the question and the agent's reply](conversations/calling-it.png)

*21 December, 23:44. The kit was indoors by 23:52.*
