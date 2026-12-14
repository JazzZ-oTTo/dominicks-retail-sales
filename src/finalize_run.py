"""Wait for the measured jobs, then verify originals and collect execution evidence."""

import json, subprocess, time
from pathlib import Path

root = Path(__file__).resolve().parent.parent
ev = root / "evidence"
deadline = time.monotonic() + 5400
while time.monotonic() < deadline:
    state = json.loads((ev / "run_status.json").read_text())
    if state[-1]["stage"] == "complete" and state[-1]["status"] == "SUCCEEDED":
        break
    time.sleep(15)
else:
    raise TimeoutError("Project did not complete within 90 minutes")
subprocess.run(
    [
        "python3",
        "-u",
        str(root / "src/verify_full.py"),
        "--raw",
        "/tmp/jw10014_retail_20261213/raw",
        "--evidence",
        str(ev / "full"),
    ],
    check=True,
)
subprocess.run(
    ["python3", "-u", str(root / "src/collect_evidence.py"), "--root", str(root)], check=True
)
print("FINAL_VERIFICATION_COMPLETE", flush=True)
