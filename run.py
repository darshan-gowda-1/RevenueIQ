"""Run a repeatable batch. Optional database and dbt tasks are explicit."""

import argparse, subprocess, os, sys
from pathlib import Path

root = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--train", action="store_true", help="Rebuild statistics and all ML scores"
    )
    p.add_argument(
        "--postgres", action="store_true", help="Refresh riq schema using DATABASE_URL"
    )
    p.add_argument(
        "--dbt",
        action="store_true",
        help="Build warehouse using PG* environment variables",
    )
    p.add_argument("--test", action="store_true")
    args = p.parse_args()
    os.chdir(root)
    os.environ.setdefault("OMP_NUM_THREADS", "3")
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    if args.train:
        with open("output/build.log", "w") as log:
            print("Training. Follow output/build.log for progress.", flush=True)
            subprocess.run(
                [sys.executable, "-u", "pipeline.py"],
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
    for file in ["paired.py", "render.py", "bi.py"] + (
        ["load_sql.py"] if args.postgres else []
    ):
        print("Running", file, flush=True)
        subprocess.run([sys.executable, file], check=True)
    if args.dbt:
        subprocess.run(
            [
                "dbt",
                "build",
                "--project-dir",
                "warehouse",
                "--profiles-dir",
                "warehouse",
            ],
            check=True,
        )
    if args.test:
        subprocess.run([sys.executable, "-m", "pytest", "-q"], check=True)


if __name__ == "__main__":
    main()
