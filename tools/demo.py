"""Small reproducibility exercise, using only synthetic observations."""
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from random import Random
from statistics import mean


def run(root):
    now = datetime.now(timezone.utc)
    folder = root / "outputs" / "demo" / now.strftime("%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    seed = 42
    rng = Random(seed)
    values = [rng.randint(0, 100) for _ in range(20)]
    data = ("synthetic_value\n" + "".join(f"{v}\n" for v in values)).encode()
    (folder / "synthetic.csv").write_bytes(data)
    report = {
        "purpose": "Synthetic workflow test only. No research evidence.",
        "utc": now.isoformat(), "python": platform.python_version(),
        "command": "python research.py demo", "seed": seed,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_sha256": hashlib.sha256(data).hexdigest(),
        "count": len(values), "mean": mean(values),
    }
    (folder / "run.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return folder
