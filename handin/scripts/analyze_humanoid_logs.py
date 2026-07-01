#!/usr/bin/env python3
"""Summarize kuavo MuJoCo run logs for the homework report.

The script is intentionally dependency-free so it can run from Windows,
WSL, or inside the Docker container as long as Python 3 is available.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable


ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
ROS_TIME_RE = re.compile(r"\[(?:[A-Z]+ )?\]\[(\d{4}-\d{2}-\d{2})-(\d{2}:\d{2}:\d{2})\]")
RESOURCE_TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


KEYWORDS = {
    "controller_ready": "HumanoidControllerNodelet nodelet initialized",
    "mujoco_version": "MuJoCo version",
    "mujoco_frequency": "Mujoco Frequency",
    "physics_started": "Physics thread started",
    "sensor_synced": "Synced with buffer humanoid_sensors_data_buffer done",
    "rosbag_recording": "Recording to",
    "required_died": "REQUIRED process",
    "shutdown": "Initiating shutdown",
    "clean_done": "done",
}


@dataclass
class ResourceStats:
    snapshots: int = 0
    first_time: str = "-"
    last_time: str = "-"
    duration_s: int | None = None
    max_total_cpu: float = 0.0
    max_cpu_by_command: dict[str, float] = field(default_factory=dict)
    max_mem_by_command: dict[str, float] = field(default_factory=dict)


@dataclass
class RunSummary:
    name: str
    console_path: Path
    resource_path: Path | None
    first_time: str = "-"
    last_time: str = "-"
    duration_s: int | None = None
    lines: int = 0
    warnings: int = 0
    errors: int = 0
    fatals: int = 0
    wbc_errors: int = 0
    update_rate_warnings: int = 0
    cpu_temp_warnings: int = 0
    signals: dict[str, bool] = field(default_factory=dict)
    resource: ResourceStats = field(default_factory=ResourceStats)

    @property
    def observed_duration_s(self) -> int | None:
        return self.resource.duration_s if self.resource.duration_s is not None else self.duration_s

    @property
    def startup_ok(self) -> bool:
        return (
            self.signals.get("controller_ready", False)
            and self.signals.get("mujoco_version", False)
            and self.signals.get("physics_started", False)
        )

    @property
    def status(self) -> str:
        if self.signals.get("required_died", False) or self.fatals:
            return "partial/fail"
        if self.startup_ok:
            return "pass"
        return "partial"


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def parse_ros_times(lines: Iterable[str]) -> tuple[str, str, int | None]:
    times: list[datetime] = []
    for line in lines:
        match = ROS_TIME_RE.search(line)
        if not match:
            continue
        value = f"{match.group(1)} {match.group(2)}"
        try:
            times.append(datetime.strptime(value, "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            pass
    if not times:
        return "-", "-", None
    first = min(times)
    last = max(times)
    return first.strftime("%F %T"), last.strftime("%F %T"), int((last - first).total_seconds())


def parse_resource(path: Path | None) -> ResourceStats:
    stats = ResourceStats()
    if not path or not path.exists():
        return stats

    current_cpu = 0.0
    in_snapshot = False
    snapshot_times: list[datetime] = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if RESOURCE_TIME_RE.match(line):
            if in_snapshot:
                stats.max_total_cpu = max(stats.max_total_cpu, current_cpu)
            stats.snapshots += 1
            try:
                snapshot_times.append(datetime.strptime(line, "%Y-%m-%d %H:%M:%S"))
            except ValueError:
                pass
            current_cpu = 0.0
            in_snapshot = True
            continue
        if line == "---":
            if in_snapshot:
                stats.max_total_cpu = max(stats.max_total_cpu, current_cpu)
            current_cpu = 0.0
            in_snapshot = False
            continue
        parts = line.split()
        if len(parts) < 4 or parts[0] == "PID" or not parts[0].isdigit():
            continue
        command = parts[1]
        try:
            cpu = float(parts[2])
            mem = float(parts[3])
        except ValueError:
            continue
        current_cpu += cpu
        stats.max_cpu_by_command[command] = max(stats.max_cpu_by_command.get(command, 0.0), cpu)
        stats.max_mem_by_command[command] = max(stats.max_mem_by_command.get(command, 0.0), mem)

    if in_snapshot:
        stats.max_total_cpu = max(stats.max_total_cpu, current_cpu)
    if snapshot_times:
        first = min(snapshot_times)
        last = max(snapshot_times)
        stats.first_time = first.strftime("%F %T")
        stats.last_time = last.strftime("%F %T")
        stats.duration_s = int((last - first).total_seconds())
    return stats


def find_resource_file(run_dir: Path) -> Path | None:
    candidates = sorted(run_dir.glob("resource_snapshot*.txt*"))
    return candidates[0] if candidates else None


def parse_run(run_dir: Path) -> RunSummary:
    console = run_dir / "console.log"
    resource_file = find_resource_file(run_dir)
    summary = RunSummary(run_dir.name, console, resource_file)
    text = console.read_text(encoding="utf-8", errors="ignore") if console.exists() else ""
    clean = strip_ansi(text)
    lines = clean.splitlines()
    summary.lines = len(lines)
    summary.first_time, summary.last_time, summary.duration_s = parse_ros_times(lines)
    summary.warnings = len(re.findall(r"\bWARN\b|warning", clean, flags=re.IGNORECASE))
    summary.errors = len(re.findall(r"\bERROR\b|error", clean, flags=re.IGNORECASE))
    summary.fatals = len(re.findall(r"\bFATAL\b|fatal", clean, flags=re.IGNORECASE))
    summary.wbc_errors = clean.count("WBC Cycle time exceeded")
    summary.update_rate_warnings = clean.count("Failed to meet update rate")
    summary.cpu_temp_warnings = clean.count("CPU temperature data is unavailable")
    summary.signals = {name: token in clean for name, token in KEYWORDS.items()}
    summary.resource = parse_resource(resource_file)
    return summary


def format_bool(value: bool) -> str:
    return "yes" if value else "no"


def top_items(items: dict[str, float], limit: int = 3) -> str:
    if not items:
        return "-"
    ranked = sorted(items.items(), key=lambda item: item[1], reverse=True)[:limit]
    return ", ".join(f"{name}:{value:.1f}" for name, value in ranked)


def render_console(summaries: list[RunSummary]) -> str:
    lines: list[str] = []
    lines.append("Kuavo MuJoCo humanoid simulation log summary")
    lines.append("=" * 56)
    lines.append("")
    lines.append("Run overview")
    lines.append("run   status       observed  controller  mujoco  physics  rosbag  required_died")
    for item in summaries:
        duration = f"{item.observed_duration_s}s" if item.observed_duration_s is not None else "-"
        lines.append(
            f"{item.name:<5} {item.status:<12} {duration:<9} "
            f"{format_bool(item.signals.get('controller_ready', False)):<11} "
            f"{format_bool(item.signals.get('mujoco_version', False)):<7} "
            f"{format_bool(item.signals.get('physics_started', False)):<8} "
            f"{format_bool(item.signals.get('rosbag_recording', False)):<7} "
            f"{format_bool(item.signals.get('required_died', False))}"
        )
    lines.append("")
    lines.append("Warnings and errors")
    lines.append("run   warnings  errors  fatal  WBC_exceeded  update_rate_warn  cpu_temp_warn")
    for item in summaries:
        lines.append(
            f"{item.name:<5} {item.warnings:<9} {item.errors:<7} {item.fatals:<6} "
            f"{item.wbc_errors:<13} {item.update_rate_warnings:<17} {item.cpu_temp_warnings}"
        )
    lines.append("")
    lines.append("Resource snapshot peaks")
    lines.append("run   snapshots  span       max_total_cpu  top_cpu(command:percent)             top_mem(command:percent)")
    for item in summaries:
        resource = item.resource
        span = f"{resource.duration_s}s" if resource.duration_s is not None else "-"
        lines.append(
            f"{item.name:<5} {resource.snapshots:<10} {span:<10} {resource.max_total_cpu:<13.1f} "
            f"{top_items(resource.max_cpu_by_command):<32} {top_items(resource.max_mem_by_command)}"
        )
    lines.append("")
    success = sum(1 for item in summaries if item.startup_ok)
    lines.append(f"Startup success: {success}/{len(summaries)} runs reached controller + MuJoCo + physics-start signals.")
    if any(item.signals.get("required_died", False) for item in summaries):
        lines.append("Note: at least one run contains REQUIRED process shutdown, so treat it as partial/failure evidence.")
    if any(item.wbc_errors for item in summaries):
        lines.append("Note: WBC cycle overruns were observed; discuss them as performance stability risk, not startup failure.")
    return "\n".join(lines)


def render_markdown(summaries: list[RunSummary]) -> str:
    lines: list[str] = []
    lines.append("# Kuavo Humanoid Log Analysis")
    lines.append("")
    lines.append("## Run Overview")
    lines.append("")
    lines.append("| Run | Status | Observed Duration | Controller | MuJoCo | Physics | Rosbag | Required Process Died |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in summaries:
        duration = f"{item.observed_duration_s}s" if item.observed_duration_s is not None else "-"
        lines.append(
            f"| {item.name} | {item.status} | {duration} | "
            f"{format_bool(item.signals.get('controller_ready', False))} | "
            f"{format_bool(item.signals.get('mujoco_version', False))} | "
            f"{format_bool(item.signals.get('physics_started', False))} | "
            f"{format_bool(item.signals.get('rosbag_recording', False))} | "
            f"{format_bool(item.signals.get('required_died', False))} |"
        )
    lines.append("")
    lines.append("## Warning And Error Counts")
    lines.append("")
    lines.append("| Run | Warnings | Errors | Fatal | WBC Cycle Overruns | Update Rate Warnings | CPU Temp Warnings |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for item in summaries:
        lines.append(
            f"| {item.name} | {item.warnings} | {item.errors} | {item.fatals} | "
            f"{item.wbc_errors} | {item.update_rate_warnings} | {item.cpu_temp_warnings} |"
        )
    lines.append("")
    lines.append("## Resource Peaks")
    lines.append("")
    lines.append("| Run | Snapshots | Resource Span | Max Total CPU | Top CPU | Top MEM |")
    lines.append("| --- | ---: | ---: | ---: | --- | --- |")
    for item in summaries:
        resource = item.resource
        span = f"{resource.duration_s}s" if resource.duration_s is not None else "-"
        lines.append(
            f"| {item.name} | {resource.snapshots} | {span} | {resource.max_total_cpu:.1f}% | "
            f"{top_items(resource.max_cpu_by_command)} | {top_items(resource.max_mem_by_command)} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze kuavo humanoid run logs.")
    parser.add_argument("log_root", nargs="?", default="humanoid/run1-3", help="Directory containing run1/run2/run3 folders.")
    parser.add_argument("--markdown-out", help="Optional path to write a markdown summary.")
    args = parser.parse_args()

    root = Path(args.log_root)
    run_dirs = sorted(path for path in root.iterdir() if path.is_dir() and path.name.lower().startswith("run"))
    if not run_dirs:
        raise SystemExit(f"No run directories found under {root}")

    summaries = [parse_run(path) for path in run_dirs]
    print(render_console(summaries))
    if args.markdown_out:
        out = Path(args.markdown_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_markdown(summaries), encoding="utf-8")
        print(f"\nMarkdown summary written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
