# Phase 10 city circuits

Four fictional closed circuits use independent route geometry. They draw on place characteristics without reproducing public road layouts. Existing Walled Bazaar and Ring Express tracks and their record IDs remain available.

| Circuit | Driving layout | Scene |
| --- | --- | --- |
| Lahore Canal Gardens | Linked bends and broad sections | Canal water, stone promenade, bridges, garden gates and planted verges |
| Karachi Seafront | Wide sweepers | Coastal water, seawall, palms and waterfront pavilions |
| Islamabad Margalla | Avenue bends and chicanes | Faceted foothills, planted verges, modern buildings and a monument |
| Murree Hill Run | Tight linked turns and switchbacks | Pine trees, rock cuttings, retaining walls and guardrails |

Murree is a closed loop on a flat physics surface. Hills and cuttings are visual scenery. There is no simulated elevation or grade. The scenery uses original procedural polygons and the bundled Barlow Condensed font. No external map data, images or textures are included.

## References

- [Federal Department of Archaeology and Museums, Shalamar Garden](https://doam.gov.pk/public/sites/6510) for Lahore garden and canal context.
- [Trade Development Authority of Pakistan, Clifton Beach](https://texpo.tdap.gov.pk/travel/) for Karachi coastal context.
- [Capital Development Authority, Margalla Hills](https://www.cda.gov.pk/public/adventure) for Islamabad hills and vegetation.
- [Tourism Development Corporation of Punjab, Murree](https://tdcp.gop.pk/districts/murree) for hill and pine forest context.

These references supplied general context only. All route and scene geometry is independently authored.

## Verification

Choose Play, select a mode, then select a track. Tab changes focus and arrows select tracks. Circuit Race, Drift Challenge, Time Trial and Local Race use the same road and collision geometry. Day, night and rain are available in Settings.

The test suite drives ordered laps, checks barriers and gates, runs rivals and traffic, exercises all modes and renders both camera sizes with night rain. It also verifies existing record and Studio paths. Four real three-lap circuit runs with rivals, four timed drift challenges and four independent local races are tested separately for the city tracks. A reference scan checks the indexed nearest-road queries.

Capture actual frames with:

```powershell
python scripts/capture_cities.py docs/cities
python scripts/capture_cities.py docs/cities --night-rain
```

The frames in docs/cities come from the game renderer during a scripted, physics-driven Time Trial. They are not native Windows playtest recordings.

Measure the actual update and draw path with:

```powershell
python scripts/benchmark_cities.py --headless --frames 300 --output cities-benchmark.json
```

The benchmark uses a close camera, three rivals, four traffic cars, 60 warmup frames and uncapped updates. High uses day and dry conditions, Low uses night rain. Run without `--headless` on the presentation laptop for a native measurement. Headless results cannot establish the 60 FPS laptop target.

## Linux measurements

INTEL(R) XEON(R) PLATINUM 8573C, Python 3.12.16, Pygame CE 2.5.3, Linux-6.18.64-x86_64-with-glibc2.41. SDL dummy video and audio, 1280 x 720, close camera, three rivals and four traffic cars, 60 warmup and 300 uncapped frames. High uses day dry, Low uses night rain.

| Track | High FPS | High p95 ms | Low FPS | Low p95 ms |
| --- | ---: | ---: | ---: | ---: |
| Lahore | 41.7 | 42.01 | 33.5 | 56.006 |
| Karachi | 46.75 | 39.439 | 41.98 | 34.979 |
| Islamabad | 35.34 | 56.65 | 37.77 | 44.916 |
| Murree | 38.85 | 45.402 | 23.71 | 60.729 |

The 60 FPS target was not reached in these tests. Native laptop frame times, audio and input remain unverified.
