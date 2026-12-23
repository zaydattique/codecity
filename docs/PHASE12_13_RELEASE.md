# PR 25 baseline for Phases 12 and 13

For the subsequent implementation, captures, audible gameplay export and new measurements see the [road test](ROAD_TEST.md). The figures and limitations below describe the earlier build at e080952.

**Acceptance: open.** This is a tested incremental candidate, not a claim of reference-level production quality. All captures are from the actual game; no private comparison material is distributed.

## Implementation

- Shared fixed-step race simulation with OpenGL 3.3 scene rendering and the existing software fallback. Indexed batches, cached road/city geometry and shared generated noise/PNG textures; bounded dynamic effects and mesh caches. Real wheel rotation and steering, body motion, projected shadows, weather/lighting and damage appearance. HUD is a Pygame surface composited on GPU, not a second simulation. GPU readbacks are explicit capture only.
- Six original, unbranded bodies use distinct dimensions, proportions and lamp treatments; approximate geometry is not manufacturer CAD. Garage, game and title use the same OpenGL pipeline. The legacy fallback has its own existing artwork. The new cars are not guaranteed recognisable without labels.
- Four closed city themes use existing separately authored courses. Murree has flat physics and visual hills. Bazaar, Ring Express and old studio documents are preserved.
- Studio v2 adds optional theme, starter circuit, automatic checkpoints, validation segment highlights, autosave recovery and keyboard tool selection; old v1 files remain readable. Test drives use the same simulation and do not mint credits. F2 starter, F3 theme, F4 checkpoints, F6 validate, F5 test. Ctrl+S save; Ctrl+O reopen.
- Synthesis remains an approximation, not recordings of the named engines. Revised tonal squeal and cylinder-family engine sound require physical listening. Existing force-based tyre, collision and reward rules retained. Signed wheel rotation corrected in reverse.

## Evidence

- Baseline 150 tests passed; candidate 155 passed. Focused tests after release-check context cleanup: 8 passed. Ruff lint and format passed.
- Isolated Linux offline wheel installation and release check; Linux PyInstaller executable and ZIP build. The native OpenGL release check after context cleanup passed at both logical resolutions on llvmpipe. No physical Windows executable was run here.
- Actual native offscreen capture: 960 x 540, 24 FPS encoded simulation time, 22.67 seconds, no audio and no implication of real-time capture throughput. Matched software and OpenGL Lahore, Karachi rain, Islamabad, Murree, four-angle six-car garage captures, drift, prepared scrape and major DNF, split screen and Studio. Drift trace showed 49 sliding frames of 100 and persisted after handbrake release. Prepared collision trace: scrape 98.61% condition; major impact 0%, DNF.
- Isolated clean-profile career run: four time trial finishes at 350 CR each, wallet 1,400 CR; 900 CR KE70 purchase, 500 CR left and active car persisted. Simulated controller inputs, not human lap results.
- No physical ten-minute soak or measured human Studio build time in this environment.

## Matched uncapped frame-time comparison

AMD EPYC 7763, Linux offscreen SDL, Python 3.12.16, Pygame CE 2.5.3, LLVM 19.1.7 llvmpipe (CPU OpenGL). 60 warmup + 300 measured frames per row, real update + draw including swap, no capture; shared host was also running checks. Same Lahore route, driver, vehicle, conditions and resolution per pair. Do not extrapolate to hardware GPUs.

| Scenario | SDL FPS | SDL p95 ms | OpenGL FPS | OpenGL p95 ms |
|---|---:|---:|---:|---:|
| 720p High day circuit | 34.22 | 49.667 | 22.19 | 67.333 |
| 720p Low night rain circuit | 41.40 | 36.074 | 13.64 | 153.631 |
| 540p Low night rain local | 23.04 | 55.707 | 14.44 | 125.597 |

The initial separate GL research probe at 30 frames measured 22.89 FPS p95 61.673 ms versus 57.08 FPS p95 18.656 ms software; not feature-equivalent. Matched real slice profiles show draw time dominates (High day medians 23.268 ms SDL vs 40.283 ms CPU GL, update about 1.6–1.7 ms). CPU GL is automatically rejected in default selection. The 60 FPS / 20 ms p95 target and 30 FPS local target are not verified; do not lower these requirements. Legacy software remains functional; hardware GPU profiling is required.

All four original benchmark scripts completed with 300 frames per configuration (SDL dummy, no physical GPU). Software circuit 28.01–67.56 FPS, local 27.67–118.81 FPS (scenario dependent), city 32.52–53.70 FPS; Studio editor 172.35 / 290.99 FPS and test drive 51.39 / 65.62 FPS at 540p / 720p respectively. These synthetic host results are not guaranteed laptop frame rates; inspect each report for conditions. The final corrected wheel was rebuilt and reinstalled using only local wheels, then its installed offscreen release check passed on llvmpipe at both resolutions.

## Direct visual review

Real 3D geometry and shadows, consistent close camera, distinct rooflines, texture grain, road markings, depth haze and moving scenery improved over the software renderer. The sample comparison still has much more detailed curved vehicle body panels, glass/interiors, full urban facade texture, spatial lighting and wet surface reflection. This candidate has stylised low-poly facades/vegetation, hard edges, simple lighting, approximate wet highlights rather than rendered scene reflections, no fully detailed interior, and lacks the visual fidelity requested. Driving footage is not proof of class-level polish. No claim that a single car is exact or that reference quality was reached. Existing physics is retained rather than claiming untested new force behaviour. A hardware laptop check alone cannot resolve the remaining art/scene fidelity gap.

## Owner laptop checks

- Physical Windows 64-bit Python 3.12 and native executable build, hardware adapter detection, 720p/540p single and split-screen, window resizing and fallback; compare frame times and run a ten-minute representative soak.
- Real keyboard drift feel, reverse/camera, damage and restart, pause/resume, sound transitions and sound output, keyboard rollover.
- Build and race a new Studio circuit without code in 60–90 seconds, inspect recovered draft, import/export.
- Verify offline executable launch from a clean Windows profile, current save migration, and class demo.

Reproduce with `scripts/verify_upgrade.py --measure PATH --frames 300`, `--capture DIRECTORY`, `scripts/verify_career.py`, standard benchmarks and `python -m gullyshift --release-check PATH`. Actual JSON in `release-qa/`; separate evidence bundle contains captures and logs.
