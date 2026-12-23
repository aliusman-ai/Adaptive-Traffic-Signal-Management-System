"""Execute the existing Step 7 instructions with private input/output files."""
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .inputs import Scenario
from .parser import Simulation, parse_console, verify_report

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "AdaptiveTrafficSystem.asm"
JAR = ROOT / "tools" / "Mars4_5.jar"
REFERENCE_REPORT = ROOT / "examples" / "step7-report.txt"


@dataclass
class Run:
    scenario: Scenario
    simulation: Simulation
    console: str
    report: str
    stderr: str


def run(scenario: Scenario, timeout: float = 30) -> Run:
    if not JAR.is_file():
        raise FileNotFoundError(f"Missing MARS simulator: {JAR}")
    source = SOURCE.read_bytes()
    # Only redirect the two data paths and the printed report location.
    if source.count(b"./traffic.txt") != 1 or source.count(b"./report.txt") != 2:
        raise ValueError("Step 7 file paths changed. Check the MARS working directory.")
    with TemporaryDirectory(prefix="traffic-") as folder:
        work = Path(folder)
        scenario.write(work / "traffic.txt")
        local_source = source.replace(b"./traffic.txt", b"traffic.txt").replace(b"./report.txt", b"report.txt")
        (work / SOURCE.name).write_bytes(local_source)
        command = ["java", "-Djava.awt.headless=true", "-jar", str(JAR),
                   "nc", "ae1", "se2", SOURCE.name]
        try:
            result = subprocess.run(command, cwd=work, capture_output=True, text=True,
                                    errors="replace", timeout=timeout)
        except FileNotFoundError as exc:
            raise RuntimeError("Java executable not found on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"MARS timed out after {timeout} seconds") from exc
        report_path = work / "report.txt"
        if result.returncode or "ERROR:" in result.stdout or not report_path.is_file():
            raise RuntimeError(f"MARS failed (exit {result.returncode})\n{result.stdout}\n{result.stderr}")
        report = report_path.read_text(encoding="ascii")

    simulation = parse_console(result.stdout)
    verify_report(simulation, report)
    if tuple(simulation.initial.values()) != scenario.initial:
        raise ValueError("MARS initial queues differ from input")
    for cycle, expected in zip(simulation.cycles, scenario.cycles, strict=True):
        if (cycle.arrivals != sum(expected.counts)
                or tuple(cycle.emergency_arrivals.values()) != expected.flags):
            raise ValueError(f"Cycle {cycle.number} arrivals differ from input")
    return Run(scenario, simulation, result.stdout, report, result.stderr)
