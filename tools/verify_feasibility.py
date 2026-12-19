"""Generate private-data-free fixtures; independently check metadata feasibility.

Requires the maintainer's Python with Pillow, OpenCV, numpy and python-docx,
plus rustc/MSVC. These are research tools, not proposed runtime dependencies.
All generated files go into a fresh directory below --temp-root; nothing is deleted.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
import zlib

import cv2
from docx import Document
import numpy as np
from PIL import Image


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def png_chunks(data):
    pos = 8
    while pos < len(data):
        size = struct.unpack_from(">I", data, pos)[0]
        end = pos + size + 12
        kind, payload = data[pos + 4:pos + 8], data[pos + 8:end - 4]
        require(end <= len(data), "PNG truncated")
        require(zlib.crc32(kind + payload) == struct.unpack_from(">I", data, end - 4)[0], "PNG CRC")
        yield kind, payload, data[pos:end]
        pos = end


def avi_frames(path):
    capture = cv2.VideoCapture(str(path))
    require(capture.isOpened(), "AVI decoder unavailable")
    frames = []
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frames.append(sha(frame.tobytes()))
    finally:
        capture.release()
    return frames


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--temp-root", type=Path, required=True)
    parser.add_argument("--rustc", required=True)
    args = parser.parse_args()
    require(args.temp_root.is_dir(), "existing temp parent required")
    root = Path(tempfile.mkdtemp(prefix="jiafeng-feasibility-", dir=args.temp_root))
    binary = root / "research_probe.exe"
    subprocess.run([args.rustc, "--edition=2021", "-D", "warnings", str(Path(__file__).with_name("research_probe.rs")), "-o", str(binary)], check=True)
    result = {"date": "2026-12-09", "scope": "synthetic fixtures only; not application acceptance", "checks": {"rust_compile": True}}
    checks = result["checks"]

    image = Image.new("RGB", (32, 24))
    image.putdata([((i * 13) % 256, (i * 7) % 256, (i * 3) % 256) for i in range(32 * 24)])
    source_hashes = {}
    for extension, mode in (("png", "png"), ("jpg", "jpeg")):
        source, marked = root / f"source.{extension}", root / f"marked.{extension}"
        image.save(source)
        original = source.read_bytes()
        source_hashes[source] = sha(original)
        subprocess.run([str(binary), mode, str(source), str(marked)], check=True)
        data = marked.read_bytes()
        require(original != data, f"{mode}: no actual file change")
        with Image.open(source) as before, Image.open(marked) as after:
            after.load()
            require(before.mode == after.mode and before.size == after.size and before.tobytes() == after.tobytes(), f"{mode}: decoded pixels differ")
            if mode == "png":
                marker = after.info.get("JiafengProof", "")
            else:
                marker = after.info.get("comment", b"").decode("ascii")
        require("synthetic-device-A" in marker, f"{mode}: independent extraction failed")
        if mode == "png":
            chunks = list(png_chunks(data))
            restored = data[:8] + b"".join(raw for kind, payload, raw in chunks if not (kind == b"tEXt" and payload.startswith(b"JiafengProof\0")))
            # Re-encode pixels without metadata: same pixels, watermark disappears.
            with Image.open(marked) as decoded:
                clean = Image.frombytes(decoded.mode, decoded.size, decoded.tobytes())
            output = io.BytesIO()
            clean.save(output, format="PNG")
            require(b"JiafengProof" not in output.getvalue(), "PNG metadata stripping failed")
            with Image.open(io.BytesIO(output.getvalue())) as stripped:
                require(stripped.tobytes() == image.tobytes(), "PNG strip changed pixels")
            checks["png_same_pixels_after_marker_removal"] = True
        else:
            pos = 2
            while data[pos:pos + 2] != b"\xff\xda":
                size = struct.unpack_from(">H", data, pos + 2)[0]
                end = pos + 2 + size
                if data[pos:pos + 2] == b"\xff\xfe" and data[pos + 4:end].startswith(b"JiafengProof:"):
                    break
                pos = end
            restored = data[:pos] + data[end:]
        require(restored == original, f"{mode}: byte restoration failed")
        checks[f"{mode}_changed_bytes_same_pixels_marker_read_exact_undo"] = True

    # Standard OOXML custom properties; never overwrite guessed ZIP padding.
    source, marked = root / "source.docx", root / "marked.docx"
    doc = Document()
    doc.add_paragraph("Synthetic provenance sample: no personal data.")
    doc.save(source)
    source_hashes[source] = sha(source.read_bytes())
    with zipfile.ZipFile(source) as archive:
        original_parts = {name: archive.read(name) for name in archive.namelist()}
    parts = dict(original_parts)
    rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
    custom_ns = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
    type_ns = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
    content_ns = "http://schemas.openxmlformats.org/package/2006/content-types"
    properties = ET.Element(f"{{{custom_ns}}}Properties")
    prop = ET.SubElement(properties, f"{{{custom_ns}}}property", {"fmtid": "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}", "pid": "2", "name": "JiafengProof"})
    ET.SubElement(prop, f"{{{type_ns}}}lpwstr").text = "synthetic-device-A"
    parts["docProps/custom.xml"] = ET.tostring(properties, encoding="utf-8", xml_declaration=True)
    rels = ET.fromstring(parts["_rels/.rels"])
    ET.SubElement(rels, f"{{{rel_ns}}}Relationship", {"Id": "rIdJiafengProof", "Type": "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties", "Target": "docProps/custom.xml"})
    parts["_rels/.rels"] = ET.tostring(rels, encoding="utf-8", xml_declaration=True)
    types = ET.fromstring(parts["[Content_Types].xml"])
    ET.SubElement(types, f"{{{content_ns}}}Override", {"PartName": "/docProps/custom.xml", "ContentType": "application/vnd.openxmlformats-officedocument.custom-properties+xml"})
    parts["[Content_Types].xml"] = ET.tostring(types, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(marked, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    with zipfile.ZipFile(marked) as archive:
        require(archive.testzip() is None, "DOCX ZIP CRC failed")
        custom = ET.fromstring(archive.read("docProps/custom.xml"))
        require(custom.find(f".//{{{type_ns}}}lpwstr").text == "synthetic-device-A", "DOCX marker extraction failed")
        for name, data in original_parts.items():
            if name not in ("_rels/.rels", "[Content_Types].xml"):
                require(archive.read(name) == data, f"DOCX original part changed: {name}")
    require(Document(marked).paragraphs[0].text == doc.paragraphs[0].text, "DOCX text changed")
    require(marked.read_bytes() != source.read_bytes(), "DOCX bytes unchanged")
    checks["docx_custom_property_original_content_parts_and_text_preserved"] = True
    checks["docx_word_wps_gui_validated"] = False

    # AVI 1.0 only: add top-level JUNK after existing chunks, update RIFF size.
    source, marked = root / "source.avi", root / "marked.avi"
    writer = cv2.VideoWriter(str(source), cv2.VideoWriter_fourcc(*"MJPG"), 5, (32, 24))
    require(writer.isOpened(), "AVI encoder unavailable")
    try:
        for value in (20, 80, 140):
            writer.write(np.full((24, 32, 3), value, dtype=np.uint8))
    finally:
        writer.release()
    original = source.read_bytes()
    source_hashes[source] = sha(original)
    require(original[:4] == b"RIFF" and original[8:12] == b"AVI ", "not AVI")
    require(struct.unpack_from("<I", original, 4)[0] == len(original) - 8, "not simple AVI 1.0")
    payload = b"JiafengProof:synthetic-device-A"
    extra = b"JUNK" + struct.pack("<I", len(payload)) + payload + b"\0" * (len(payload) % 2)
    marked.write_bytes(original[:4] + struct.pack("<I", len(original) + len(extra) - 8) + original[8:] + extra)
    frames = avi_frames(source)
    require(len(frames) == 3 and frames == avi_frames(marked), "AVI frame mismatch")
    data = marked.read_bytes()
    require(data[8:len(original)] == original[8:], "AVI original body/index changed")
    require(data[:4] + original[4:8] + data[8:len(original)] == original, "AVI undo mismatch")
    checks["avi_1_0_three_frames_identical_original_body_preserved_exact_undo"] = True

    with zipfile.ZipFile(root / "embedded-transfer.zip", "x") as archive:
        for extension in ("png", "jpg", "docx", "avi"):
            path = root / f"marked.{extension}"
            archive.write(path, path.name)
    with zipfile.ZipFile(root / "embedded-transfer.zip") as archive:
        for extension in ("png", "jpg", "docx", "avi"):
            name = f"marked.{extension}"
            require(archive.read(name) == (root / name).read_bytes(), f"embedded ZIP transfer changed {extension}")
    checks["ordinary_zip_roundtrip_preserves_all_four_embedded_files"] = True

    # ADS is independent of file format, but ordinary ZIP transfers omit it.
    base = root / "ads-source.bin"
    base.write_bytes(b"Synthetic arbitrary binary\0\xff")
    original = base.read_bytes()
    subprocess.run([str(binary), "ads", str(base)], check=True)
    require(base.read_bytes() == original, "ADS changed default stream")
    require(b"synthetic-device-A" in Path(str(base) + ":JiafengProof").read_bytes(), "ADS missing")
    with zipfile.ZipFile(root / "transfer.zip", "x") as archive:
        archive.write(base, "transferred.bin")
    with zipfile.ZipFile(root / "transfer.zip") as archive:
        archive.extract("transferred.bin", root)
    require((root / "transferred.bin").read_bytes() == original, "ZIP transfer content changed")
    require(not Path(str(root / "transferred.bin") + ":JiafengProof").exists(), "unexpected ADS transfer")
    checks["ads_default_stream_unchanged_marker_readable"] = True
    checks["ordinary_python_zip_transfer_loses_ads"] = True
    for path, digest in source_hashes.items():
        require(sha(path.read_bytes()) == digest, f"source changed: {path.name}")
    checks["all_four_original_fixtures_unmodified"] = True
    result["artifact_directory"] = str(root)
    (root / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
