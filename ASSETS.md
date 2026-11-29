# Assets and libraries in the web app

## Made by our team during the hackathon
| File(s) | Notes |
|---|---|
| `web/assets/ev1.glb` | EV1 car model, made by our team for this project. |
| `web/index.html`, `web/view3d.js`, `web/presentation*`, `web/style/` | 3D race viewer and presentation page, written by our team during the hackathon. |
| `hardware/esp32_hid*/` | ESP32 steering-wheel firmware, written and tested on a board by our team during the hackathon. |

The track shape comes from the organisers' `track.csv`. The race positions and numbers come from the judges' `test.py` (`simulate_trace`).

## Third-party assets and libraries

Everything below is bundled in `web/` so the page works offline. Licences are as published by each source. The two libraries that aren't CC0 or MIT are listed under **Licence notes**.

## Textures and HDRI (Poly Haven, CC0 1.0)
| File(s) | Source | Licence |
|---|---|---|
| `web/assets/hdri/kloofendal_43d_clear_puresky_1k.hdr` | https://polyhaven.com/a/kloofendal_43d_clear_puresky | CC0 1.0 |
| `web/assets/textures/asphalt_track_{diff,nor_gl,rough}_1k.jpg` (racing surface) | https://polyhaven.com/a/asphalt_track | CC0 1.0 |
| `web/assets/textures/asphalt_pit_lane_{diff,nor_gl,rough}_1k.jpg` (paddock / run-off) | https://polyhaven.com/a/asphalt_pit_lane | CC0 1.0 |
| `web/assets/textures/leafy_grass_{diff,nor_gl,rough}_1k.jpg` (grass ground) | https://polyhaven.com/a/leafy_grass | CC0 1.0 |

## Models (Kenney Racing Kit 2.0, CC0 1.0)
Source: https://kenney.nl/assets/racing-kit. The licence file in the zip says "Creative Commons Zero, CC0". Each file is the kit's `.glb`, recompressed with `gltf-transform optimize --compress draco` (Draco mesh compression, primitives joined per material). Most parts use flat colours; the few embedded images are small PNGs. 10 files, 38 KB in total.

`web/assets/models/`: `bannerTowerGreen`, `bannerTowerRed`, `fenceStraight`, `flagCheckers`, `grandStandCovered`, `lightPostLarge`, `pitsGarage`, `tentLong`, `treeLarge`, `treeSmall` (`.glb`)

## Fonts (in `web/assets/fonts/`, self-hosted)
| File | Source | Licence |
|---|---|---|
| `DepartureMono-Regular.woff2` (pixel display font: headings and all numbers) | https://github.com/rektdeckard/departure-mono (release v1.500) | SIL OFL 1.1 (`DepartureMono-OFL.txt`) |
| `Inter-latin-wght.woff2` (variable, latin subset: small uppercase labels) | https://github.com/rsms/inter (via cdn.jsdelivr.net/npm/@fontsource-variable/inter@5.3.0) | SIL OFL 1.1 (`Inter-OFL.txt`) |

## Libraries (in `web/vendor/`)
| File | Source | Version | Licence |
|---|---|---|---|
| `three.module.js`, `three.core.js`, `jsm/**` (GLTFLoader, DRACOLoader, HDRLoader, Sky, Pass, BufferGeometryUtils, SkeletonUtils, Draco decoder) | https://github.com/mrdoob/three.js (via cdn.jsdelivr.net/npm/three@0.187.0) | r187 | MIT (`vendor/THREE_LICENSE`) |
| `jsm/libs/draco/gltf/*` (Draco decoder, shipped inside three.js) | https://github.com/google/draco | — | Apache-2.0 |
| `postprocessing.js` | https://github.com/pmndrs/postprocessing (cdn.jsdelivr.net/npm/postprocessing@6.39.6/build/index.js) | 6.39.6 | **zlib** (`vendor/POSTPROCESSING_LICENSE`) |
| `n8ao.js` | https://github.com/N8python/n8ao (cdn.jsdelivr.net/npm/n8ao@2.1.0/dist/N8AO.js) | 2.1.0 | CC0 1.0 (`vendor/N8AO_LICENSE`; npm metadata says ISC) |

## Licence notes
- **postprocessing (zlib).** A permissive licence. It requires keeping the notice in the source and not misrepresenting who wrote it; both are met.
- **Draco decoder (Apache-2.0).** It ships inside three.js's examples and is needed to load the Draco-compressed models.
- **Reference code.** `folio-2025` (Bruno Simon, MIT) was read for rendering techniques only. Nothing from it is imported or copied, and it is not in this repo.
