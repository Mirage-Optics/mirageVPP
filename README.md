<!-- Add TVAM publication here later on -->

<img src="docs/img/benchy_striations.gif" alt="Simulated TVAM print of a 3DBenchy: projection image, rotating vial with the cured part, and a central cross-section showing the refractive index rising where resin cures and light focusing behind higher-index regions, which leaves striations" width="600" style="max-width: 100%; height: auto;" />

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
- Dependencies in `requirements.txt`

## Documentation

- Workflow and execution guide: [docs/workflow.md](docs/workflow.md)
- Full TVAM config reference: [docs/config-reference.md](docs/config-reference.md)

## Examples
A tutorial on using Mirage TVAM is available in [this repository](https://github.com/Mirage-Optics/mirage-striations-in-tvam-tutorial)

## Current Release Scope

- Curing model: `energy_threshold` only
- Ray modes: `static` and `ordered_folder`
- Focus: TVAM workflow


## Citation

If you use Mirage VPP in academic work, please provide attribution and cite the relevant paper(s).

Process simulation:

```bibtex
@article{aarab_numerical_2027,
    title = "Numerical study of light self-focusing-induced striations in tomographic volumetric additive manufacturing",
    author = "Aarab, Marwan and Moonen, \{Bo H.W.\} and Geers, \{Marc G.D.\} and Remmers, \{Joris J.C.\}",
    doi = "10.1016/j.addma.2026.105468",
    volume = 133,
    pages = 105468,
    year = 2027,
    issn = 2214--8604,
    journal = "Additive Manufacturing",
    publisher = "Elsevier",
}
```

Physics engine:

```bibtex
@article{aarab_fast_2026,
    title = "Fast {Hessian}-free finite element ray tracing method for light transport in gradient-index media",
    author = "Marwan Aarab and Geers, \{Marc G.D.\} and Remmers, \{Joris J.C.\}",
    year = "2026",
    doi = "10.1364/OE.582633",
    volume = "34",
    pages = "10749--10769",
    journal = "Optics Express",
    publisher = "Optica Publishing Group",
    number = "6",
}
```
