<!-- Add TVAM publication here later on -->

<img src="https://marwanaarab.com/assets/images/tvamshowcase.png" alt="VAM cone process summary and striation prediction" width="300" style="max-width: 100%; height: auto;" />

# Mirage VPP

mirageVPP simulates vat photopolymerization (VPP) additive manufacturing processes using the [Mirage Coupled Optics Engine](https://pypi.org/project/mirage-optics-engine/).

The current release focuses on tomographic volumetric additive manufacturing (TVAM), coupling ray-traced nonlinear optics (Mirage Optics) with an accelerated linear curing model.

The simulation supports evolving and spatially varying optical properties (gradient-index and gradient-absorptivity), and has demonstrated the well-known striation defect in TVAM numerically. Reaction-diffusion remains planned for a future release.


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

For system requirements check out the [Mirage documentation](https://pypi.org/project/mirage-optics-engine/).

Runtime assumptions:

- Python 3.10+
- Dependencies in `requirements.txt`

## Quick Start

Minimal run command (TVAM cone 40um):

```bash
python3 mirage_TVAM.py --config=examples/AdditiveManufacturing/tvamcone_40um.toml
```

Suggested next run (higher fidelity):

```bash
python3 mirage_TVAM.py --config=examples/AdditiveManufacturing/tvamcone_10um.toml
```

Low-fidelity test simulation:

```bash
python3 mirage_TVAM.py --config=examples/cone_lowfidelity/tvamcone_lowfidelity.toml
```

_This example should take about 100s to run on an  NVIDIA RTX A1000 Laptop GPU._ 

For full setup and run workflows, see [docs/workflow.md](docs/workflow.md).

## Documentation

- Workflow and execution guide: [docs/workflow.md](docs/workflow.md)
- Full TVAM config reference: [docs/config-reference.md](docs/config-reference.md)

## Current Release Scope

- Curing model: `energy_threshold` only
- Ray modes: `static` and `ordered_folder`
- Focus: TVAM workflow

