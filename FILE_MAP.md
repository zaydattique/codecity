# File map

## Project files

- AGENTS.md contains development and verification rules.
- README.md covers installation, controls and current capabilities.
- PROJECT_PLAN.md defines completed baseline and upcoming phase acceptance criteria.
- docs/PAKISTAN_DRIVING_UPGRADE.md records the owner playtest findings and planned Phases 7–13, including individual car/track checkpoints.
- docs/ASSET_REGISTER.md tracks external code and asset provenance; candidates are not bundled until verified.
- PROJECT_HISTORY.md records completed work and measurements.
- FILE_MAP.md describes the project files.
- pyproject.toml defines the package, dependencies and tool configuration.
- requirements-dev.txt pins test and lint tools.
- requirements-build.txt adds the Windows packaging tool.
- .gitignore excludes local settings, caches and build outputs.
- .github/workflows/windows-release.yml verifies the Windows wheel and executable and uploads the release ZIP.
- docs/screenshots/menu.png, garage.png, chase.png and local-race.png are real release-check captures.

## Resources

- assets/barlow-bold.b85 contains the compressed, Base85-encoded Barlow Condensed Bold font.
- assets/OFL.txt contains the font license.
- data/cars.json defines the six vehicle handling specifications and unlock costs.
- data/canal_ring.json defines the Canal Ring circuit.
- data/walled_bazaar.json defines the narrower Walled Bazaar circuit.
- data/ring_express.json defines the wider Ring Express circuit.

## Python package

- src/gullyshift/__init__.py identifies the package.
- src/gullyshift/__main__.py starts the game with the module command.
- src/gullyshift/app.py owns the loop, screens, input routing and fixed-step accumulator.
- src/gullyshift/audio.py synthesizes local sound effects.
- src/gullyshift/config.py validates and persists settings.
- src/gullyshift/design.py defines shared colors and display sizes.
- src/gullyshift/controls.py validates and remaps independent keyboard bindings.
- src/gullyshift/demo.py runs the isolated, route-following classroom demonstration.
- src/gullyshift/release_check.py exercises the installed or frozen game and writes a report and optional captures.
- src/gullyshift/local.py manages two-player race clocks, contacts and results.
- src/gullyshift/weather.py draws bounded rain and night lighting.
- src/gullyshift/vehicle.py defines SI vehicle parameters, damage and shared body marks.
- docs/PHASE7_DRIVING_CHECK.md explains the model, evidence and Windows playtest.
- docs/physics/ contains the baseline and new traces, comparison plot and generated driving clip.
- docs/ASSET_REGISTER.md records asset rights and research candidates.
- docs/PAKISTAN_DRIVING_UPGRADE.md defines the upgrade scope and checkpoints.
- src/gullyshift/effects.py manages bounded tyre marks, smoke and impact shake.
- src/gullyshift/events_ui.py draws mode and track selection and event records.
- src/gullyshift/studio_data.py validates, compiles and stores portable tracks and PNG scenery.
- src/gullyshift/studio_art.py supplies shared world-space scenery and image sprites.
- src/gullyshift/studio_ui.py implements the grid editor, history, dialogs and tools.
- src/gullyshift/session.py manages race modes, AI driving, traffic, contacts and position.
- src/gullyshift/garage.py owns car specifications, tuning, purchases and profile validation.
- src/gullyshift/garage_ui.py implements the garage controls and live preview.
- scripts/legacy/illustration.py archives the historical title art.
- scripts/legacy/perspective.py is limited to the historical probe.
- src/gullyshift/physics.py simulates the car and road collisions.
- src/gullyshift/race.py manages checkpoint order, timing and drift chains.
- src/gullyshift/records.py validates and saves personal bests.
- src/gullyshift/render.py supplies track geometry inputs and spring tracking.
- src/gullyshift/resources.py locates bundled resources and loads the font.
- src/gullyshift/track.py loads and queries road geometry.

## Tools and tests

- scripts/benchmark.py measures the game update and draw path.
- scripts/benchmark_local.py measures split-screen performance across weather and resolution settings.
- scripts/benchmark_studio.py measures the editor and custom test-drive rendering.
- scripts/physics_trace.py generates deterministic CSV traces and the comparison plot.
- scripts/record_physics.py records the real driving checkpoint clip with ffmpeg.
- scripts/build_windows.py builds the Windows executable with PyInstaller.
- scripts/freeze.py builds a native executable, optionally verifies it and creates a checksummed ZIP.
- scripts/RELEASE.txt supplies instructions bundled with the release ZIP.
- scripts/THIRD_PARTY.txt lists bundled dependency licenses and source locations.
- scripts/launch.py is the executable entry point.
- tests/conftest.py configures SDL dummy devices for tests.
- tests/test_config.py checks validation and persistence.
- tests/test_game.py checks menu, input, resizing, pause and restart.
- tests/test_physics.py checks movement, collisions, drift and repeatability.
- tests/test_race.py verifies race progression, reverse, nitro, drift scoring and records.
- tests/test_garage.py checks purchases, persistence, tuning, recovery and appearance rendering.
- tests/test_local.py verifies independent races, bindings, weather and pause.
- tests/test_vehicle.py verifies force dynamics, damage, DNF and surface behaviour.
- tests/test_release.py verifies the real release check, error reporting and demo isolation.
- tests/test_studio.py verifies editing, validation, persistence, rendering and actual test drives.
- tests/test_sessions.py checks track geometry, autonomous races, mode rules, records and navigation.

- `tests/test_feedback.py` verifies persistent damage and bounded impact feedback.
- `scripts/legacy/car_mesh.py` supplies historic probe and regression fixtures.
- `scripts/capture_slice.py` captures a deterministic in-game frame.
- `docs/visual/` contains actual before and after gameplay frames.
- `docs/PHASE8_VISUAL_AUDIO.md` records the slice and outstanding acceptance checks.
- `scripts/benchmark_gl.py` compares an optional textured GL prototype with software rendering.
- `requirements-gl-probe.txt` pins optional research dependencies.
- `scripts/measure_course.py` measures a simulated practice lap.
- `tests/test_visual_audio.py` checks FOV persistence, mesh caching and audio events.

## Phase 9

- src/gullyshift/body_styles.py defines original body proportions and lamp styles.
- docs/PHASE9_ROSTER.md records reference sources, controls and verification limits.
- docs/roster/ contains four-angle vehicle sheets, driving frames, measured handling and Linux benchmark JSON.
- scripts/capture_roster.py captures the live garage and driving views.
- scripts/measure_roster.py measures identical fixed-step inputs across the roster.

## Phase 10

- data/karachi_seafront.json, data/islamabad_margalla.json and data/murree_hill.json define the new closed circuits.
- src/gullyshift/city_scene.py builds original landmarks, signs, water, terrain and roadside furniture.
- docs/PHASE10_CITIES.md records circuit features, reference sources and verification.
- docs/cities/ contains real day and night-rain gameplay frames and the Linux benchmark reports.
- scripts/capture_cities.py captures the four circuits.
- scripts/benchmark_cities.py measures each circuit with rivals and traffic.
- tests/test_cities.py checks scene geometry, barriers, modes, rendering and complete circuit races.

## Phase 11

- src/gullyshift/career.py calculates medals and validates idempotent reward receipts.
- src/gullyshift/career_ui.py provides city and event selection.
- data/career.json contains built-in time trial Gold targets.
- scripts/verify_career.py exercises real time trials, purchase and restart.
- tests/test_career.py checks payouts, isolation, persistence and difficulty.
- docs/PHASE11_CAREER.md records economy rules and verification limits.
- docs/career/phase11-career.mp4 records the real final time trial, reward and purchase flow.
- docs/career/benchmark-*-linux.json records headless circuit and local frame times.

## Phases 12–13 candidate

- `src/gullyshift/gl_renderer.py`: OpenGL 3.3 indexed scene/vehicle meshes, procedural materials, HUD compositor, shadows, rain, cache and explicit capture.
- `src/gullyshift/vehicle_geometry.py`: original six dimension-based body forms and separate wheels.
- `src/gullyshift/app.py`: mandatory High OpenGL window/context lifecycle.
- `src/gullyshift/studio_data.py` and `studio_ui.py`: v2 optional theme, v1 compatibility, guided starter, draft recovery and segment validation.
- `scripts/verify_upgrade.py`: matched uncapped render/update benchmarks and real native moving capture.
- `tests/test_upgrade.py`: mesh integrity, signed wheel rotation, theme validation, draft recovery and invalid segment checks.
- `docs/PHASE12_13_RELEASE.md` and `docs/release-qa/`: actual implementation and QA evidence; large captures are delivered separately, not checked into source.

## Post-PR 25 rendering and verification

- src/gullyshift/coachwork.py and vehicle_geometry.py define the six body sections and trim. meshpack.py reads the baked assets/body-*.gsm files. scripts/bake.py rebuilds the bodies and assets/aggregate.rgba.
- src/gullyshift/avenue.py places street architecture and vegetation. materials.py contains the road map generator, light, shadow, mirror and presentation shaders. gl_renderer.py owns the buffers and render passes. scripts/lettering.py builds assets/directions.png.
- src/gullyshift/audio.py feeds both SDL and the capture stream. scripts/film.py records simulated time and driver traces. scripts/proof.py captures the actual game and exercises Studio. scripts/verify_career.py checks wallet persistence and captures both sides of a purchase.
- scripts/offline_windows.py and scripts/Install-and-run.ps1 package and launch a local wheel set. scripts/laptop.py measures four live driving scenarios. tests/test_materials.py covers rendering data, driving and sound.
- docs/ROAD_TEST.md and docs/road-test/ contain the post-PR 25 measurements and images.


## High-only release

- src/gullyshift/diagnostics.py: core/hardware validation, resource hashes, build SHA, log and error dialog.
- src/gullyshift/render.py: SceneStreet geometry inputs avoid unused SDL scenery.
- data/asset-manifest.json: asset hashes; scripts/stamp_build.py stamps a clean revision.
- src/gullyshift/release_check.py: package-only gate and native hardware smoke gate.
- tests/test_gl_lab.py: opt-in isolated GL test, not hardware evidence.
- docs/HIGH_ONLY_RELEASE.md: build and physical laptop protocol.

## 0.10.0

- scripts/Windows.ps1 provisions source or build dependencies in an isolated Windows environment.
- scripts/capture_roster.py reads composed High frames from the active Garage and race.
- scripts/legacy/ is excluded from game packages. tests/test_refinement.py covers steering, wheel poses, mirror clipping and stereo positioning.
- .gitattributes protects hashed data and art from checkout newline conversion.
