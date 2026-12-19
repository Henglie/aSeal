"""Compile and run the self-contained CopyFileW hook research probe."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--temp-root", type=Path, required=True)
    parser.add_argument("--rustc", required=True)
    args = parser.parse_args()
    if not args.temp_root.is_dir():
        raise RuntimeError("existing temporary parent required")
    root = Path(tempfile.mkdtemp(prefix="jiafeng-copy-hook-", dir=args.temp_root))
    binary = root / "copy_hook_probe.exe"
    subprocess.run([args.rustc, "--edition=2021", "-D", "warnings", str(Path(__file__).with_name("copy_hook_probe.rs")), "-o", str(binary)], check=True)
    completed = subprocess.run([str(binary), str(root)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True)
    result = {"date": "2026-12-09", "checks": json.loads(completed.stdout), "artifact_directory": str(root)}
    (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
