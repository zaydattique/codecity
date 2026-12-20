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
