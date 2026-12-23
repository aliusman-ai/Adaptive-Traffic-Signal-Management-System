"""Check the project example without replacing either project file."""
from .inputs import Scenario
from .mars import REFERENCE_REPORT, ROOT, run
from .parser import verify_report


def main():
    result = run(Scenario.read(ROOT / "traffic.txt"))
    print(result.console)
    verify_report(result.simulation, REFERENCE_REPORT.read_text(encoding="ascii"))
    print("PASS - MARS console matches the generated report and examples/step7-report.txt")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError) as exc:
        raise SystemExit(f"Integration failed: {exc}") from exc
