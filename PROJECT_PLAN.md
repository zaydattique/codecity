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

Verify fresh Windows installation and offline executable startup. Test low graphics mode, measure on a representative laptop, capture real screenshots and rehearse the classroom demo.

Acceptance requires recorded hardware, frame times, build results and a repeatable demo sequence.

The release builder, offline wheel check, native frozen check, screenshot capture and real driving demo are implemented. Windows runner verification and physical laptop testing are tracked in PROJECT_HISTORY.md.

## Risks and targets

Target 60 FPS at 1280 x 720 on an ordinary laptop. Measure actual performance before claiming the target. Software scaling and crowded scenes can increase frame time. Cache static art, clip drawing and cap particles. Track editing and shared-keyboard rollover need explicit validation. Keep the demo stable by completing each phase before the next.
