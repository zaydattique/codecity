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
- Launch the game and inspect the menu, settings and driving at both supported sizes. SDL dummy output is useful for automated checks. Record its limitations.
- Run `python scripts/benchmark.py --headless --frames 300` for comparable measurements. Record hardware and conditions.
- For local racing changes, run `python scripts/benchmark_local.py --headless --frames 300` and record weather and quality conditions.
- Update PROJECT_HISTORY.md and FILE_MAP.md with verified work. Never claim untested features or Windows builds have passed.
- Run the isolated release check after packaging. Capture screenshots from the running game only. Keep Windows runner results separate from headless Linux measurements.
