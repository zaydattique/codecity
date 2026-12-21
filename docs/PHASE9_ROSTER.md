# Phase 9 vehicle roster

The six original procedural bodies are stylised interpretations of the reference models. They use no manufacturer logos, CAD files, photographs, recordings or downloaded meshes. Handling values are tuned for closed-course play and are not measured vehicle specifications. Names identify design references and imply no endorsement.

| Checkpoint | Reference | Profile ID | Drive | Price |
| --- | --- | --- | --- | ---: |
| 9A | Suzuki Alto 660 | alto | FWD | Free |
| 9B | Suzuki Wagon R | wagon | FWD | Free |
| 9C | Suzuki Cultus | badal | FWD | Free |
| 9D | Toyota Corolla KE70 | raat | RWD | 900 CR |
| 9E | Toyota Mark II X100 | mark_ii | RWD | 2,000 CR |
| 9F | Toyota Mark X | safar | RWD | 3,500 CR |

Each body has its own proportions, cabin and lamp treatment. Garage, chase and isometric views share the body geometry. Paint, rims, decals and four upgrade categories persist locally. Earlier profile IDs remain valid and retain their credits, finishes, active car and upgrades. The three free cars are added when an older profile is loaded. The optional 9G car is outside this checkpoint.

## Reference sources

Manufacturer pages provide visual and factual reference only. No imagery is bundled.

- [Alto specification sheet](https://suzukipakistan.com/api/media/file/Alto%20Specification%20Sheet.pdf)
- [Wagon R brochure](https://suzukipakistan.com/media/Brochure%20Automobile/WagonR%20Brochure%20Oct%202023.pdf)
- [Cultus brochure](https://suzukipakistan.com/api/media/file/Cultus%20Brochure%20Updated%2027.06.2025.pdf)
- [Corolla fourth generation, KE70](https://www.toyota-global.com/company/history_of_toyota/75years/vehicle_lineage/car/id60003543/index.html)
- [Mark II eighth generation, X100](https://www.toyota-global.com/company/history_of_toyota/75years/vehicle_lineage/car/id60013052/index.html)
- [Mark X launch](https://global.toyota/en/detail/1450340)

## Verification

The images in [roster](roster/) contain four live garage views and a real driving frame for each car. Regenerate with `python scripts/capture_roster.py docs/roster`. The sheet layout is for review and is not a game screen. The capture uses SDL dummy video and a fixed driving position.

Run `python scripts/measure_roster.py --output docs/roster/handling.json` for stock-car straight acceleration, braking and a shared steering input at 120 Hz on dry asphalt with stability assistance off. The values describe the simulation. They are not real vehicle performance claims.

Use Garage, select a car, and press Enter to equip or purchase it. Tab changes focus, arrows change the selection, Q and E rotate the preview. Select Upgrades to install engine, tyre, brake and suspension levels with earned credits. The automated suite checks profile migration, purchase, tuning and rendered variants. Recognition without labels, physical audio and subjective driving feel still require a human playtest.
