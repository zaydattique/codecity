# Phase 11 career and race verification

## Career

Career opens city events for Lahore, Karachi, Islamabad and Murree. Drift Practice uses Ring Express. Select a city and event with Tab, arrows and Enter. Play also exposes every built-in and saved track. In Play, use the bracket keys or click the difficulty control for Casual, Street or Expert circuit rivals. Difficulty changes target pace while retaining the same vehicle physics.

Circuit finishes pay 200 CR plus 100, 70, 40 or 0 CR for position and 50 CR for a clean run. Drift pays 100 CR plus 100, 200 or 300 CR at 100, 500 or 1,200 banked points. Time Trial pays 100 CR plus 0, 100 or 200 CR for Bronze, Silver or Gold. Gold targets are in data/career.json. Silver is within 125% of the Gold time. A first medal in each track and mode adds 150 CR. A fourth-place finish earns Bronze. Drift scores below 100 earn no medal or credits.

The wallet, best medals and per-run receipts are stored together in garage.json using an atomic replacement. A repeated receipt ID cannot pay twice. Existing wallets and builds load without resetting them. Test drives, demo runs, custom tracks, DNFs and local races do not pay. Results show the reward components and wallet. Local records remain on the machine. No online leaderboard, ghost recording or repair charges are included.

## Calibration

Gold targets were set at approximately 95% of a stock Alto time trial driven by the deterministic route follower at a target pace of 140 game units per second. Reference times in seconds were Canal Ring 69.76, Walled Bazaar 66.17, Ring Express 59.26, Karachi 58.18, Islamabad 66.08 and Murree 91.90. These are simulated reference runs, not human lap times.

## Verification

Run `python scripts/verify_career.py` for an isolated clean profile, four real time trials, a KE70 purchase and a reload. Add `--capture-dir PATH` for actual result screens. The script drives the same physics and game update loop used during play. It does not modify the user's save.

Run `python -m pytest` and `python -m ruff check .` for regression checks. Native Windows input, audio and laptop frame times require a physical playtest. Automated SDL dummy checks cannot establish those results.

The [recorded playthrough](career/phase11-career.mp4) shows the final seconds of the Murree time trial, its itemised result and the KE70 purchase. It was rendered from the real game using SDL dummy video. The clip has no audio. To reproduce it with ffmpeg installed, run `python scripts/verify_career.py --record PATH.mp4`.

The Linux [circuit benchmark](career/benchmark-circuit-linux.json) and [local benchmark](career/benchmark-local-linux.json) used an Intel Xeon Platinum 8573C, Python 3.12.16, Pygame CE 2.5.3 and SDL dummy video. Each configuration used 60 warmup and 300 uncapped frames. Other test and benchmark processes were running concurrently, so these figures include contention. They do not establish laptop performance or a 60 FPS guarantee.
