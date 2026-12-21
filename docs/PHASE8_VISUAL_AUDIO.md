# Phase 8 visual and audio slice

The software chase renderer remains the playable backend. The title and garage now use the same original vehicle geometry as the chase view. Road wear and foliage are deterministic and cached. The camera follows a damped position and yaw. The HUD includes an RPM bar and a track map.

Engine loops crossfade between RPM bands with smoothed throttle load. Tyre gain follows slip and fades on recovery. Rain, grass and impact channels are bounded. These are synthetic approximations and require listening on the target laptop.

## Captures

These are actual game frames at a scripted position and 100 km/h. The before frame comes from main at 913b284cf2c5f772a15e8937d07d3de58e21e75c. The after frames use the same track position and speed.

- [Before, day](visual/before-day.png)
- [After, day](visual/after-day.png)
- [After, night and rain](visual/after-rain.png)
- [After, close chase](visual/after-close.png)
- [After, rear view](visual/after-rear.png)

Reproduce with `python scripts/capture_slice.py docs/visual/after-day.png`. Add `--night --rain` or `--close` for the other views.

## Technical checks

The default camera is close chase. Camera cycling switches between close and far chase. Settings → Camera FOV offers Narrow, Normal and Wide and persists the selection. The isometric view remains available to the rendering and benchmark tools.

The representative RWD saloon geometry completed one dry solo Canal Ring lap in 64.442 seconds with a scripted stability-assisted driver. This is a 475.87 m course and the result is not a human lap time. See [course timing](visual/course-timing.json). Run `python scripts/measure_course.py` to repeat.

The optional [ModernGL probe](../scripts/benchmark_gl.py) renders textured depth-tested geometry and includes framebuffer readback and SDL presentation. Install `requirements-gl-probe.txt` to run it. On this Linux environment the default context failed because no display was available. EGL ran on llvmpipe OpenGL 4.5 at 4.60 FPS versus 32.57 FPS for the software scene. The prototype is not feature-equivalent to the game. See [probe results](visual/gl-probe-linux.json). The game retains the software renderer and works without GL.

[Software benchmark](visual/software-benchmark-linux.json) records 300 frames per configuration with 60 warmup frames, SDL dummy output and a circuit with rivals and traffic. The 720p high close view measured 26.73 FPS, p95 61.317 ms. Low close measured 24.26 FPS, p95 100.792 ms. The 60 FPS target was not met in this environment.

## Acceptance remaining

Native Windows laptop frame times, listening, keyboard feel and target-laptop GL compatibility remain unverified. The Linux measurements cannot establish native performance. The 60 FPS target needs further profiling and optimization on representative hardware. Phase 9 remains paused.
