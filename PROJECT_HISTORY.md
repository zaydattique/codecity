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
