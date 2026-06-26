# Config Reference

This document describes the TVAM TOML configuration accepted by the current release.

Current release note:

- material.curing_model must be set to energy_threshold.

## Section-by-Section TOML Reference

## `[paths]`

Required fields:

- mesh: mesh file path (.vtk).
- output: output VTU path.

Behavior:

- Paths can be absolute or relative.
- Relative paths are resolved from the TOML file directory.

## `[output]`

Required fields:

- capture_count: nonnegative integer.

Behavior:

- capture_count = 0 disables intermediate snapshots.

## `[optics]`

Required fields:

- solver_type: solver selection string.
- optical_dt: positive float.
- total_exposure_time: positive float.

Behavior:

- total_exposure_time / optical_dt must be an integer.

## `[material]`

Required fields:

- curing_model: must be energy_threshold.

## `[material.common]`

Required fields:

- n0: positive float.
- n1: positive float.
- alpha0: float.
- alpha1: float.

## `[material.energy_threshold]`

Required fields:

- cureE: positive float.
- gelE: positive float.

## `[rays]`

Required fields:

- mode: static or ordered_folder.

Mode-specific required fields:

- static mode: static_file.
- ordered_folder mode: folder.

Optional fields:

- pattern: glob pattern, defaults to *.ry.
- recursive: boolean, defaults to false.
- rotation_axis: 3-element numeric array.
- rotation_angle_deg: float.
- start_angle_deg: float.

## `[[boundary_conditions]]` (optional)

You may define one or more optical boundary condition groups.

Required common fields per group:

- id: nonnegative integer; ids must be contiguous from 0..N-1.
- name: non-empty string.
- selector: aabb or radial.
- interaction_type: REFLECT or TRANSMIT.
- tolerance: nonnegative float.

Optional common fields:

- rough_surface: boolean.
- roughness: float.
- refractive_index_real: float.
- refractive_index_imag: float.
- require_all_nodes: boolean.

Selector-specific fields:

- aabb: x_min, x_max, y_min, y_max, z_min, z_max.
- radial: radius_min, radius_max.

Validation behavior:

- Empty selector result is treated as an error.

## `[boundary_debug]` (optional)

Optional fields:

- write_selected_groups_vtu: boolean.
- selected_groups_vtu: file path.
- write_bc_groups_vtu: boolean.
- bc_groups_vtu: file path.
- include_unassigned_faces: boolean.

## Runtime Notes

- Script writes one snapshot at start, periodic snapshots, and one final snapshot.
- Script writes a PVD sidecar for ParaView timelines.
- Progress output includes per-step wall time and diagnostics.

## Troubleshooting

- Mesh file not found: verify [paths].mesh.
- Rays file not found or Ray folder not found: verify [rays].static_file or [rays].folder.
- No ray files found matching pattern: verify [rays].pattern and recursive.
- total_exposure_time must be an integer multiple of optical_dt: adjust values.
- material.energy_threshold is required: ensure [material.energy_threshold] exists.
