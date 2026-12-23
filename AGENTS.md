# GULLYSHIFT development

Build an offline Python arcade racer for Windows. Follow the phase acceptance criteria in PROJECT_PLAN.md. Stop at the requested phase boundary.

## Implementation

- Python owns simulation, rendering, input and persistence. Keep simulation independent of screen layout.
- Use fixed simulation steps and deterministic seeds. Bound frame catch-up and effects.
- Keep bundled track data in data and bundled assets in assets. Track Studio saves validated JSON in the user data directory. Validate external data before use. Never execute imported data.
- Use Barlow Condensed throughout. Use the palette in design.py and original vector street and car art.
- Keep controls functional. Show errors when a file or device cannot be used.
- Avoid gradients, glass effects, glow, generic panels, eyebrow labels, promotional filler and em dashes. Use concise game labels.

## Verification

- Run `python -m pytest` and `python -m ruff check .`.
- Launch the game and inspect the menu, settings and driving at both supported sizes. SDL dummy is only for package metadata and simulation/UI contracts; it must not pass a graphics gate.
- Run `python scripts/benchmark.py --frames 300` for comparable measurements. Record hardware and conditions.
- For local racing changes, run `python scripts/benchmark_local.py --frames 300` and record weather and quality conditions.
- Update PROJECT_HISTORY.md and FILE_MAP.md with verified work. Never claim untested features or Windows builds have passed.
- Run the isolated release check after packaging. Capture screenshots from the running game only. Keep Windows runner results separate from headless Linux measurements.

## Phase 7 onwards

- Read docs/PAKISTAN_DRIVING_UPGRADE.md and the updated PROJECT_PLAN.md before implementation; the latest brief supersedes the original fictional roster and isometric-only visual direction. Retain single font, existing game identity and offline Python ownership.
- Treat driving quality, audio, car identity and native frame times as acceptance, not just unit tests. Preserve the existing release and migrate saves without resetting balances, unlocks, records or custom tracks. Each car and city checkpoint requires its own measured validation.
- Keep licensed asset/source register current. Use only verified, redistributable assets or original work; no ripped files. Do not treat educational use as blanket permission. Record only actual completed work in PROJECT_HISTORY.md; never publish private reference recordings.
- Follow the requested phase and its acceptance gate. Stop before the next phase. Do not claim implementation or hardware validation from a design document.

For changes to the authored vehicle sections or the aggregate map, rebuild with scripts/bake.py and update docs/ASSET_REGISTER.md. See docs/ROAD_TEST.md for the capture and timing workflows. Keep recorded simulation cadence separate from observed frame times.


## 0.10.0 High-only release (supersedes earlier fallback/Low instructions)

Normal startup and all gameplay or preview views must use hardware OpenGL 3.3 core.
High is the sole graphics profile; both resolution choices render natively. Never
catch a graphics failure by changing backend. Old software art utilities are
historical development tools only. Package checks, software GL labs and simulated
captures never prove Windows hardware or interactive acceptance. Stamp a clean git
revision before building either wheel or EXE. See docs/HIGH_ONLY_RELEASE.md.

Keep retired raster artwork under scripts/legacy, outside the runtime. Use scripts/Windows.ps1 for clean checkout builds. Include the filtered texture, shader state and dual-viewport checks in hardware verification.
