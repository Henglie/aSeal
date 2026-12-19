"""Check a pinned Bern release in a fresh temp directory; no global installation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

TAG = "v0.5.1"
ASSET = "bern-x86_64-pc-windows-msvc.zip"
SHA256 = "85f0f7f00b47fc985ba2b74a20a968f627826e5093aef2710ec7012ff95402ba"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--temp-root", type=Path, required=True)
    parser.add_argument("--gh", required=True)
    args = parser.parse_args()
    if not args.temp_root.is_dir():
        raise RuntimeError("existing temporary parent required")
    root = Path(tempfile.mkdtemp(prefix="jiafeng-bern-", dir=args.temp_root))
    subprocess.run([args.gh, "release", "download", TAG, "--repo", "AimesSoft/Bern", "--pattern", ASSET, "--dir", str(root)], check=True, timeout=120)
    digest = hashlib.sha256((root / ASSET).read_bytes()).hexdigest()
    if digest != SHA256:
        raise RuntimeError("release asset digest mismatch")
    # Extract only the executable, not arbitrary archive member paths.
    with zipfile.ZipFile(root / ASSET) as archive:
        members = [name for name in archive.namelist() if Path(name).name.lower() == "bern.exe"]
        if len(members) != 1:
            raise RuntimeError("expected exactly one bern.exe")
        binary = root / "bern.exe"
        with binary.open("xb") as output:
            output.write(archive.read(members[0]))
    outputs = {}
    for command in ("--version", "doctor"):
        completed = subprocess.run([str(binary), command], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        text = re.sub(r"\x1b\[[0-9;]*m", "", completed.stdout + completed.stderr)
        outputs[command] = {"exit_code": completed.returncode, "output": text.strip()}
    result = {"date": "2026-12-09", "release": TAG, "asset": ASSET, "sha256": digest, "scope": "CLI version and doctor only; native app not built", "commands": outputs, "artifact_directory": str(root)}
    (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
