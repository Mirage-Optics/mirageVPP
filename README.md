<!-- Add TVAM publication here later on -->

# Mirage VPP

mirageVPP simulates vat photopolymerization (VPP) additive manufacturing processes using the [Mirage Coupled Optics Engine](https://pypi.org/project/mirage-optics-engine/). 

The simulation can take into account evolving and gradient optical material properties (gradient-index and gradient-absorptivity). 

for the tomographic volumetric additive manufacturing (TVAM) technique. The simulation bi-directionally couples ray-traced nonlinear optics (Mirage Optics) with an accelerated linear curing model. This coupled light transport has revealed the first numerical demonstration of the well-known striation defect in TVAM. An extension to reaction-diffusion is in progress.


## Modeled physics
**VPP processes:**
- Tomographic Volumetric Additive Manufacturing (TVAM)
- _(future addition)_ Digital Light Processing (DLP)

**Optics:** 
- GRIN light propagation
- Differential Beer-Lambert absorption
- Interface refraction/reflection
- Rough surface scattering

**Curing:** 
- Linear energy threshold model
- _(future addition)_ Oxygen diffusion and inhibition
- _(future addition)_ Curing kinetics model

## Requirements

See [Mirage Coupled Optics Engine](https://pypi.org/project/mirage-optics-engine/). 

## Quick Start (_TVAM energy-threshold example_)

(draft)
1. python venv
2. Install requirements.txt

Run from this directory:

```bash
python3 mirage_VAM.py --config=mirage_VAM_energy.example.toml
```

## Configuration Structure

Both DLP and VAM configs use shared sections:

- `[paths]`
- `[output]`
- `[optics]`
- `[material]`
- `[material.common]`
<!-- - `[material.reaction_diffusion]` or `[material.energy_threshold]` depending on `material.curing_model` -->
- `[material.energy_threshold]` 
- Optional `[[boundary_conditions]]`
- Optional `[boundary_debug]`
- TVAM uses `[rays]` for ray sourcing and rotation controls.

Paths are resolved relative to the TOML file location if not absolute.

## Ray Modes (DLP + TVAM)

`[rays].mode` supports:

- `static`: always use `static_file`.
- `ordered_folder`: iterate files in lexical order from `folder` matching `pattern`.
- `random_folder`: sample files from `folder` matching `pattern`.

Additional controls:

- `recursive`: include subfolders when scanning `folder`.
- `random_seed`: optional deterministic random sampling for `random_folder`.
- `rotation_axis`, `rotation_angle_deg`, `start_angle_deg`: ray rotation settings per optical step (used by VAM; DLP does not rotate rays).

## Boundary Conditions

Optical boundary conditions are optional and selected by a configurable selector mode in TOML.

Supported selectors:

- `selector = "aabb"` (default): axis-aligned bounding box selection.
- `selector = "radial"`: cylindrical radial-band selection around the Z axis using
	$r = \sqrt{x^2 + y^2}$.

Rules:

- `id` values must be contiguous from `0..N-1`.
- `interaction_type` must be `REFLECT` or `TRANSMIT`.
- Empty selector results raise an error.

Required fields per selector:

- `aabb`: `x_min`, `x_max`, `y_min`, `y_max`, `z_min`, `z_max`
- `radial`: `radius_min`, `radius_max`

Shared selector controls:

- `require_all_nodes`: if `true`, all 4 face nodes must match; if `false`, any node match selects the face.
- `tolerance`: numeric tolerance applied to selector limits.

Debug outputs for selected faces and applied BC groups are available through `[boundary_debug]`.

## Runtime Notes

- Number of optical steps is `total_exposure_time / optical_dt` and must be an integer.
- `capture_count = 0` disables intermediate captures.
- Script writes one snapshot at start, periodic snapshots during runtime, and one final snapshot.
- Script also writes a time-aware collection sidecar (`.pvd`) for ParaView timelines.
- Progress output reports per-step wall time and model-specific diagnostics.

## Troubleshooting

Common errors and fixes:

- `Mesh file not found`: verify `[paths].mesh`.
- `Rays file not found` or `Ray folder not found`: verify `[paths].rays` or `[rays].folder`.
- `No ray files found ... matching pattern`: verify `[rays].pattern` and `recursive`.
- `total_exposure_time must be an integer multiple of optical_dt`: adjust values so division is integral.
- `material.<model> is required`: ensure the subtable matches `material.curing_model`.
