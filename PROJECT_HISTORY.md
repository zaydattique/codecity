# Project history

## 2026-12-20: Phase 0

- Created the Python package, original title artwork, isometric street renderer and Canal Ring data.
- Added working title navigation, fixed-step driving, steering, braking, handbrake, road collision, follow camera, pause and restart.
- Added local settings for resolution, quality and volume, with validation and atomic saves.
- Added synthesized interface and engine audio, tests, a benchmark script and a Windows packaging script.
- Passed 17 tests and Ruff checks on Linux with Python 3.12.16 and Pygame CE 2.5.3.
- Built a wheel, installed it in a fresh virtual environment and launched five frames with SDL dummy video and audio.
- Reviewed rendered menu, settings and driving frames at 1280 x 720 and 960 x 540 using SDL dummy output. Native Windows interaction and audio were not verified.

### Benchmark

Measured on Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup frames and 300 uncapped update/draw frames per setting. No vsync requested. The benchmark includes periodic resets and fixed-step driving. These are headless throughput measurements and do not establish laptop or Windows frame rates.

| Resolution | Quality | FPS | Median ms | p95 ms |
| --- | --- | ---: | ---: | ---: |
| 1280 x 720 | High | 669.41 | 1.331 | 2.467 |
| 960 x 540 | High | 352.77 | 2.655 | 3.889 |
| 1280 x 720 | Low | 651.72 | 1.387 | 2.054 |
| 960 x 540 | Low | 422.84 | 2.184 | 3.393 |

Run `python scripts/benchmark.py --headless --frames 300` to repeat the measurement. Results vary with hardware and system load.

## 2026-12-20: Phase 1

- Added reverse, nitro, drift chains, ordered checkpoints, three-lap timing, countdown, results and local personal records.
- Added isometric, chase and close cameras, a held rear view, bounded tyre marks and smoke, and isometric impact shake.
- Passed 26 tests and Ruff on Linux. A deterministic test controller drove all three laps through the physics and checkpoint systems. Tests also exercised reverse, nitro, drift scoring, camera switching, pause and results.
- Reviewed actual SDL dummy renders at 1280 x 720 and 960 x 540. Native Windows interaction and laptop performance remain unverified.

### Phase 1 benchmark

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup frames and 300 uncapped update/draw frames per setting. The straight driving benchmark resets periodically and does not measure a crowded race. No vsync requested. These headless throughput measurements do not establish Windows laptop performance.

| Resolution | Quality | Camera | FPS | Median ms | p95 ms |
| --- | --- | --- | ---: | ---: | ---: |
| 1280 x 720 | High | Isometric | 674.91 | 1.404 | 1.899 |
| 1280 x 720 | High | Chase | 124.22 | 7.966 | 10.593 |
| 1280 x 720 | High | Close | 135.16 | 7.426 | 9.642 |
| 960 x 540 | High | Isometric | 424.46 | 2.226 | 3.246 |
| 960 x 540 | High | Chase | 108.78 | 8.808 | 11.787 |
| 960 x 540 | High | Close | 112.15 | 8.731 | 11.494 |
| 1280 x 720 | Low | Isometric | 717.64 | 1.326 | 1.644 |
| 1280 x 720 | Low | Chase | 186.73 | 5.030 | 6.545 |
| 1280 x 720 | Low | Close | 195.06 | 4.923 | 6.287 |
| 960 x 540 | Low | Isometric | 429.12 | 2.075 | 3.549 |
| 960 x 540 | Low | Chase | 135.31 | 7.048 | 9.769 |
| 960 x 540 | Low | Close | 144.49 | 6.607 | 9.123 |

Repeat with `python scripts/benchmark.py --headless --frames 300`.

## 2026-12-20: Phase 2

- Added three fictional cars with distinct acceleration, speed, steering, braking and grip.
- Added a live rotating garage preview with paint, wheel and decal choices, three upgrade categories and local purchases.
- Circuit finishes award credits. Car unlocks require finish counts and credits. Garage choices, levels and progression persist in a validated local profile.
- Added recovery for invalid garage files with a retained backup.
- Passed 39 tests and Ruff on Linux. Tests cover actual tuned physics, appearance rendering, purchases, save failures and recovery.
- Built and installed a fresh wheel in a clean environment. SDL dummy launch and the installed garage screen passed.
- Reviewed SDL dummy garage renders at 1280 x 720 and 960 x 540. Native Windows interaction remains unverified.

### Phase 2 benchmark

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup frames and 300 uncapped update/draw frames per setting. Straight driving with the starter car. No vsync requested. These measurements do not establish Windows laptop performance.

| Resolution | Quality | Camera | FPS | Median ms | p95 ms |
| --- | --- | --- | ---: | ---: | ---: |
| 1280 x 720 | High | Isometric | 572.00 | 1.609 | 2.489 |
| 1280 x 720 | High | Chase | 117.86 | 8.441 | 11.640 |
| 1280 x 720 | High | Close | 112.52 | 8.418 | 12.753 |
| 960 x 540 | High | Isometric | 279.41 | 3.432 | 5.314 |
| 960 x 540 | High | Chase | 105.84 | 9.508 | 11.657 |
| 960 x 540 | High | Close | 108.21 | 8.982 | 11.955 |
| 1280 x 720 | Low | Isometric | 612.46 | 1.579 | 2.019 |
| 1280 x 720 | Low | Chase | 179.86 | 5.471 | 7.076 |
| 1280 x 720 | Low | Close | 195.39 | 5.020 | 5.858 |
| 960 x 540 | Low | Isometric | 352.37 | 2.626 | 4.019 |
| 960 x 540 | Low | Chase | 139.06 | 6.747 | 10.597 |
| 960 x 540 | Low | Close | 157.19 | 6.149 | 8.306 |


## 2026-12-20: Phase 3

- Added Walled Bazaar and Ring Express alongside Canal Ring, with separate layouts, widths, scenery seeds and palettes.
- Added Circuit Race with three steering and braking rivals, four traffic cars, contact response and live position.
- Added a 90 second Drift Challenge and a single-lap Time Trial. Play and Records support track and mode selection.
- Added per-event personal bests and preserved existing circuit records when first saving event records.
- Passed 53 tests, Ruff lint and formatting checks on Linux. Automated drivers completed real three-lap races on all three tracks and time trials on each track.
- Built and installed a fresh wheel in a clean environment. SDL dummy launch and installed circuit rendering passed for all tracks.
- Reviewed SDL renders of event selection and driving at 1280 x 720 and Records at 960 x 540. Native Windows interaction and packaging remain unverified.

### Phase 3 benchmark

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio. Canal Ring Circuit Race with three rivals, four traffic cars and a route-following test driver. Each setting used 60 warmup frames and 300 uncapped update and draw frames. No vsync was requested. These measurements do not establish Windows laptop performance.

| Resolution | Quality | Camera | FPS | Median ms | p95 ms |
| --- | --- | --- | ---: | ---: | ---: |
| 1280 x 720 | High | Isometric | 191.14 | 5.068 | 6.401 |
| 1280 x 720 | High | Chase | 95.27 | 10.243 | 12.709 |
| 1280 x 720 | High | Close | 104.03 | 9.437 | 11.400 |
| 960 x 540 | High | Isometric | 153.61 | 6.342 | 7.968 |
| 960 x 540 | High | Chase | 84.77 | 11.080 | 14.401 |
| 960 x 540 | High | Close | 82.02 | 11.540 | 16.899 |
| 1280 x 720 | Low | Isometric | 162.30 | 5.841 | 8.698 |
| 1280 x 720 | Low | Chase | 113.24 | 8.436 | 11.548 |
| 1280 x 720 | Low | Close | 118.16 | 8.202 | 11.052 |
| 960 x 540 | Low | Isometric | 148.44 | 6.437 | 8.803 |
| 960 x 540 | Low | Chase | 103.11 | 9.376 | 11.825 |
| 960 x 540 | Low | Close | 110.54 | 8.721 | 10.788 |

Repeat with `python scripts/benchmark.py --headless --frames 300`.


## 2026-12-21: Phase 4

- Added a grid-based Track Studio with road points, curves, junctions, start and finish lines, checkpoints and a starting grid.
- Added barriers, markets, walls, lamps and validated local PNG scenery. Physical scenery collides with cars.
- Added move, delete, rotation, undo, redo, zoom, pan, validation, save, load, import, export and immediate test driving.
- Saved tracks appear in Play and Records. Test drives do not award credits or save records.
- Passed 64 tests and Ruff lint and formatting on Linux. Tests include driving a created circuit to completion, image rendering in all cameras, file validation and editor navigation.
- Built and installed a fresh wheel and launched with SDL dummy video and audio. Reviewed actual editor renders at 1280 x 720 and 960 x 540 and custom driving in isometric and chase views. Native Windows interaction and executable packaging remain unverified.

### Phase 4 benchmark

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup frames and 300 uncapped update/draw frames per setting. No vsync requested. The circuit benchmark includes three rivals and four traffic cars. These measurements do not establish Windows laptop performance.

| Resolution | Quality | Camera | FPS | Median ms | p95 ms |
| --- | --- | --- | ---: | ---: | ---: |
| 1280 x 720 | High | Isometric | 217.81 | 4.476 | 5.289 |
| 1280 x 720 | High | Chase | 92.94 | 10.458 | 13.866 |
| 1280 x 720 | High | Close | 106.33 | 9.125 | 11.190 |
| 960 x 540 | High | Isometric | 167.46 | 5.639 | 7.074 |
| 960 x 540 | High | Chase | 89.61 | 10.765 | 13.478 |
| 960 x 540 | High | Close | 95.29 | 10.110 | 12.462 |
| 1280 x 720 | Low | Isometric | 194.60 | 4.934 | 6.645 |
| 1280 x 720 | Low | Chase | 129.76 | 7.571 | 8.784 |
| 1280 x 720 | Low | Close | 139.08 | 7.049 | 8.095 |
| 960 x 540 | Low | Isometric | 181.96 | 5.378 | 6.573 |
| 960 x 540 | Low | Chase | 111.96 | 8.583 | 10.992 |
| 960 x 540 | Low | Close | 115.13 | 8.429 | 10.308 |


The Studio benchmark uses high quality, 26 markets and a route-following test driver, with the same warmup and frame counts.

| Resolution | Screen | FPS | Median ms | p95 ms |
| --- | --- | ---: | ---: | ---: |
| 1280 x 720 | Studio | 522.00 | 1.775 | 3.339 |
| 1280 x 720 | Test Drive | 683.19 | 1.391 | 1.817 |
| 960 x 540 | Studio | 410.43 | 2.377 | 2.748 |
| 960 x 540 | Test Drive | 397.28 | 2.349 | 3.389 |

Repeat with `python scripts/benchmark.py --headless --frames 300` and `python scripts/benchmark_studio.py --headless --frames 300`.


## 2026-12-21: Phase 5

- Added Local Race with two independent cars, split views, shared contacts, separate lap clocks and finish results.
- Added persistent, independently remappable keyboard controls for both players.
- Added day and night lighting, rain, reduced wet grip and braking, and bounded rain effects.
- Added speed-sensitive engine tones, tyre, impact, nitro and rain sounds with separate playback channels.
- Passed 72 tests and Ruff lint and formatting on Linux. Two route-following drivers completed a real three-lap local race. Tests cover simultaneous finishes, pause, camera separation, wet physics and control persistence.
- Built and installed a fresh wheel. SDL dummy launch and installed wet-night split-screen rendering passed. Reviewed split-screen and controls at 960 x 540 and split-screen at 1280 x 720.
- Native Windows keyboard rollover, audible output and laptop performance remain unverified.

### Phase 5 performance

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup frames and 300 uncapped update/draw frames per setting. Split-screen measurements use two route-following test drivers with audio muted. No vsync requested. These are headless measurements, not a laptop performance guarantee.

| Resolution | Quality | Weather | Camera | FPS | Median ms | p95 ms |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 1280 x 720 | High | Day dry | Isometric | 335.79 | 2.935 | 3.445 |
| 1280 x 720 | High | Day dry | Chase | 79.50 | 12.269 | 15.271 |
| 1280 x 720 | High | Night rain | Isometric | 268.97 | 3.619 | 4.251 |
| 1280 x 720 | High | Night rain | Chase | 74.45 | 13.194 | 14.918 |
| 960 x 540 | High | Day dry | Isometric | 280.95 | 3.450 | 4.142 |
| 960 x 540 | High | Day dry | Chase | 69.59 | 13.473 | 20.841 |
| 960 x 540 | High | Night rain | Isometric | 202.06 | 4.724 | 6.132 |
| 960 x 540 | High | Night rain | Chase | 64.49 | 15.099 | 18.754 |
| 1280 x 720 | Low | Day dry | Isometric | 340.61 | 2.844 | 3.534 |
| 1280 x 720 | Low | Day dry | Chase | 92.01 | 10.713 | 13.431 |
| 1280 x 720 | Low | Night rain | Isometric | 273.17 | 3.608 | 4.221 |
| 1280 x 720 | Low | Night rain | Chase | 87.78 | 11.304 | 13.280 |
| 960 x 540 | Low | Day dry | Isometric | 242.24 | 3.917 | 5.325 |
| 960 x 540 | Low | Day dry | Chase | 85.95 | 11.546 | 13.694 |
| 960 x 540 | Low | Night rain | Isometric | 215.57 | 4.511 | 5.606 |
| 960 x 540 | Low | Night rain | Chase | 81.22 | 12.066 | 15.387 |


The standard circuit benchmark also passed with three rivals and four traffic cars. Its measured throughput ranged from 87.06 to 217.45 FPS across its 12 configurations.

Repeat with `python scripts/benchmark_local.py --headless --frames 300` and `python scripts/benchmark.py --headless --frames 300`.

## 2026-12-21: Phase 6

- Added a native PyInstaller release builder with a checksummed ZIP, dependency notices and an isolated frozen release check.
- Added a Windows verification workflow for tests, offline wheel installation and executable packaging.
- Added a repeatable live demo using actual game screens and a route-following driver. Demo saves are temporary.
- Captured the menu, garage, chase view and local race from the running game at 1280 x 720 and 960 x 540 with SDL dummy video.
- Passed 75 tests and Ruff lint and formatting on Linux with Python 3.12.16 and Pygame CE 2.5.3.
- Built a Linux one-file executable and passed its isolated release check. Installed the wheel and dependency into a fresh environment using only local wheels and passed the same check from outside the source directory.
- The demo completed one real Time Trial lap in 34.083 simulated seconds. The check also verified settings persistence, editor navigation, local race and pause.
- Native Windows execution, audible output, keyboard rollover and representative laptop performance still require verification. The Windows workflow result must be checked separately.

### Phase 6 performance

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup frames and 300 uncapped update/draw frames per configuration. No vsync. These measurements do not establish laptop performance.

| Scenario | Resolution | Quality | FPS | Median ms | p95 ms |
| --- | --- | --- | ---: | ---: | ---: |
| Circuit chase | 1280 x 720 | Low | 133.82 | 7.342 | 8.235 |
| Local chase, day | 1280 x 720 | Low | 94.97 | 10.383 | 12.466 |
| Local chase, night rain | 1280 x 720 | Low | 89.11 | 10.864 | 13.043 |

The 12 circuit configurations ranged from 92.53 to 220.02 FPS. The 16 local configurations ranged from 67.01 to 361.17 FPS. Repeat with the benchmark commands above.


## 2026-12-21: post-release playtest and planning checkpoint

- Reviewed 97.64-second Windows Drift Challenge recording and baseline source at 42c751e19f2e72cc5ace6ee087f9a0da795deab7. User reports poor drift persistence, tyre sound, speed sensation, scenery authenticity and progression clarity. Sampled frames show high HUD speed with low-detail repeated roadside art and fixed chase presentation.
- Added Phases 7–13 and detailed implementation gates to the plan, an asset register and source references. Phases 0–6 are preserved; this is a documentation-only checkpoint, not completion of Phase 7 or any later gameplay change. The recording frame rate is not game FPS and audio quality remains subject to listening on target hardware.

## 2026-12-21: Phase 7

- Replaced direct heading rotation with a 120 Hz force-based axle model, progressive steering and rear handbrake recovery, automatic gearing and SI speed conversion.
- Added game-tuned FWD and RWD profiles for the existing garage IDs, wet and shoulder grip, optional stability control and bounded tyre forces.
- Added swept contacts, persistent body and mechanical damage, visible body marks and DNF handling. DNFs cannot write records or earn credits.
- Updated drift scoring to use slip angle, forward race direction, duration and clean transitions.
- Preserved existing saves and tracks. The settings reader accepts earlier files without the new stability setting.
- Passed 88 tests and Ruff lint and formatting on Linux. Tests cover handbrake release in both directions, FWD versus RWD, wet braking, reverse, collision sweeps, DNF, repeatability and half-step convergence.
- Built and installed the v0.7.0 wheel in a fresh Linux environment using local wheels. The installed release check passed outside the source directory.
- Generated deterministic traces, a comparison plot and a 30-second silent gameplay clip. The clip uses independent 60, 100 and 140 km/h entry speeds and a scripted controller. It includes post-release sliding at each entry speed.
- The owner's Windows keyboard feel playtest remains open. Phase 8 has not started.

### Phase 7 measurements

Linux x86-64, AMD EPYC 9V74 80-Core Processor, Python 3.12.16, Pygame CE 2.5.3. SDL dummy video and audio, 60 warmup and 300 uncapped update/draw frames per configuration, no vsync. These results do not establish Windows laptop performance.

| Scenario | Resolution | Quality | FPS | Median ms | p95 ms |
| --- | --- | --- | ---: | ---: | ---: |
| Circuit chase | 1280 x 720 | Low | 124.52 | 7.874 | 9.150 |
| Local chase, day | 1280 x 720 | Low | 111.66 | 8.904 | 9.424 |
| Local chase, night rain | 1280 x 720 | Low | 99.84 | 9.916 | 10.584 |

The 12 circuit configurations ranged from 84.15 to 196.11 FPS. The 16 local configurations ranged from 79.43 to 350.77 FPS. See [Phase 7 driving verification](docs/PHASE7_DRIVING_CHECK.md) for evidence and manual steps.


## 2026-12-21: Driving feedback and visual quality work

- Added persistent impact events so crash audio and effects can observe collisions across fixed simulation steps.
- Added bounded impact debris and camera shake, more visible front damage, distinct cabin silhouettes and a speed-responsive chase lens. Chase is now the default camera.
- Replaced speed-bucket engine tones with RPM-based firing bands and the white-noise tyre loop with a tonal friction loop.
- Native listening, driving feel and laptop performance still need verification. These changes do not complete the Phase 8–13 acceptance gates.

## 2026-12-21: Phase 8 visual and audio slice

- Added shared original body meshes for the chase, title and garage, fixed road wear, cached foliage, damped camera position, and a HUD route map and RPM bar.
- Added RPM-band audio crossfades, throttle load, slip-based tyre gain and surface ambience.
- Captured actual day, night rain and close chase frames in docs/visual. The before capture uses main at 913b284cf2c5f772a15e8937d07d3de58e21e75c.
- Native laptop performance, sound, course duration and the ModernGL comparison remain unverified. See docs/PHASE8_VISUAL_AUDIO.md. Phase 9 has not started.


## 2026-12-21: Phase 8 technical follow-up

- Added persistent camera FOV, close chase default, animated steering wheels, brake lamps, distant car geometry, engine family approximations, scrape, wind and distinct impact audio.
- Measured a scripted 64.442 second RWD saloon lap on Canal Ring. Captured actual day, rain, close and rear frames.
- Ran the optional ModernGL probe on Linux EGL llvmpipe. It measured 4.60 FPS against 32.57 FPS for the software scene with readback and SDL presentation. Kept software rendering.
- The final software benchmark at 720p measured 26.73 FPS high close and 24.26 FPS low close in the circuit scenario. The 60 FPS target remains unmet.
- Passed 93 Linux tests, Ruff and an isolated offline wheel release check. Native laptop audio, input and frame times remain unverified. Phase 9 has not started.

## 2026-12-22: Phase 9 core vehicle roster

- Added six original procedural vehicle bodies, distinct FWD and RWD profiles, engine audio families and a scrolling garage with three free starters.
- Added suspension upgrades and preserved earlier garage balances, active cars and upgrade levels when loading saves.
- Captured four garage angles and a driving frame per vehicle. Generated deterministic acceleration, braking and slip measurements in docs/roster/handling.json.
- Passed 99 Linux tests and Ruff lint and formatting. Rechecked the vehicle, garage, feedback and audio tests after the final lamp and engine-family changes.
- Measured the circuit benchmark on Linux x86-64, AMD EPYC 7763, Python 3.12.16 and Pygame CE 2.5.3 using SDL dummy video, 60 warmup frames and 300 uncapped frames. The measurement preceded the final lamp and audio adjustments. Full results are in docs/roster/benchmark-linux.json. The 60 FPS target was not met in this environment.
- Native Windows audio, subjective handling, visual identification without labels and laptop frame times remain unverified. Optional 9G was deferred. Phase 10 has not started.

## 2026-12-22: Phase 10 city circuits

- Added Karachi Seafront, Islamabad Margalla and Murree Hill Run. Lahore Canal Gardens retains the existing Canal Ring record ID and road layout.
- Added original bridges, waterfronts, landmarks, signs, planted verges, guardrails, pit areas and hillside scenery. Murree is a flat closed loop with visual hills.
- Prioritised the four city tracks in Play and retained Walled Bazaar and Ring Express with their record IDs.
- Added cached tree billboards, simplified render paths and indexed nearest-road queries with exact full-scan fallback. Physics and gate geometry remain on the original path.
- Passed 129 Linux tests and Ruff lint and formatting. Tests include full city circuit races with rivals, timed drift challenges, independent local races, time trials, barrier contacts, gate order and day/night rain rendering.
- Built and installed a wheel from local wheels in a fresh Linux environment. The installed release check passed with SDL dummy video and audio.
- Captured actual rendered day and night-rain frames in docs/cities. Native Windows interaction, audio and laptop performance remain unverified.

- Measured the four-city circuit on INTEL(R) XEON(R) PLATINUM 8573C using SDL dummy video. High day and Low night-rain results are in docs/cities/benchmark-linux.json. The 60 FPS target remains unmet.
- Ran the standard and local benchmarks with 300 frames per configuration. Reports are in docs/cities/benchmark-baseline-linux.json and benchmark-local-linux.json.

## 2026-12-22: Phase 11 career

- Added city career selection, drift practice, medal targets, circuit difficulty and itemised rewards.
- Persisted wallet, medals and run receipts together. Preserved existing garage saves.
- Ran four simulated time trials from a clean profile, bought the KE70 and verified the equipped car and wallet after restart.
- Calibrated time targets using stock Alto reference laps. Native Windows input, audio and laptop performance remain unverified.

## 2026-12-23: Phases 12–13 release candidate

- Re-fetched Phase 11 main at `01c55300401cab0993c03080b3969075838247da`. Implemented a Python-owned OpenGL renderer with original indexed 3D chassis/wheels, real scene geometry, wet highlights, bounded effects, context recreation and software fallback.
- Added the themed guided Studio starter, automatic checkpoints, validation highlighting, keyboard controls and draft recovery. Existing JSON, race rules, fixed-step physics, save IDs and career receipts remain compatible.
- Refined synthesized audio families and tyre tone; native physical audio has not been auditioned. Preserved existing vehicle dynamics except signed reverse wheel animation. Murree remains flat physics.
- 150 baseline tests and 155 candidate tests passed. After the release-check context cleanup, all 8 focused release and upgrade tests passed and Ruff lint/format passed.
- Fresh isolated offline Linux wheel installation, release check and Linux executable build verified. Native SDL offscreen OpenGL release check re-opened both resolutions using llvmpipe; hardware Windows build and laptop use remain unverified.
- Actual moving 22.67-second silent capture and six-car/four-city stills produced. Clean career script earned 1,400 CR, purchased the 900 CR KE70-inspired car, and retained 500 CR.
- Compared actual frames against the reference: the new renderer has genuine depth and closer camera but stylised angular bodywork, sparse facades, simple materials and approximate highlights are still materially below the requested reference. Performance on CPU OpenGL missed the targets; no claim of 60 FPS on physical hardware. Do not mark visual quality or phase acceptance complete.
- See [release candidate evidence](docs/PHASE12_13_RELEASE.md) for conditions, check output and remaining gaps.

## 23 December 2026 · Post-PR 25 road test

Started from e080952. Integrated six authored section drawings, offline indexed packs, asphalt normal maps, instanced vegetation, filtered daylight shadows and planar reflections. Revised chase damping, suspension, grip recovery, vehicle audio and the driving HUD. Captured a full time trial and separate city and Studio drives with synchronised PCM and input traces. The isolated career earned 1,400 CR and retained 500 CR after buying the KE70. Automated Studio creation, export, import and driving passed. Linux regression passed 165 tests, Ruff and offline wheel checks. The Windows wheel set still needs physical verification. The CPU GL result missed the frame-time goal and the art review remains open. See [captures and measured limitations](docs/ROAD_TEST.md).

## 2026-12-23: High-only release 0.9.0 candidate

- Re-fetched remote main at 380b4b9 (PR #26). Removed automatic SDL fallback,
  draw-exception fallback and the player-facing Low/Medium choices. Added hardware
  OpenGL core-context validation and graphics diagnostics.
- Kept PR #26 art and data bytes, decoupled paint/decal from packed-body geometry,
  cached scenes/targets and avoided unused SDL street surfaces.
- Versioned package manifest and clean revision stamp, isolated offline installer,
  separate package integrity and hardware graphics gates.
- Physical Windows hardware and user acceptance remain pending. No hardware
  performance claims follow from the isolated Linux checks. See
  docs/HIGH_ONLY_RELEASE.md for the build and check protocol.

## 2026-12-23 · 0.10.0 candidate from PR #26

Recovered the prior High-only changes and compared them with the actual 0.9.1 wheel. Preserved its Windows GLSL reserved-word fix. The earlier main branch permitted a renderer switch on startup or draw failure. The recovered wheel already disabled those switches. The owner's screenshot shows shader compilation failure. No adapter log establishes which renderer ran during an earlier low-detail session.

Rebaked original coachwork with curved sections, bonnet seams, deeper valances, recessed lamp trim and reversing lights. Added individual wheel travel, body response, interpolated render poses, gravel drag and speed-dependent steering. Updated the firing pulse, slip, debris and stereo rival synthesis. Moved old SDL artwork outside the distribution. Added clipped reflection batches, instanced lamps, cached skid buffers, shader-driven wheel spray, direct canvas upload and separate timing channels.

The main suite passed 182 tests with the opt-in GL lab run separately. Generated 96 wet/dry vehicle traces. Four isolated time trials earned 1,400 CR, bought the KE70 and reloaded 500 CR. A Studio route was edited, exported, imported and driven as a test and saved trial without a wallet change. Linux offscreen evidence and numbered limitations are recorded in docs/ROAD_TEST.md. No Windows performance, physical audio or presentation sign-off.
