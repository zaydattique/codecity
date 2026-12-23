# GULLYSHIFT 0.10.0 road test

The production path requires hardware GL 3.3 core. The figures below are isolated Linux SDL offscreen CPU rendering on Mesa 25.0.7 llvmpipe, LLVM 19.1.7, 256 bits. The adapter would be rejected on an ordinary launch. A test-only harness used the production renderer with the hardware guard replaced for lab inspection. Each row measures 20 uncaptured wall-clock frames after four warm-up frames. A separate timer-query sample was excluded. These short, shared-host measurements cannot validate Windows or establish a comparative speedup.

| Scene | Window | Scene per player | FPS | p95 ms |
| --- | --- | --- | ---: | ---: |
| Lahore dry day, circuit | 1280 × 720 | 1280 × 720 | 3.86 | 396.48 |
| Lahore wet night, local | 1280 × 720 | 1280 × 360 | 3.62 | 521.44 |
| Lahore wet night, circuit | 960 × 540 | 960 × 540 | 8.62 | 159.78 |

Median 720p dry update took 48.07 ms and drawing took 189.94 ms. The main scene took the longest in that isolated timer sample. A laptop may have completely different costs. Use the native checks in [the release guide](HIGH_ONLY_RELEASE.md). No 1080p or ten-minute physical run is available.

The offscreen comparison uses the 0.9.1 wheel and candidate on the same four circuits, 24 metres from the start with the same orange Mark X, road tangent, chase setting, time and weather. Both resolutions include day and wet night. The Garage set covers six cars at four angles. The moving frames use the same controller sequence and may differ in position after drivetrain changes. The first iteration exposed prominent head restraints and uniformly triangular pines. The revision lowered rear restraints, varied branches and spacing, and retained the kerb and shadow detail.

The private reference has stronger motion cues, deeper body recesses, finer city detail and more convincing water spray. The candidate still uses stylised glazing, crossed foliage, planar reflections and procedural sound. Murree has visual terrain with planar road physics. Body damage remains local to the current run. Physical listening, recognition by independent viewers, frame pacing and interactive parity remain open.

The four separate diagnostic clips use scripts/film.py with --stride 2, a 24 Hz control stream, 120 Hz simulation and 12 encoded frames per simulated second with the game PCM. Recovery stayed in a slide for 44 control samples after release, recovered without damage, and the opposing input struck the side barrier. The city sequence includes a Murree DNF and restart. The Studio sequence uses temporary saves. All previous profile tables below describe historical versions only.

## Historical road test after PR 25

Historical PR #26 evidence. 0.9.0 removes production fallback and other profiles. See [current release checks](HIGH_ONLY_RELEASE.md).

**Visual and hardware acceptance remain open.** The new captures are real Python game output on Linux with offscreen SDL and Mesa llvmpipe. They show the actual materials and camera. They cannot establish real-time playback on Windows. No footage or textures from the private comparison were incorporated.

## What changed on the road

The original silent 22.67 s capture showed the same hard face boundaries across the roof and bumper, dark flat glazing, sparse road edges and repeated facades. In the 26 s comparison the near car stays legible while road highlights and nearby architecture move at different speeds. Warm directional shadows define the daylight scene. Night reflections track the actual street. These properties guided the Lahore work.

Earlier Lahore capture from PR 25

![Earlier native GL scene](road-test/pr25.jpg)

Lahore in PR #26, with the same route but a different point on the lap

![Lahore chase](road-test/canal_ring-day.jpg)

Wet Karachi at night

![Karachi with mirrored streetlights and spray](road-test/karachi_seafront-wet.jpg)

The bonnet, boot, lights, glass, wheel arches and trim read more clearly. A closer camera, kerb motion, varying canopy shadows and reduced-resolution mirror pass give the car a stronger connection to the road. The benchmark still has rounder and more recognisable vehicle surfaces, richer facade detail, more spatially varied light and stronger sustained speed. The cabin, planar foliage, repeating buildings, bright lamp cores and simplified crash deformation still look stylised. Paint and glass use an analytic environment. Only flat water and wet road use mirrored scene geometry. Lighting is limited to nearby pools of light. No physical hill grade or banking is simulated in Murree. Bazaar, Ring Express and fallback art are simpler. No claim of exact model recognition, manufacturer CAD, measured vehicle performance or a passed visual gate.

## Geometry and lighting

The renderer retains one simulation unit per 0.1 metres. Vehicle drawings use six sets of cross sections and trim shapes. The bake welds compatible vertices and keeps crease boundaries. Body packs are independent of the four rotating wheels. Each GSM1 header contains ASCII magic and two little-endian uint32 counts. Its zlib stream holds twelve float32 components per vertex (position, normal, RGB tint, UV, material number), then uint32 triangle indices. The loader validates counts, finite values, stream length and index bounds. Optional decal variants use the same source drawings when first cached.

Road UVs follow the route. The 256 square aggregate map packs tangent normal XY, roughness and occlusion in RGBA. The lit path decodes sRGB, evaluates a GGX-style highlight and uses a fitted tone curve. Metal response comes from material constants. Shadow depth is sampled with comparison filtering. The wet plane pass uses depth testing, rejects submerged geometry and mixes its image according to puddle coverage. A single plane limits the accuracy of reflections. Instanced tree cutouts, cell visibility, lower detail cars and capped effects limit work. The renderer never needs framebuffer readback for ordinary driving.

| Profile | Scene scale | Lighting and effects |
| --- | ---: | --- |
| Low | 72% | Shorter range, reduced foliage and effects, no reflection or shadow pass |
| Medium | 89% | Daylight shadows and 320 × 180 wet reflections |
| High | 100% | Filtered daylight shadows, 640 × 360 wet or 320 × 180 dry waterfront reflections, edge smoothing and highlight bloom |

## Measured behaviour

Linux x86-64, AMD EPYC 7763, Python 3.12.16, Pygame CE 2.5.3, offscreen SDL, LLVM 19.1.7 llvmpipe. The [new run](road-test/isolated-native.json) used the same Lahore driver, conditions and real swap measurement as the [earlier run](PHASE12_13_RELEASE.md). Each had 60 warmup frames. The new run measured 120 frames per case, the earlier one measured 300. Shared host scheduling varied considerably, including for unchanged software rendering. Each entry shows FPS / p95 milliseconds.

| Scene | PR 25 CPU GL | New CPU GL | New SDL software |
| --- | ---: | ---: | ---: |
| 1280 × 720 High day circuit | 22.19 / 67.33 | 2.40 / 911.46 | 25.25 / 65.48 |
| 1280 × 720 Low night rain circuit | 13.64 / 153.63 | 5.78 / 378.24 | 14.33 / 138.89 |
| 960 × 540 Low night rain split | 14.44 / 125.60 | 6.13 / 358.39 | 16.33 / 119.34 |

These measurements miss both targets. The High median draw was 314.90 ms and update 2.71 ms. A separate 90-frame run gave 3.43, 13.19 and 8.65 FPS for the GL cases. During optimisation a short synchronised diagnostic showed reflected scenery draw time drop from 64.11 to 29.29 ms and sampled car buffers drop from 2,225,784 to 1,537,080 bytes. Sampled city geometry was 3,329,424 bytes. This excludes textures, driver allocations and render targets. Further profiling on a physical GPU is needed. Auto selection rejects software GL. The separate EGL probe only draws a static test scene.

The four SDL dummy benchmarks used 300 measured frames per case. FPS ranges were 28.05 to 61.32 for benchmark.py, 24.35 to 96.56 for benchmark_local.py, 29.42 to 48.11 for benchmark_cities.py and 35.99 to 285.44 across editing and driving for benchmark_studio.py. None measures laptop performance.

## Driving, recordings and progression

The game still runs 120 physics steps per simulated second. [Stock measurements](road-test/roster.json) show 19.05 seconds to 100 km/h for the Alto and 5.258 seconds for the Mark X under identical dry straight-line input. These are arcade tuning outcomes. Rear traction returns progressively after handbrake release. The controller used for QA supplies inputs and never advances a car by writing its position.

The capture script uses a temporary profile, skips countdown, equips the required car in isolation and draws each frame from the game. It exports the same synthesised driving PCM as the mixer, including slip, engine, shifts and events. Video is 960 × 540 at 24 encoded frames per simulation second with mono 22,050 Hz AAC. No real-time throughput or physical listening claim follows from this export. The full recordings and per-frame CSV traces are in the separate delivery.

* Lahore runs continuously for 73.25 s through the time trial and Results. The driver uses nitro, handbrake from 3.25 s, countersteers and clips the barrier. It finishes with 19.682 damage after 493.63 m of sampled movement. Peak speed is 78 km/h. This run includes a collision during the slide.
* [Recovery](road-test/recovery.csv) is a 12 s uncut second run with 46 consecutive sliding frames from 3.75 s to 5.625 s after handbrake release, 42.624° peak absolute slip, countersteering and zero damage.
* Cities runs 29.17 s through wet Karachi, Islamabad and a severe Murree collision with DNF and restart. Each route restarts the car. Do not interpret distance across those transitions as road travel.
* Garage and Studio runs 24.33 s, showing the turntable, theme selection, starter route, validation, saving and test drive.
* Separate clean-profile trials earned 350 CR per city. After the 900 CR KE70 purchase the wallet retained 500 of 1,400 CR and the car remained equipped after reopening. Preview unlocks in the capture tool were excluded from this check.

## Studio quick run

![Starter route with gates](road-test/studio.jpg)

Open Track Studio, press F3 and select a theme, then F2 for a starter. Edit the centreline and width, add scenery and use F4 to rebuild gates. F6 checks the route. Correct any highlighted segment and save with Ctrl+S. Reopen with Ctrl+O and press F5 to drive. F1 shows the tool shortcuts.

![Actual test drive on the new route](road-test/studio-test.jpg)

Automated validation exercised theme, checkpoints, undo, redo, export, import, reopening, a 45.35 s test lap and a 43.98 s custom time trial. Both returned zero credits. Lap times do not measure how fast a person can create a circuit.

## Reproduction

From an editable development install, run the commands below. Pillow with RAQM and a local Noto Naskh Arabic Bold file are only needed to reletter signs. FFmpeg is only needed to record.

```powershell
python scripts/bake.py
python scripts/lettering.py C:\Fonts\NotoNaskhArabic-Bold.ttf
python scripts/proof.py captures
python scripts/film.py Lahore.mp4
python scripts/film.py Recovery.mp4 --recovery
python scripts/film.py Cities.mp4 --cities
python scripts/film.py Tour.mp4 --demo
python scripts/verify_career.py --capture-dir earned
python scripts/verify_upgrade.py --measure timings.json --frames 300
python scripts/laptop.py --out laptop.json
```

Regression ran 165 tests. Ruff lint and formatting passed. The [isolated Linux wheel](road-test/installed.json) started from local wheels and checked resources, garage, settings, Studio, a 68.742 s lap and local pause. The Linux frozen build passed its dummy release check. The Windows archive contains pinned x64 wheels, asset checks, a manifest and launcher. A clean Windows install, executable build, hardware adapter, audio, keyboard rollover, drift feel and a timed human Studio run remain unverified. Keep the 60 FPS and 20 ms p95 single-player goals and 30 FPS split-screen goal.
