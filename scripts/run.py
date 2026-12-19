"""Single command dispatcher; preserve child arguments and exit codes."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = {
    "demo": "lab/demo_v3.py",
    "operator": "lab/operator_v3.py",
    "verify": "scripts/verify_v3_1.py",
    "release": "scripts/verify_release.py",
    "benchmark": "benchmarks/benchmark.py",
    "browser-setup": "scripts/browser_preflight.py",
    "browser-check": "tests/browser_verify.py",
    "verify-v2": "scripts/verify_v2.py",
    "verify-v3-legacy": "scripts/verify_v3.py",
}
def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print("Usage: python scripts/run.py <command> [arguments]\nCommands: " + ", ".join(COMMANDS))
        return 0
    command = "verify" if args[0] == "verify-v3" else args[0]
    if command not in COMMANDS:
        print("Unknown command: " + command, file=sys.stderr)
        return 2
    return subprocess.call([sys.executable, "-B", "-X", "utf8", str(ROOT / COMMANDS[command]), *args[1:]], cwd=ROOT)
if __name__ == "__main__":
    sys.exit(main())
