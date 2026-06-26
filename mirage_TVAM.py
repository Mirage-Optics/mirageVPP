#!/usr/bin/env python3

from __future__ import annotations

import argparse
from pathlib import Path
import time as time_module

import numpy as np

from vpp import (
	build_curing_runtime,
	build_ray_source,
	compute_optical_steps,
	configure_engine,
	ensure_device_pointers,
	load_tvam_config,
	TimeSeriesCollectionWriter,
)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="Run config-driven TVAM simulation in MIRAGE")
	parser.add_argument(
		"--config",
		type=Path,
		required=True,
		help="Path to TVAM TOML config",
	)
	return parser.parse_args()


def run_simulation(config_path: Path) -> None:
	cfg = load_tvam_config(config_path)

	optical_steps = compute_optical_steps(cfg.common.optics)
	ray_source = build_ray_source(cfg.rays)
	initial_ray_file = ray_source.initial_file()

	engine = configure_engine(cfg.common, initial_ray_file)
	mesh_devlink_ptr, result_device_ptr = ensure_device_pointers(engine)
	curing = build_curing_runtime(engine, cfg.common, mesh_devlink_ptr, result_device_ptr)

	capture_count = cfg.common.output.capture_count
	capture_interval = (
		cfg.common.optics.total_exposure_time / capture_count
		if capture_count > 0
		else cfg.common.optics.total_exposure_time
	)

	rotation_axis = list(cfg.rays.rotation_axis)
	rotation_angle_rad = np.radians(cfg.rays.rotation_angle_deg)
	current_angle_rad = np.radians(cfg.rays.start_angle_deg)

	simulation_time = 0.0
	next_capture_time = capture_interval
	step_index = 0
	report_interval = 3.0
	collection_writer = TimeSeriesCollectionWriter(cfg.common.paths.output)
	total_start_time = time_module.time()
	next_report_wall_time = total_start_time + report_interval

	print("Configured TVAM simulation")
	print(f"Config: {config_path}")
	print(f"Mesh: {cfg.common.paths.mesh}")
	print(f"Initial rays: {initial_ray_file}")
	print(f"Ray mode: {cfg.rays.mode}")
	print(f"Output: {cfg.common.paths.output}")
	print(f"Curing model: {cfg.common.curing_model}")
	print(f"Optical BC groups configured: {engine.get_boundary_condition_count()}")

	curing.write_snapshot()
	collection_writer.record_snapshot(simulation_time)

	while simulation_time + 1e-12 < cfg.common.optics.total_exposure_time:
		step_start_time = time_module.time()

		# load rays
		step_rays_file = ray_source.file_for_step(step_index)
		engine.load_rays(str(step_rays_file))

		# rotate rays (for TVAM)
		if current_angle_rad != 0.0 or rotation_angle_rad != 0.0:
			engine.rotate_reset_rays(rotation_axis, current_angle_rad)
		current_angle_rad += rotation_angle_rad

		# optics solve
		engine.reset_absorbed_power()
		engine.compute_volumetric_absorption()

		# cure solve
		curing.step()

		# write outputs
		simulation_time += cfg.common.optics.optical_dt
		step_index += 1

		should_capture = capture_count > 0 and simulation_time + 1e-12 >= next_capture_time
		if should_capture:
			curing.write_snapshot()
			collection_writer.record_snapshot(simulation_time)
			next_capture_time += capture_interval

		now = time_module.time()
		should_report = (now >= next_report_wall_time) or (step_index == optical_steps)
		if should_report:
			absorbed_power = engine.get_absorbed_power()
			elapsed = now - step_start_time
			print(
				f"step {step_index:03d}/{optical_steps} | "
				f"t = {simulation_time:.3f} s | "
				f"max(absorbed power) = {absorbed_power.max():.4e} | "
				f"{curing.report_suffix()} | "
				f"rays = {step_rays_file.name} | "
				f"wall = {elapsed:.2f} s"
			)
			while next_report_wall_time <= now:
				next_report_wall_time += report_interval

	curing.write_snapshot()
	collection_writer.record_snapshot(simulation_time)

	total_elapsed = time_module.time() - total_start_time
	print("\nSimulation complete")
	print(f"Output written to: {cfg.common.paths.output}")
	print(f"Time collection written to: {collection_writer.pvd_path}")
	print(f"Total exposure time: {simulation_time:.3f} s")
	print(f"Total wall time: {total_elapsed:.2f} s")


def main() -> None:
	args = parse_args()
	try:
		config_path = args.config.resolve()
		run_simulation(config_path)
	except (ValueError, RuntimeError, FileNotFoundError) as exc:
		raise SystemExit(f"Invalid configuration or runtime setup: {exc}") from exc


if __name__ == "__main__":
	main()
