"""Grant the two authorized teammates read/traverse access to this project only."""

import json
import os
import pwd
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER = "jw10014_nyu_edu"
USERS = ["dc5902_nyu_edu", "bz3046_nyu_edu"]
BASE = "/user/jw10014_nyu_edu/dominicks_rebuild/20261213_v1"


def run(*args):
    result = subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE)
    return result.stdout


def main():
    assert pwd.getpwuid(os.getuid()).pw_name == OWNER
    identities = {name: pwd.getpwnam(name).pw_uid for name in USERS}
    audit = {"users": identities, "scope": BASE, "before": {}, "after": {}}
    parents = ["/user/" + OWNER, "/user/" + OWNER + "/dominicks_rebuild"]
    for path in parents + [BASE]:
        audit["before"][path] = run("hdfs", "dfs", "-getfacl", path)
    for path in parents:
        run("hdfs", "dfs", "-setfacl", "-m", ",".join("user:" + u + ":--x" for u in USERS), path)
    read_acl = ",".join("user:" + u + ":r-x" for u in USERS)
    run("hdfs", "dfs", "-setfacl", "-R", "-m", read_acl, BASE)
    defaults = ",".join("default:user:" + u + ":r-x" for u in USERS)
    run("hdfs", "dfs", "-setfacl", "-m", defaults, BASE)
    # Share a scoped code copy in HDFS, keeping the private Linux home unchanged.
    with tempfile.TemporaryDirectory(prefix="retail_team_code_") as tmp:
        staging = Path(tmp) / "team_code"
        staging.mkdir()
        for name in ["README.md", "requirements.txt", "run_demo.sh", "DEMO_RUNBOOK_ZH.md"]:
            shutil.copy2(ROOT / name, staging / name)
        shutil.copytree(ROOT / "src", staging / "src", ignore=shutil.ignore_patterns("__pycache__"))
        (staging / "tools").mkdir()
        for name in ["package.json", "package-lock.json"]:
            if (ROOT / "tools" / name).exists():
                shutil.copy2(ROOT / "tools" / name, staging / "tools" / name)
        run("hdfs", "dfs", "-mkdir", "-p", BASE + "/team_code")
        run("hdfs", "dfs", "-put", "-f", *map(str, staging.iterdir()), BASE + "/team_code")
    run("hdfs", "dfs", "-setfacl", "-R", "-m", read_acl, BASE + "/team_code")
    for path in parents + [BASE, BASE + "/full/curated", BASE + "/team_code"]:
        audit["after"][path] = run("hdfs", "dfs", "-getfacl", path)
        for user in USERS:
            expected = "user:" + user + (":--x" if path in parents else ":r-x")
            assert expected in audit["after"][path]
    audit["checked_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    audit["passed"] = True
    audit["verification"] = (
        "Named HDFS ACL entries and masks inspected; not an actual teammate login"
    )
    (ROOT / "evidence/team_access.json").write_text(json.dumps(audit, indent=2))
    print("TEAM_ACCESS_CONFIGURED", json.dumps(identities), flush=True)
    print("TEAM_CODE", BASE + "/team_code", flush=True)


if __name__ == "__main__":
    main()
