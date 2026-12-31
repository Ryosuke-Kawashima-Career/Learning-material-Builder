from pathlib import Path
import re
import shutil
import sys

if len(sys.argv) != 2 or not re.fullmatch(r"[0-9]{3}-[a-z][a-z0-9-]*", sys.argv[1]):
    sys.exit("Use python scripts/new_spec.py 003-price-filter")
dev = Path(__file__).resolve().parents[1] / "dev"
target = dev / "specs" / sys.argv[1]
if list(target.parent.glob(target.name[:4] + "*")):
    sys.exit("Spec number already used")
target.mkdir()
(target / "context").mkdir()
for name in ("requirements.md", "design.md", "tasks.md", "acceptance.md"):
    shutil.copyfile(dev / "templates" / name, target / name)
print(target)
