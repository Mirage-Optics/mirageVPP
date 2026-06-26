from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

import numpy as np

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore

from mirage import energythreshold, optics_engine


Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class PathsConfig:
    mesh: Path
    output: Path


@dataclass(frozen=True)
class OpticsConfig:
    solver_type: str
    optical_dt: float
    total_exposure_time: float


@dataclass(frozen=True)
class OutputConfig:
    capture_count: int


@dataclass(frozen=True)
class MaterialCommonConfig:
    n0: float
    n1: float
    alpha0: float
    alpha1: float


@dataclass(frozen=True)
class EnergyThresholdConfig:
    cureE: float
    gelE: float


@dataclass(frozen=True)
class BoundaryConditionConfig:
    group_id: int
    name: str
    selector: str
    interaction_type: str
    rough_surface: bool
    roughness: float
    refractive_index_real: float
    refractive_index_imag: float
    require_all_nodes: bool
    tolerance: float
    x_min: float | None
    x_max: float | None
    y_min: float | None
    y_max: float | None
    z_min: float | None
    z_max: float | None
    radius_min: float | None
    radius_max: float | None


@dataclass(frozen=True)
class BoundaryDebugConfig:
    write_selected_groups_vtu: bool
    selected_groups_vtu: Path
    write_bc_groups_vtu: bool
    bc_groups_vtu: Path
    include_unassigned_faces: bool


@dataclass(frozen=True)
class VPPCommonConfig:
    paths: PathsConfig
    optics: OpticsConfig
    output: OutputConfig
    curing_model: str
    material_common: MaterialCommonConfig
    energy_threshold: EnergyThresholdConfig | None
    boundary_conditions: list[BoundaryConditionConfig]
    boundary_debug: BoundaryDebugConfig | None


@dataclass(frozen=True)
class DLPConfig:
    common: VPPCommonConfig
    rays: TVAMRaysConfig


@dataclass(frozen=True)
class TVAMRaysConfig:
    mode: str
    static_file: Path | None
    folder: Path | None
    pattern: str
    recursive: bool
    rotation_axis: Vec3
    rotation_angle_deg: float
    start_angle_deg: float


@dataclass(frozen=True)
class TVAMConfig:
    common: VPPCommonConfig
    rays: TVAMRaysConfig


class CuringRuntime:
    def step(self) -> None:
        raise NotImplementedError

    def write_snapshot(self) -> None:
        raise NotImplementedError

    def report_suffix(self) -> str:
        raise NotImplementedError


class EnergyThresholdRuntime(CuringRuntime):
    def __init__(
        self,
        engine: optics_engine.OpticsEngine,
        common_cfg: VPPCommonConfig,
        mesh_devlink_ptr: int,
        result_device_ptr: int,
    ) -> None:
        if common_cfg.energy_threshold is None:
            raise ValueError("material.energy_threshold is required for curing_model=energy_threshold")

        et_cfg = common_cfg.energy_threshold
        matprops = energythreshold.EnergeticMaterialProps()
        matprops.n0 = common_cfg.material_common.n0
        matprops.n1 = common_cfg.material_common.n1
        matprops.alpha0 = common_cfg.material_common.alpha0
        matprops.alpha1 = common_cfg.material_common.alpha1
        matprops.cureE = et_cfg.cureE
        matprops.gelE = et_cfg.gelE
        matprops.dt = common_cfg.optics.optical_dt

        self._engine = engine
        self._mesh_devlink_ptr = mesh_devlink_ptr
        self._result_device_ptr = result_device_ptr
        self._material = energythreshold.EnergyThreshold(engine.get_node_count(), matprops)

    def step(self) -> None:
        self._material.reaction_step(self._result_device_ptr, self._mesh_devlink_ptr)

    def write_snapshot(self) -> None:
        eddf = self._material.get_eddf()
        doc = self._material.get_doc()
        self._engine.write_result_append(
            np.ascontiguousarray(np.vstack([eddf, doc])),
            ["EDDF", "Degree of conversion"],
        )

    def report_suffix(self) -> str:
        doc = self._material.get_doc()
        return f"max(DoC) = {doc.max():.4f}"


class RaySource:
    def initial_file(self) -> Path:
        raise NotImplementedError

    def file_for_step(self, step_index: int) -> Path:
        raise NotImplementedError


class StaticRaySource(RaySource):
    def __init__(self, ray_file: Path) -> None:
        self._ray_file = ray_file

    def initial_file(self) -> Path:
        return self._ray_file

    def file_for_step(self, step_index: int) -> Path:
        return self._ray_file


class OrderedFolderRaySource(RaySource):
    def __init__(self, files: list[Path]) -> None:
        if not files:
            raise ValueError("OrderedFolderRaySource requires at least one ray file")
        self._files = files

    def initial_file(self) -> Path:
        return self._files[0]

    def file_for_step(self, step_index: int) -> Path:
        return self._files[step_index % len(self._files)]


def _require_table(data: dict[str, Any], key: str, ctx: str = "") -> dict[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict):
        prefix = f"{ctx}." if ctx else ""
        raise ValueError(f"{prefix}{key} must be a TOML table")
    return value


def _require_nonempty_str(data: dict[str, Any], key: str, ctx: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{ctx}.{key} must be a non-empty string")
    return value.strip()


def _optional_nonempty_str(data: dict[str, Any], key: str, ctx: str, default: str) -> str:
    value = data.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{ctx}.{key} must be a non-empty string")
    return value.strip()


def _require_float(data: dict[str, Any], key: str, ctx: str) -> float:
    value = data.get(key)
    if not isinstance(value, (float, int)):
        raise ValueError(f"{ctx}.{key} must be a number")
    return float(value)


def _optional_float(data: dict[str, Any], key: str, ctx: str, default: float) -> float:
    value = data.get(key, default)
    if not isinstance(value, (float, int)):
        raise ValueError(f"{ctx}.{key} must be a number")
    return float(value)


def _require_positive_float(data: dict[str, Any], key: str, ctx: str) -> float:
    value = _require_float(data, key, ctx)
    if value <= 0.0:
        raise ValueError(f"{ctx}.{key} must be > 0")
    return value


def _require_nonnegative_float(data: dict[str, Any], key: str, ctx: str) -> float:
    value = _require_float(data, key, ctx)
    if value < 0.0:
        raise ValueError(f"{ctx}.{key} must be >= 0")
    return value


def _require_int(data: dict[str, Any], key: str, ctx: str) -> int:
    value = data.get(key)
    if not isinstance(value, int):
        raise ValueError(f"{ctx}.{key} must be an integer")
    return value


def _require_nonnegative_int(data: dict[str, Any], key: str, ctx: str) -> int:
    value = _require_int(data, key, ctx)
    if value < 0:
        raise ValueError(f"{ctx}.{key} must be >= 0")
    return value


def _optional_bool(data: dict[str, Any], key: str, ctx: str, default: bool) -> bool:
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"{ctx}.{key} must be a boolean")
    return value


def _require_bool(data: dict[str, Any], key: str, ctx: str, default: bool | None = None) -> bool:
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"{ctx}.{key} must be a boolean")
    return value


def _optional_vec3(data: dict[str, Any], key: str, ctx: str, default: Vec3) -> Vec3:
    value = data.get(key, list(default))
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{ctx}.{key} must be a length-3 array")
    if any(not isinstance(v, (float, int)) for v in value):
        raise ValueError(f"{ctx}.{key} must contain numeric entries")
    return (float(value[0]), float(value[1]), float(value[2]))


def _resolve_path(config_path: Path, value: str) -> Path:
    p = Path(value)
    if not p.is_absolute():
        p = (config_path.parent / p).resolve()
    return p


def snapshot_output_path(base_output: Path, snapshot_index: int) -> Path:
    if base_output.suffix:
        return base_output.with_name(f"{base_output.stem}_{snapshot_index}{base_output.suffix}")
    return base_output.with_name(f"{base_output.name}_{snapshot_index}")


class TimeSeriesCollectionWriter:
    def __init__(self, base_output: Path) -> None:
        self._base_output = base_output
        self._entries: list[tuple[float, Path]] = []

    @property
    def pvd_path(self) -> Path:
        if self._base_output.suffix:
            return self._base_output.with_suffix(".pvd")
        return Path(f"{self._base_output}.pvd")

    def record_snapshot(self, simulation_time: float) -> Path:
        snapshot_path = snapshot_output_path(self._base_output, len(self._entries))
        self._entries.append((float(simulation_time), snapshot_path))
        self.write_collection()
        return snapshot_path

    def write_collection(self) -> None:
        collection_path = self.pvd_path
        collection_path.parent.mkdir(parents=True, exist_ok=True)

        lines: list[str] = [
            "<?xml version=\"1.0\"?>",
            "<VTKFile type=\"Collection\" version=\"0.1\" byte_order=\"LittleEndian\">",
            "  <Collection>",
        ]

        for time_value, snapshot_path in self._entries:
            rel_path = os.path.relpath(snapshot_path, start=collection_path.parent)
            rel_path = rel_path.replace(os.sep, "/")
            lines.append(
                f"    <DataSet timestep=\"{time_value:.16g}\" group=\"\" part=\"0\" file=\"{rel_path}\"/>"
            )

        lines.extend([
            "  </Collection>",
            "</VTKFile>",
        ])

        collection_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _load_toml(config_path: Path) -> dict[str, Any]:
    try:
        raw = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Config file not found: {config_path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise SystemExit(f"Failed to parse TOML config '{config_path}': {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Top-level TOML content must be a table")
    return raw


def _canonical_curing_model(raw_model: str) -> str:
    normalized = raw_model.strip().lower().replace("-", "_")
    if normalized in {"energy_threshold", "energythreshold", "et"}:
        return "energy_threshold"
    raise ValueError("material.curing_model must be 'energy_threshold'")


def _canonical_bc_selector(raw_selector: str) -> str:
    normalized = raw_selector.strip().lower().replace("-", "_")
    if normalized in {"aabb", "bbox", "box"}:
        return "aabb"
    if normalized in {"radial", "radius"}:
        return "radial"
    raise ValueError("boundary_conditions[].selector must be 'aabb' or 'radial'")


def _parse_boundary_conditions(raw: dict[str, Any]) -> list[BoundaryConditionConfig]:
    bcs_raw = raw.get("boundary_conditions", [])
    if not isinstance(bcs_raw, list):
        raise ValueError("boundary_conditions must be an array of tables")

    boundary_conditions: list[BoundaryConditionConfig] = []
    for i, bc in enumerate(bcs_raw):
        if not isinstance(bc, dict):
            raise ValueError(f"boundary_conditions[{i}] must be a table")
        ctx = f"boundary_conditions[{i}]"

        selector = _canonical_bc_selector(_optional_nonempty_str(bc, "selector", ctx, default="aabb"))

        x_min: float | None = None
        x_max: float | None = None
        y_min: float | None = None
        y_max: float | None = None
        z_min: float | None = None
        z_max: float | None = None
        radius_min: float | None = None
        radius_max: float | None = None

        if selector == "aabb":
            x_min = _require_float(bc, "x_min", ctx)
            x_max = _require_float(bc, "x_max", ctx)
            y_min = _require_float(bc, "y_min", ctx)
            y_max = _require_float(bc, "y_max", ctx)
            z_min = _require_float(bc, "z_min", ctx)
            z_max = _require_float(bc, "z_max", ctx)
        elif selector == "radial":
            radius_min = _require_nonnegative_float(bc, "radius_min", ctx)
            radius_max = _require_nonnegative_float(bc, "radius_max", ctx)
            if radius_min > radius_max:
                raise ValueError(f"{ctx}.radius_min must be <= radius_max")

        boundary_conditions.append(
            BoundaryConditionConfig(
                group_id=_require_nonnegative_int(bc, "id", ctx),
                name=_require_nonempty_str(bc, "name", ctx),
                selector=selector,
                interaction_type=_require_nonempty_str(bc, "interaction_type", ctx).upper(),
                rough_surface=_require_bool(bc, "rough_surface", ctx, default=False),
                roughness=_optional_float(bc, "roughness", ctx, default=0.0),
                refractive_index_real=_optional_float(bc, "refractive_index_real", ctx, default=1.0),
                refractive_index_imag=_optional_float(bc, "refractive_index_imag", ctx, default=0.0),
                require_all_nodes=_optional_bool(bc, "require_all_nodes", ctx, default=True),
                tolerance=_require_nonnegative_float(bc, "tolerance", ctx),
                x_min=x_min,
                x_max=x_max,
                y_min=y_min,
                y_max=y_max,
                z_min=z_min,
                z_max=z_max,
                radius_min=radius_min,
                radius_max=radius_max,
            )
        )

    bc_ids = [bc.group_id for bc in boundary_conditions]
    if len(bc_ids) != len(set(bc_ids)):
        raise ValueError("boundary_conditions ids must be unique")
    if bc_ids and sorted(bc_ids) != list(range(len(bc_ids))):
        raise ValueError("boundary_conditions ids must be contiguous from 0..N-1")

    return boundary_conditions


def _parse_boundary_debug(raw: dict[str, Any], config_path: Path) -> BoundaryDebugConfig | None:
    if "boundary_debug" not in raw:
        return None

    debug_raw = _require_table(raw, "boundary_debug")
    return BoundaryDebugConfig(
        write_selected_groups_vtu=_optional_bool(debug_raw, "write_selected_groups_vtu", "boundary_debug", default=False),
        selected_groups_vtu=_resolve_path(
            config_path,
            _optional_nonempty_str(debug_raw, "selected_groups_vtu", "boundary_debug", default="selected_face_groups.vtu"),
        ),
        write_bc_groups_vtu=_optional_bool(debug_raw, "write_bc_groups_vtu", "boundary_debug", default=False),
        bc_groups_vtu=_resolve_path(
            config_path,
            _optional_nonempty_str(debug_raw, "bc_groups_vtu", "boundary_debug", default="bc_groups.vtu"),
        ),
        include_unassigned_faces=_optional_bool(debug_raw, "include_unassigned_faces", "boundary_debug", default=False),
    )


def _parse_common_config(raw: dict[str, Any], config_path: Path) -> VPPCommonConfig:
    paths_raw = _require_table(raw, "paths")
    mesh = _resolve_path(config_path, _require_nonempty_str(paths_raw, "mesh", "paths"))
    output = _resolve_path(config_path, _require_nonempty_str(paths_raw, "output", "paths"))
    paths_cfg = PathsConfig(mesh=mesh, output=output)

    output_raw = _require_table(raw, "output")
    output_cfg = OutputConfig(capture_count=_require_nonnegative_int(output_raw, "capture_count", "output"))

    optics_raw = _require_table(raw, "optics")
    optics_cfg = OpticsConfig(
        solver_type=_require_nonempty_str(optics_raw, "solver_type", "optics"),
        optical_dt=_require_positive_float(optics_raw, "optical_dt", "optics"),
        total_exposure_time=_require_positive_float(optics_raw, "total_exposure_time", "optics"),
    )

    material_raw = _require_table(raw, "material")
    curing_model = _canonical_curing_model(_require_nonempty_str(material_raw, "curing_model", "material"))

    common_raw = _require_table(material_raw, "common")
    common_cfg = MaterialCommonConfig(
        n0=_require_positive_float(common_raw, "n0", "material.common"),
        n1=_require_positive_float(common_raw, "n1", "material.common"),
        alpha0=_require_float(common_raw, "alpha0", "material.common"),
        alpha1=_require_float(common_raw, "alpha1", "material.common"),
    )

    et_cfg: EnergyThresholdConfig | None = None

    if curing_model == "energy_threshold":
        et_raw = _require_table(material_raw, "energy_threshold")
        et_cfg = EnergyThresholdConfig(
            cureE=_require_positive_float(et_raw, "cureE", "material.energy_threshold"),
            gelE=_require_positive_float(et_raw, "gelE", "material.energy_threshold"),
        )

    return VPPCommonConfig(
        paths=paths_cfg,
        optics=optics_cfg,
        output=output_cfg,
        curing_model=curing_model,
        material_common=common_cfg,
        energy_threshold=et_cfg,
        boundary_conditions=_parse_boundary_conditions(raw),
        boundary_debug=_parse_boundary_debug(raw, config_path),
    )


def load_dlp_config(config_path: Path) -> DLPConfig:
    raw = _load_toml(config_path)
    common_cfg = _parse_common_config(raw, config_path)

    if "rays" in raw:
        rays_raw = _require_table(raw, "rays")
        rays_cfg = _parse_rays_config(rays_raw, config_path, ctx="rays")
    else:
        # Backward compatibility: legacy DLP configs used [paths].rays static file.
        paths_raw = _require_table(raw, "paths")
        rays_file = _resolve_path(config_path, _require_nonempty_str(paths_raw, "rays", "paths"))
        rays_cfg = TVAMRaysConfig(
            mode="static",
            static_file=rays_file,
            folder=None,
            pattern="*.ry",
            recursive=False,
            rotation_axis=(0.0, 0.0, 1.0),
            rotation_angle_deg=0.0,
            start_angle_deg=0.0,
        )

    return DLPConfig(common=common_cfg, rays=rays_cfg)


def _parse_rays_config(rays_raw: dict[str, Any], config_path: Path, ctx: str = "rays") -> TVAMRaysConfig:
    mode_raw = _require_nonempty_str(rays_raw, "mode", ctx).lower().replace("-", "_")

    mode_alias = {
        "static": "static",
        "single": "static",
        "ordered": "ordered_folder",
        "ordered_folder": "ordered_folder",
    }
    if mode_raw not in mode_alias:
        raise ValueError(
            "rays.mode must be one of: static, ordered_folder "
            "(aliases: single, ordered)"
        )
    mode = mode_alias[mode_raw]

    static_file: Path | None = None
    folder: Path | None = None

    if mode == "static":
        static_file = _resolve_path(config_path, _require_nonempty_str(rays_raw, "static_file", ctx))
    else:
        folder = _resolve_path(config_path, _require_nonempty_str(rays_raw, "folder", ctx))

    return TVAMRaysConfig(
        mode=mode,
        static_file=static_file,
        folder=folder,
        pattern=_optional_nonempty_str(rays_raw, "pattern", ctx, default="*.ry"),
        recursive=_optional_bool(rays_raw, "recursive", ctx, default=False),
        rotation_axis=_optional_vec3(rays_raw, "rotation_axis", ctx, default=(0.0, 0.0, 1.0)),
        rotation_angle_deg=_optional_float(rays_raw, "rotation_angle_deg", ctx, default=0.0),
        start_angle_deg=_optional_float(rays_raw, "start_angle_deg", ctx, default=0.0),
    )


def load_tvam_config(config_path: Path) -> TVAMConfig:
    raw = _load_toml(config_path)
    common_cfg = _parse_common_config(raw, config_path)

    rays_raw = _require_table(raw, "rays")
    rays_cfg = _parse_rays_config(rays_raw, config_path, ctx="rays")

    return TVAMConfig(common=common_cfg, rays=rays_cfg)


def _map_interaction_type(name: str) -> optics_engine.BoundaryConditionInteractionType:
    if name == "REFLECT":
        return optics_engine.BoundaryConditionInteractionType.REFLECT
    if name == "TRANSMIT":
        return optics_engine.BoundaryConditionInteractionType.TRANSMIT
    raise ValueError("interaction_type must be REFLECT or TRANSMIT")


def _select_faces_for_group(
    engine: optics_engine.OpticsEngine,
    selector: str,
    require_all_nodes: bool,
    tolerance: float,
    x_min: float | None,
    x_max: float | None,
    y_min: float | None,
    y_max: float | None,
    z_min: float | None,
    z_max: float | None,
    radius_min: float | None,
    radius_max: float | None,
    group_name: str,
    group_kind: str,
) -> tuple[list[int], str]:
    if selector == "aabb":
        if (
            x_min is None
            or x_max is None
            or y_min is None
            or y_max is None
            or z_min is None
            or z_max is None
        ):
            raise ValueError(f"{group_kind} '{group_name}' is missing AABB bounds")

        if x_min > x_max or y_min > y_max or z_min > z_max:
            raise ValueError(f"{group_kind} '{group_name}' has invalid bbox bounds (min > max)")

        return (
            engine.select_boundary_faces_bbox(
                x_min=x_min,
                x_max=x_max,
                y_min=y_min,
                y_max=y_max,
                z_min=z_min,
                z_max=z_max,
                require_all_nodes=require_all_nodes,
                tolerance=tolerance,
            ),
            "AABB",
        )

    if selector == "radial":
        if radius_min is None or radius_max is None:
            raise ValueError(f"{group_kind} '{group_name}' is missing radial bounds")

        return (
            engine.select_boundary_faces_radial(
                radius_min=radius_min,
                radius_max=radius_max,
                require_all_nodes=require_all_nodes,
                tolerance=tolerance,
            ),
            "radial",
        )

    raise ValueError(f"{group_kind} '{group_name}' has unsupported selector '{selector}'")


def _configure_boundary_conditions(engine: optics_engine.OpticsEngine, common_cfg: VPPCommonConfig) -> list[list[int]]:
    if not common_cfg.boundary_conditions:
        engine.clear_boundary_conditions()
        return []

    groups_by_id: dict[int, tuple[BoundaryConditionConfig, list[int]]] = {}

    for bc in common_cfg.boundary_conditions:
        selected_faces, selector_label = _select_faces_for_group(
            engine,
            selector=bc.selector,
            require_all_nodes=bc.require_all_nodes,
            tolerance=bc.tolerance,
            x_min=bc.x_min,
            x_max=bc.x_max,
            y_min=bc.y_min,
            y_max=bc.y_max,
            z_min=bc.z_min,
            z_max=bc.z_max,
            radius_min=bc.radius_min,
            radius_max=bc.radius_max,
            group_name=bc.name,
            group_kind="boundary condition",
        )

        if not selected_faces:
            raise RuntimeError(
                f"{selector_label} selection for boundary group '{bc.name}' (id={bc.group_id}) returned no faces"
            )
        groups_by_id[bc.group_id] = (bc, selected_faces)

    ordered_group_faces: list[list[int]] = []
    bc_objects: list[optics_engine.OpticalBoundaryCondition] = []

    for i in range(len(common_cfg.boundary_conditions)):
        bc_cfg, faces = groups_by_id[i]
        obc = optics_engine.OpticalBoundaryCondition()
        obc.rough_surface = bc_cfg.rough_surface
        obc.roughness = bc_cfg.roughness
        obc.interaction_type = _map_interaction_type(bc_cfg.interaction_type)
        obc.refractive_index_real = bc_cfg.refractive_index_real
        obc.refractive_index_imag = bc_cfg.refractive_index_imag
        obc.faces = faces
        bc_objects.append(obc)
        ordered_group_faces.append(faces)

    engine.set_boundary_conditions(bc_objects)
    return ordered_group_faces


def _write_boundary_debug_outputs(
    engine: optics_engine.OpticsEngine,
    selected_groups: list[list[int]],
    debug_cfg: BoundaryDebugConfig,
) -> None:
    debug_cfg.selected_groups_vtu.parent.mkdir(parents=True, exist_ok=True)
    debug_cfg.bc_groups_vtu.parent.mkdir(parents=True, exist_ok=True)

    if debug_cfg.write_selected_groups_vtu:
        engine.write_boundary_face_groups_vtu(
            str(debug_cfg.selected_groups_vtu),
            selected_groups,
            include_unassigned_faces=debug_cfg.include_unassigned_faces,
        )

    if debug_cfg.write_bc_groups_vtu:
        engine.write_boundary_condition_groups_vtu(
            str(debug_cfg.bc_groups_vtu),
            include_unassigned_faces=debug_cfg.include_unassigned_faces,
        )


def compute_optical_steps(optics_cfg: OpticsConfig) -> int:
    optical_steps = int(round(optics_cfg.total_exposure_time / optics_cfg.optical_dt))
    if not np.isclose(optical_steps * optics_cfg.optical_dt, optics_cfg.total_exposure_time):
        raise ValueError("optics.total_exposure_time must be an integer multiple of optics.optical_dt")
    return optical_steps


def configure_engine(
    common_cfg: VPPCommonConfig,
    initial_rays_file: Path,
) -> optics_engine.OpticsEngine:
    if not common_cfg.paths.mesh.exists():
        raise FileNotFoundError(f"Mesh file not found: {common_cfg.paths.mesh}")
    if not initial_rays_file.exists():
        raise FileNotFoundError(f"Rays file not found: {initial_rays_file}")

    common_cfg.paths.output.parent.mkdir(parents=True, exist_ok=True)

    engine = optics_engine.OpticsEngine()
    engine.load_mesh(str(common_cfg.paths.mesh))

    selected_groups = _configure_boundary_conditions(engine, common_cfg)
    if common_cfg.boundary_debug is not None:
        _write_boundary_debug_outputs(engine, selected_groups, common_cfg.boundary_debug)

    engine.load_rays(str(initial_rays_file))
    engine.set_solver_type(common_cfg.optics.solver_type)
    engine.config()
    engine.configure_outfilename(str(common_cfg.paths.output))
    engine.set_constant_matprops(common_cfg.material_common.n0, common_cfg.material_common.alpha0)

    return engine


def ensure_device_pointers(engine: optics_engine.OpticsEngine) -> tuple[int, int]:
    mesh_devlink_ptr = engine.get_mesh_data_devlink_ptr()
    result_device_ptr = engine.get_result_array_device_ptr()

    if mesh_devlink_ptr == 0:
        raise RuntimeError("mesh_devlink_ptr is null; make sure mesh is loaded")
    if result_device_ptr == 0:
        raise RuntimeError("result_device_ptr is null; make sure objective is configured")

    return mesh_devlink_ptr, result_device_ptr


def build_curing_runtime(
    engine: optics_engine.OpticsEngine,
    common_cfg: VPPCommonConfig,
    mesh_devlink_ptr: int,
    result_device_ptr: int,
) -> CuringRuntime:
    if common_cfg.curing_model == "energy_threshold":
        return EnergyThresholdRuntime(engine, common_cfg, mesh_devlink_ptr, result_device_ptr)
    raise ValueError("Unsupported curing model")


def _collect_ray_files(folder: Path, pattern: str, recursive: bool) -> list[Path]:
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Ray folder not found: {folder}")

    iterator = folder.rglob(pattern) if recursive else folder.glob(pattern)
    files = sorted(p.resolve() for p in iterator if p.is_file())
    if not files:
        raise FileNotFoundError(
            f"No ray files found in {folder} matching pattern '{pattern}'"
        )
    return files


def build_ray_source(rays_cfg: TVAMRaysConfig) -> RaySource:
    if rays_cfg.mode == "static":
        if rays_cfg.static_file is None:
            raise ValueError("rays.static_file is required for rays.mode=static")
        if not rays_cfg.static_file.exists():
            raise FileNotFoundError(f"Static ray file not found: {rays_cfg.static_file}")
        return StaticRaySource(rays_cfg.static_file)

    if rays_cfg.folder is None:
        raise ValueError("rays.folder is required for folder ray modes")

    files = _collect_ray_files(rays_cfg.folder, rays_cfg.pattern, rays_cfg.recursive)

    if rays_cfg.mode == "ordered_folder":
        return OrderedFolderRaySource(files)

    raise ValueError("Unsupported rays.mode")
