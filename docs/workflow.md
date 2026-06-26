# Workflow Guide

This guide describes the recommended end-to-end workflow for running TVAM simulations in this repository.

## Environment Setup

1. Clone and enter the repository:

```bash
git clone git@github.com:m-aarab/mirageVPP.git
cd mirageVPP
```

2. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Install dependencies:

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

## Required Inputs

Each simulation run requires three input artifacts:

1. TOML configuration file
2. Mesh file (`.vtk`)
3. Ray file or ray collection (`.ry`)

For the complete TOML schema, see [Config Reference](config-reference.md).

### Mesh Requirement

The input mesh must be a VTK unstructured mesh composed only of HEX8 elements:

- VTK cell class: `vtkHexahedron`
- VTK cell type ID: `VTK_HEXAHEDRON = 12`

### Ray Requirement

Ray input uses a proprietary but ASCII-parsable `.ry` text format.

[Check out the format convention](https://github.com/m-aarab/DMDprojector-raydiscretizer#custom-text-format-ry)

Ray usage modes in TOML:

- `mode = "static"`: one `.ry` file
- `mode = "ordered_folder"`: ordered collection of `.ry` files

## Running Examples

Primary example (TVAM cone 40um):

```bash
python3 mirage_TVAM.py --config=examples/AdditiveManufacturing/tvamcone_40um.toml
```

Higher-fidelity follow-up (TVAM cone 10um):

```bash
python3 mirage_TVAM.py --config=examples/AdditiveManufacturing/tvamcone_10um.toml
```

Low-fidelity test simulation:

```bash
python3 mirage_TVAM.py --config=examples/cone_lowfidelity/tvamcone_lowfidelity.toml
```

## Output Inspection in ParaView

1. Open the generated VTU output referenced by [paths].output in the TOML file.
2. Open the generated PVD sidecar in the same directory for time-aware playback.
3. Use the timeline controls to inspect snapshot evolution.

Notes:

- Snapshot frequency is controlled by [output].capture_count.
- capture_count = 0 disables intermediate snapshots.