from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
for spec in (root / "dev/specs").iterdir():
    if spec.is_dir():
        for name in ("requirements", "design", "tasks", "acceptance"):
            path = spec / (name + ".md")
            if not path.is_file() or not path.read_text(encoding="utf8").strip():
                sys.exit(f"Missing or empty {path}")
for args in (["unittest", "discover", "-s", "tests", "-v"], ["evals.run"]):
    subprocess.run([sys.executable, "-m", *args], cwd=root, check=True)
