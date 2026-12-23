# Project plan

## Phase 0: Foundation

Deliver the Python package, local font and original art, title menu, settings, audio foundation and one drivable isometric street. Use fixed-step movement and basic road collisions.

Acceptance requires a clean install, working input and settings persistence, tests, rendered checks at 1280 x 720 and 960 x 540, and a measured benchmark with its conditions.

## Phase 1: Driving

Build a complete circuit flow with countdown, checkpoints, laps, drift scoring, combos, nitro and richer collisions. Add reverse, isometric and perspective cameras, rear view and local records.

Acceptance requires valid lap order, restart and finish flows, deterministic physics tests, working camera controls and a playable circuit.

## Phase 2: Garage

Add fictional cars with distinct handling, paint, wheels, decals and upgrades. Persist unlocks and choices through validated local saves. Award credits for circuit finishes and drift scores.

Acceptance requires changes to affect driving and survive restart. Each menu action must lead to a working screen.

## Phase 3: Race modes

Add two distinct tracks, navigating AI rivals, traffic, circuit races, drift challenges, time trials and records. Depend on the Phase 1 checkpoint and scoring systems.

Acceptance requires AI to steer, brake and recover, all three tracks to support ordered laps, and results and per-event records to derive from actual runs. Circuit Race uses three rivals and traffic, Drift Challenge uses a 90 second limit and traffic, and Time Trial uses one clear lap.

## Phase 4: Track Studio

Build grid editing, road and scenery placement, checkpoints, undo/redo, validation, save/load, safe import/export and immediate test driving. Use the existing track data model.

Acceptance requires a complete track created and driven without editing code. Validate road connections, junctions, checkpoints and imported images. Store portable tracks locally and make saved tracks available in Play and Records. Test drives must not alter progression or records.

## Phase 5: Local play and polish

Add two independent player inputs, split views as needed, pause/resume, audio polish, day/night/rain and bounded effects.

Acceptance requires both players to control their own cars on one keyboard, with independent results and no simulation during pause. Verify key rebinding, wet braking and grip, split-screen camera controls, sound levels and frame times in both resolutions.

## Phase 6: Release

Verify fresh Windows installation and offline executable startup. Test the mandatory High renderer, measure on a representative laptop, capture real screenshots and rehearse the classroom demo.

Acceptance requires recorded hardware, frame times, build results and a repeatable demo sequence.

The release builder, offline wheel check, native frozen check, screenshot capture and real driving demo are implemented. Windows runner verification and physical laptop testing are tracked in PROJECT_HISTORY.md.

## Risks and targets

Target 60 FPS at 1280 x 720 on an ordinary laptop. Measure actual performance before claiming the target. Software scaling and crowded scenes can increase frame time. Cache static art, clip drawing and cap particles. Track editing and shared-keyboard rollover need explicit validation. Keep the demo stable by completing each phase before the next.

## Post-release upgrade: phases 7–13

The 21 December owner playtest identifies quality gaps after Phase 6. Keep the completed baseline and all working modes. Phase 7 implementation and automated checks are complete. The owner keyboard playtest remains open. Phase 8 quality work and Phase 9 roster implementation have automated evidence, with native acceptance pending. See [Pakistan driving upgrade](docs/PAKISTAN_DRIVING_UPGRADE.md) for the evidence, detailed technical scope, source/license candidates, measurable acceptance gates and per-car checkpoints.

| Phase | Deliverable | Completion gate |
| --- | --- | --- |
| 7 | Force-based driving, progressive drift recovery, honest speed, collisions and damage | Deterministic input traces; handbrake release, FWD/RWD, crash and DNF tested |
| 8 | High-detail real gameplay slice, responsive chase camera, title/HUD and RPM/slip-driven audio | Actual before/after gameplay; native renderer/audio performance checked |
| 9A–9F, optional 9G | Individual Pakistan vehicle assets, tunes, sound, garage and save migration | Every car identifiable without label and independently drivable; three free starters |
| 10A–10D | Lahore, Karachi, Islamabad and Murree closed circuits | All modes supported per map; visually distinct native shots and measured frame times |
| 11 | Credits, career, itemised results and AI/race polish | Clean profile earns, buys, resumes; no duplicate rewards or DNF/test-drive exploits |
| 12 | Track Studio guided workflow and local feature integration | New track built, validated, tested, saved and raced without editing code |
| 13 | Native Windows QA, offline ZIP and class demo | Real laptop performance, audio, input and regression evidence; report limitations |

Implement one phase/checkpoint per tested PR unless the owner explicitly requests a coordinated run (as for this Phase 12–13 candidate). Preserve current working release, records and custom tracks. Do not mark upcoming phases complete until actual tests and human playtest gates are met. Maintain the original design constraints and licence register. No full open world, no mandatory heavy game engine, no fake gameplay screenshots.

Phase 9 implements the six core vehicle checkpoints. See [roster evidence](docs/PHASE9_ROSTER.md) for measured handling and remaining human checks. Optional 9G is deferred.

Phase 10 implements four closed city circuits with distinct scenery and route layouts. Murree uses a flat physics surface with visual hills. See [city verification](docs/PHASE10_CITIES.md) for automated checks and native acceptance limits. Phase 11 adds local career medals, atomic reward receipts, a city event selector and circuit difficulty. See [career verification](docs/PHASE11_CAREER.md). Phase 12 guided Studio functionality is implemented and regression checked. Human 60–90 second workflow timing remains open. Phase 13 candidate includes packaging and real native offscreen evidence; the reference-level visual target, physical GPU performance, Windows executable and laptop acceptance remain open. See [release candidate verification](docs/PHASE12_13_RELEASE.md). Neither phase is signed off as complete.

## After PR 25

The [road test](docs/ROAD_TEST.md) records the integrated body packs, materials, lighting, camera, sound, Studio, offline wheel installation and measured frame times. Acceptance remains open. The new scenes still need better vehicle and building detail, less repetitive foliage and improved rendering cost. Retain 60 FPS with p95 at most 20 ms at 720p and 30 FPS split-screen. Validate on Windows hardware with physical audio and input, including timed Studio use.


## High-only release 0.9.0 (owner requested coordinated fix)

Supersedes earlier Low/Medium, automatic renderer selection and fallback requirements.
Each normal launch uses hardware-backed ModernGL 3.3 core, the PR #26 packed bodies
and native-resolution High passes. Package integrity, isolated GL, hardware smoke
and ten-minute interactive acceptance are distinct gates. Target remains 60 FPS at
720p with p95 at most 20 ms, and 30 FPS split-screen. Do not sign off Windows
acceptance until both actual launch methods are tested. See docs/HIGH_ONLY_RELEASE.md.

## 0.10.0 racing refinement gates

1. Require a hardware 3.3 core context across the source, installed wheel and frozen build. Verify shader compilation, all asset hashes, both native sizes, focus and resize. Reject every fallback. A CPU lab covers only offscreen correctness.
2. Compare six body drawings at matching angles and every circuit under matching daylight and wet lighting. Check a clean and modified build in motion. Obtain independent recognition feedback. Retain the private reference outside the repository.
3. Check slip recovery, reverse, wheel rates, wet grip, impacts, DNF and restart at 120 Hz. Confirm earned balances and preserved upgrades after a restart. Test physical keyboard rollover and stereo playback.
4. On Windows run the hardware gate, review matched frames and drive at least 600 seconds without recording. Check single-player 720p 60 FPS with p95 at most 20 ms and 30 FPS split-screen. Record optional 1080p separately. Review timings and real sound before presentation sign-off.

Gates 1 through 4 still require the actual target laptop. See docs/ROAD_TEST.md for the available lab measurements.
