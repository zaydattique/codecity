# Phase 8 visual and audio slice

The software chase renderer remains the playable backend. The title and garage now use the same original vehicle geometry as the chase view. Road wear and foliage are deterministic and cached. The camera follows a damped position and yaw. The HUD includes an RPM bar and a track map.

Engine loops crossfade between RPM bands with smoothed throttle load. Tyre gain follows slip and fades on recovery. Rain, grass and impact channels are bounded. These are synthetic approximations and require listening on the target laptop.

## Captures

These are actual game frames at a scripted position and 100 km/h. The before frame comes from main at 913b284cf2c5f772a15e8937d07d3de58e21e75c. The after frames use the same track position and speed.

- [Before, day](visual/before-day.png)
- [After, day](visual/after-day.png)
- [After, night and rain](visual/after-rain.png)
- [After, close chase](visual/after-close.png)

Reproduce with `python scripts/capture_slice.py docs/visual/after-day.png`. Add `--night --rain` or `--close` for the other views.

## Acceptance remaining

The software renderer was tested on Linux with SDL dummy devices. Native Windows laptop frame times, listening, keyboard feel and the 60–90 second course duration remain unverified. A ModernGL renderer comparison and target-laptop compatibility probe have not been completed. Do not treat the screenshots as proof of native performance or audio quality. Phase 9 remains paused.
