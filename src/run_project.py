"""Run on the existing NYU Dataproc master. Creates only our fresh project paths."""

import csv, hashlib, json, os, platform, random, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
EV = ROOT / "evidence"
SCRATCH = Path("/tmp/jw10014_retail_20261213")
RAW = SCRATCH / "raw"
OWNER = os.environ.get("USER", "")
assert OWNER == "jw10014_nyu_edu", "Use the intended account"
BASE = "/user/" + OWNER + "/dominicks_rebuild/20261213_v1"
EV.mkdir(exist_ok=True)
history = (
    json.loads((EV / "run_status.json").read_text()) if (EV / "run_status.json").exists() else []
)
completed = {x["stage"] for x in history if x["status"] == "SUCCEEDED"}


def record(stage, status, **extra):
    history.append(
        {
            "stage": stage,
            "status": status,
            "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            **extra,
        }
    )
    (EV / "run_status.json").write_text(json.dumps(history, indent=2))
    print("PROJECT_STATUS", json.dumps(history[-1]), flush=True)


def run(cmd, name):
    if name in completed:
        print("RESUME_SKIP", name, flush=True)
        return
    start = time.perf_counter()
    log = EV / (name + ".log")
    if log.exists():
        shutil.copy2(log, EV / (name + ".previous.log"))
    with log.open("w") as f:
        p = subprocess.run([str(x) for x in cmd], stdout=f, stderr=subprocess.STDOUT, cwd=ROOT)
    if p.returncode:
        record(name, "FAILED", returncode=p.returncode)
        raise RuntimeError(name + " failed: " + log.read_text()[-3000:])
    record(name, "SUCCEEDED", wall_seconds=time.perf_counter() - start)


def spark(script, args, executors=2, event=True, local=False):
    cmd = [
        "spark-submit",
        "--master",
        "local[2]" if local else "yarn",
        "--deploy-mode",
        "client",
        "--driver-memory",
        "3g",
        "--conf",
        "spark.dynamicAllocation.enabled=false",
    ]
    if not local:
        cmd += [
            "--num-executors",
            str(executors),
            "--executor-cores",
            "2",
            "--executor-memory",
            "4g",
        ]
    if event:
        cmd += [
            "--conf",
            "spark.eventLog.enabled=true",
            "--conf",
            "spark.eventLog.compress=false",
            "--conf",
            "spark.eventLog.dir=hdfs://" + BASE + "/events",
        ]
    else:
        cmd += ["--conf", "spark.eventLog.enabled=false"]
    return cmd + [str(SRC / script)] + args


def main():
    (EV / "environment.json").write_text(
        json.dumps(
            {
                "user": OWNER,
                "host": platform.node(),
                "python": sys.version,
                "hdfs_base": BASE,
                "tmp_free": shutil.disk_usage("/tmp").free,
                "home_free": shutil.disk_usage(ROOT).free,
            },
            indent=2,
        )
    )
    run(["python3", SRC / "acquire.py", "--out", RAW], "acquisition_verified")
    shutil.copy2(RAW / "source_manifest.json", EV / "source_manifest.json")
    # HDFS output path is unique. Do not replace earlier successful evidence.
    if "full_yarn" not in completed:
        assert (
            subprocess.run(["hdfs", "dfs", "-test", "-e", BASE + "/full"]).returncode != 0
        ), "Output already exists"
    run(["hdfs", "dfs", "-mkdir", "-p", BASE + "/raw", BASE + "/events"], "hdfs_directories")
    run(
        [
            "hdfs",
            "dfs",
            "-put",
            *[str(RAW / x) for x in ["wsdr.csv", "wcoo.csv", "upcsdr.csv", "upccoo.csv"]],
            BASE + "/raw/",
        ],
        "hdfs_ingest",
    )
    run(["python3", SRC / "fixtures.py", "make", SCRATCH / "fixture_raw"], "fixture_created")
    run(
        spark(
            "retail.py",
            [
                "--raw",
                (SCRATCH / "fixture_raw").as_uri(),
                "--out",
                (SCRATCH / "fixture_output_v2").as_uri(),
                "--evidence",
                str(EV / "fixture"),
                "--shuffle",
                "4",
            ],
            local=True,
            event=False,
        ),
        "fixture_spark",
    )
    run(["python3", SRC / "fixtures.py", "check", EV / "fixture"], "fixture_checked")
    run(
        [
            "python3",
            SRC / "validate.py",
            "--raw",
            SCRATCH / "fixture_raw",
            "--evidence",
            EV / "fixture",
        ],
        "fixture_independent",
    )
    sample = SCRATCH / "sample_raw"
    sample.mkdir(exist_ok=True)
    for name in ["wsdr.csv", "wcoo.csv"]:
        with (RAW / name).open("rb") as f, (sample / name).open("wb") as out:
            for _, line in zip(range(10001), f):
                out.write(line)
    for name in ["upcsdr.csv", "upccoo.csv"]:
        shutil.copy2(RAW / name, sample / name)
    run(
        spark(
            "retail.py",
            [
                "--raw",
                sample.as_uri(),
                "--out",
                (SCRATCH / "sample_output").as_uri(),
                "--evidence",
                str(EV / "sample"),
                "--shuffle",
                "8",
            ],
            local=True,
            event=False,
        ),
        "sample_spark",
    )
    run(
        ["python3", SRC / "validate.py", "--raw", sample, "--evidence", EV / "sample"],
        "sample_independent",
    )
    run(
        spark(
            "retail.py",
            [
                "--raw",
                "hdfs://" + BASE + "/raw",
                "--out",
                "hdfs://" + BASE + "/full",
                "--evidence",
                str(EV / "full"),
            ],
        ),
        "full_yarn",
    )
    run(spark("demo.py", ["--curated", "hdfs://" + BASE + "/full/curated"]), "demo_rehearsal")
    # Fresh application per trial; allocation order randomized independently per round.
    order = []
    rng = random.Random(6513)
    for round_no in range(1, 4):
        configs = [1, 2, 4]
        rng.shuffle(configs)
        for n in configs:
            order.append({"round": round_no, "executors": n})
    (EV / "benchmark_order.json").write_text(json.dumps(order, indent=2))
    checks = []
    for i, cfg in enumerate(order, 1):
        name = f'benchmark_{i:02d}_{cfg["executors"]}exec'
        run(
            spark(
                "retail.py",
                [
                    "--mode",
                    "benchmark",
                    "--benchmark-source",
                    "raw",
                    "--raw",
                    "hdfs://" + BASE + "/raw",
                    "--evidence",
                    str(EV / name),
                ],
                cfg["executors"],
            ),
            name,
        )
        result = json.loads((EV / name / "benchmark.json").read_text())
        result.update(cfg, sequence=i)
        checks.append(result)
        assert (
            result["checksums"] == checks[0]["checksums"]
        ), "Benchmark results changed across allocations"
        (EV / "benchmark_results.json").write_text(json.dumps(checks, indent=2))
    for command, name in [
        (["hdfs", "dfs", "-du", "-h", BASE + "/full"], "hdfs_output_sizes"),
        (["hdfs", "dfs", "-ls", "-R", BASE + "/full/curated"], "parquet_files"),
    ]:
        run(command, name)
    record("complete", "SUCCEEDED", benchmarks=len(checks), hdfs_base=BASE)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        record("project", "FAILED", error=repr(e))
        raise
