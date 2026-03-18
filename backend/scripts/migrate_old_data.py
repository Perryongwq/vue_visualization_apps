"""
Copy CT600 dashboard data from ../old_framework into backend/data/.

Why a script?
- The inputs are mostly binary files (xlsx/png), so they should not be created/edited via patches.
- This keeps the new framework self-contained while avoiding committing large datasets.
"""

from __future__ import annotations

import shutil
from pathlib import Path


def _copytree(src: Path, dst: Path) -> tuple[int, int]:
    """
    Copy directory contents recursively.
    Returns (files_copied, dirs_created).
    """
    files = 0
    dirs = 0
    for p in src.rglob("*"):
        rel = p.relative_to(src)
        out = dst / rel
        if p.is_dir():
            if not out.exists():
                out.mkdir(parents=True, exist_ok=True)
                dirs += 1
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
        files += 1
    return files, dirs


def main() -> int:
    here = Path(__file__).resolve()
    backend_dir = here.parents[1]
    repo_root = backend_dir.parents[1]

    old_root = repo_root / "old_framework"
    new_data_root = backend_dir / "data"

    old_results = old_root / "results"
    old_machines = old_root / "machines" / "machines.xlsx"

    new_results = new_data_root / "results"
    new_machines = new_data_root / "machines" / "machines.xlsx"

    if not old_root.exists():
        raise SystemExit(f"old_framework not found at: {old_root}")

    new_results.mkdir(parents=True, exist_ok=True)
    new_machines.parent.mkdir(parents=True, exist_ok=True)

    if not old_results.exists():
        raise SystemExit(f"old results folder not found at: {old_results}")

    files, dirs = _copytree(old_results, new_results)

    if not old_machines.exists():
        print(f"WARNING: machines.xlsx not found at {old_machines} (skipping)")
    else:
        shutil.copy2(old_machines, new_machines)
        files += 1

    print(f"Copied: {files} files, created: {dirs} dirs")
    print(f"New data location: {new_data_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

