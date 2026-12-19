<div align="center">
  <img src="assets/icon-256.png" width="160" alt="Jiafeng project icon: a red crown wax-seal badge">
</div>

# Jiafeng

[简体中文](README.md)

**Status: half-finished experimental project, paused.** This repository contains only feasibility research documents and probes on synthetic samples. There is no product program, installer or usable interface yet; the reserved versions `0.0.1` (internal test) and `0.1.0` (first stable) have not been released.

Jiafeng is a Windows-oriented **file traceability watermark** experiment: keep a file's original content and normal usability while letting supported files automatically carry an offline-readable, verifiable machine-code record when they pass through a machine. The idea comes from publicly documented file-marking research (reference samples from Red Star OS); this project is an independent technical study and is not affiliated with that system.

- **North star: a traceability scheme that is as compatible with as many files as possible.** Success means that, for files in the explicitly supported scope, passing through the machine automatically leaves a readable, verifiable machine-code record while the original content and usability are preserved.
- **Red lines: do not touch privacy, do not damage the file's original integrity.** All processing stays local with no network access or data collection. File bytes and hashes may change, but text, pixels, audio and video content must remain usable.

## Where things stand

| Area | Status |
|---|---|
| Public research on Red Star OS file marking; format and OS mechanism review | Done; see the [feasibility report](docs/feasibility.md) (Chinese) |
| Synthetic-sample probes: write, independently read and undo markers in PNG / JPEG / DOCX / AVI | Done (one sample per format) |
| NTFS alternate data stream (ADS) versus ordinary ZIP transfer | Done |
| Own-process `CopyFileW` IAT hook probe | Done |
| Official Bern v0.5.1 Windows CLI download check and `doctor` prerequisites | Done |
| Real machine code, signing and content-binding protocol | Not implemented; design only |
| Background service, automatic scanning, cross-process hook, Bern native GUI, CLI / MCP | Not implemented |
| File-system minifilter driver | Not implemented; research and environment checks only |
| Installer, release artifacts, UI screenshots | None |

## What has been verified

Full evidence is stored as four JSON summaries in [docs/evidence](docs/evidence); rationale and sources are in the [feasibility report](docs/feasibility.md) (Chinese). All experiments use synthetic files and the demo value `synthetic-device-A`; no real device identifiers are read and no real user files are modified.

- **Rust probe**: compiles, links and runs with `-D warnings`; Rust writes a PNG `tEXt` chunk, a JPEG `COM` segment and an NTFS ADS, while Python performs independent reading plus the DOCX / AVI experiments.
- **PNG**: after adding a `JiafengProof` text chunk, pixels are identical; removing the added chunk restores the original file byte for byte.
- **JPEG**: after adding a `COM` segment, decoded pixels are identical without re-encoding; removal restores the original bytes exactly.
- **DOCX**: written through standard custom properties (`docProps/custom.xml` plus OPC relationships and content type); ZIP CRC, body text and original content parts pass checks. Opening in Word / WPS was not tested.
- **AVI**: on a simple AVI 1.0 sample, a `JUNK` chunk is appended and the RIFF length updated; three decoded frames match, original body and index bytes are unchanged, and the change can be undone byte for byte. The sample is MJPEG without audio.
- **Transfer and removal**: an ordinary ZIP round trip preserves all four embedded files. ADS leaves the default data stream unchanged and the marker readable, but an ordinary ZIP transfer loses it. Re-encoding PNG without metadata keeps pixels identical while the marker disappears, showing such markers can be stripped.
- **Copy hook**: in a self-owned single-threaded test process, patching its own `CopyFileW` import slot intercepted 2 calls; copy content, failure return value and `GetLastError` were preserved, direct read/write bypassed the hook, a child process was unaffected, and restoring the import slot stopped further hits. It is not yet wired to marker writing, and no cross-process deployment was done.
- **Bern**: the official Windows x64 CLI release asset SHA-256 matched, the version output was `bern 0.5.1`, and `doctor` passed the Rust and Windows prerequisites. The native GUI application was not fully built or launched.
- **Driver and identity**: only documentation review (FltMgr, USN, directory notifications, C2PA and related candidates) and scoped build-environment checks were done. There is no successful build or load of a driver, no real machine-code algorithm and no read-before-copy marking evidence.

## Known limitations

- Readable does not mean tamper-proof: metadata can be stripped, dropped by re-encoding or lost on "save as", and ADS is lost through ordinary ZIP transfer.
- An offline record only shows that the writing device issued it; it cannot reveal devices that never ran this tool or the full propagation path.
- Real hardware identity, signature verification, automatic directory processing, opening in Word / WPS, large files and complex variants, cross-platform UI and release packages remain unproven.
- Scripts under `tools/` are research probes, not a product CLI, and do not mean any first-release capability has shipped.

## Reproducing the checks

The maintainer probes require Windows x64, a linkable Rust toolchain (MSVC) and Python with Pillow, OpenCV, NumPy and python-docx installed. These are research dependencies only, not application runtime requirements; the application itself does not exist yet.

Run from the repository root. `--temp-root` must be an existing parent directory; each script creates a fresh directory below it for samples and `result.json`, and never overwrites or deletes existing files:

```powershell
python tools/verify_feasibility.py --temp-root "$env:TEMP" --rustc rustc
python tools/verify_copy_hook.py --temp-root "$env:TEMP" --rustc rustc
```

The Bern prerequisite check downloads the official CLI and needs GitHub CLI; it is not part of any product flow:

```powershell
python tools/check_bern_environment.py --temp-root "$env:TEMP" --gh gh
```

See [tools/README.md](tools/README.md) for what each script covers and its evidence boundaries (Chinese).

## Documentation

- [Feasibility report](docs/feasibility.md) (Chinese): Red Star OS sample evidence, per-format writing paths, Windows automation mechanisms and sources
- [Machine code and fully automatic tracing](docs/automatic-tracing.md) (Chinese): machine-code design, driver route and I/O timing experiments
- [Copy API hook](docs/copy-hook.md) (Chinese): hook entry points, measured results and implementation order
- Evidence summaries: [feasibility](docs/evidence/feasibility-2026-12-09.json), [Bern](docs/evidence/bern-2026-12-09.json), [automatic-tracing research](docs/evidence/automatic-research-2026-12-09.json), [copy hook](docs/evidence/copy-hook-2026-12-09.json)
- [Probe scripts](tools/README.md)
- [Release checklist](发布清单.md) (Chinese): draft scope and acceptance items; no release artifacts exist

## Layout

```text
.
├─ assets/          Project icon (icon.png original, plus 256 / 128 px)
├─ docs/            Research reports and focused studies
│  └─ evidence/     Machine-readable verification summaries
├─ tools/           Synthetic-sample probes and scripts (Rust / Python)
├─ 发布清单.md       Draft release scope, packaging rules and acceptance items
├─ LICENSE          Apache License 2.0
├─ README.md        Chinese README
└─ README.en.md     English README
```

## License

Original code and documents are licensed under the [Apache License 2.0](LICENSE).

Third-party tools installed separately for research are not distributed in this repository and remain under their own licenses: Pillow, OpenCV, NumPy, python-docx and other Python packages are used under their respective licenses; [Bern](https://github.com/AimesSoft/Bern) v0.5.1 is MIT-licensed and was reviewed only as a UI framework candidate, not bundled here. Specifications, papers and articles cited in the documents belong to their respective owners.

## Community

- [Linux.Do](https://linux.do) — this project thinks highly of the LinuxDo community!
