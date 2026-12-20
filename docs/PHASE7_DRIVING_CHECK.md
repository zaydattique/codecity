# Phase 7 driving verification

## Model

One world unit represents 0.1 m. Speed is the magnitude of world velocity multiplied by 0.36 for km/h. The 120 Hz simulation integrates body-frame longitudinal and lateral forces, yaw torque, steering rate and axle loads. Each vehicle has its own mass, inertia, wheelbase, drive axle, torque and gearing. These are game-tuned values for the existing garage IDs.

Tyre forces saturate smoothly. A handbrake pulse loads the rear lock state, which decays over 0.55 seconds after release. Counter-steering and throttle affect recovery. The optional Settings → Stability control applies a bounded corrective yaw moment. AI uses the same control and force model. Wet roads and the narrow grass shoulder reduce grip.

Collision sweeps cover the road boundary, scenery and moving cars. Normal and tangential impulses produce persistent body, tyre, steering and engine damage for the run. Severe impacts total the car. A DNF cannot save a record or earn a circuit reward. Restart creates a fresh car. Existing garage, record and track files retain their formats.

## Evidence

- [Comparison plot](physics/comparison.svg) compares the previous model with the new model using the same 6-second input schedule.
- [Baseline](physics/baseline.csv) and [new trace](physics/after.csv) contain 30 Hz samples from 120 Hz simulation. Baseline speed uses the new SI conversion for comparison. The old HUD used a different multiplier. The baseline rear-grip series is the old damping-rate ratio, a proxy rather than a measured tyre-force fraction.
- [Scenario traces](physics/traces.csv) cover acceleration, braking, circle, left and right steering and handbrake release for all three existing vehicles in dry and wet conditions.
- [Driving clip](physics/phase7-driving.mp4) is 30 seconds of actual game rendering at 960 x 540. It contains independent 10-second scripted starts at 60, 100 and 140 km/h, in that order. The route controller slows for bends. The speed is not held constant. No audio was recorded. [Segment measurements](physics/phase7-driving.json) show the observed ranges.
- These are deterministic scripted runs on SDL dummy video, with stability control enabled for the route-following controller. They cannot establish keyboard feel or audible quality.

Regenerate the trace and plot from the repository root with `python scripts/physics_trace.py`. The baseline file is preserved as evidence from the Phase 6 model. To regenerate the clip, install ffmpeg with libx264 and run `python scripts/record_physics.py`.

## Windows keyboard playtest

1. Run the game and select Settings → Stability → Off. Use Play → Time Trial and choose a track.
2. Accelerate with W, steer with A / D and tap Space briefly in a bend. Release Space, counter-steer and vary W. Check that the slide eases out rather than snapping straight.
3. Repeat near 60 and 100 km/h. Use a faster straight for the high-speed check. Try the same inputs with Stability On and compare.
4. Scrape a barrier at a shallow angle, then restart and make a direct impact. Check visible marks, body condition, DNF, no reward and a clean restart.
5. Try the current Raat, Badal and Safar builds. Check acceleration, braking and power-on cornering. Test wet and dry settings.

Record the Windows laptop model, graphics quality, observed feel and any problems. The subjective keyboard playtest remains open until the owner completes it. Phase 8 remains paused.
