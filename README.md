<div align="center">
  <img src="assets/icon-256.png" width="160" alt="加封项目图标：红色皇冠蜡封徽章">
</div>

# 加封 · Jiafeng

[English](README.en.md)

**当前状态：半成品实验项目，已暂停。** 仓库里只有可行性调研文档和合成样本探针，没有产品程序、安装包或可用界面；预留内测版本 `0.0.1`、首个正式版 `0.1.0`，均未发布。

加封是一个面向 Windows 的**文件追溯水印**实验项目：在保留原有内容与正常使用能力的前提下，让经过本机的支持文件自动携带可离线读取、可验证的机器码记录。创意来源是公开研究中的文件标记思路（参考样本为红星 OS），本项目独立做技术验证，与相关系统没有关联。

- **北极星：尽可能兼容一切文件的追溯方案。** 成功依据是：明确支持范围内的文件经过本机时，自动留下可读取、可验证的机器码记录，同时保留原有内容与可用性。
- **红线：不触碰隐私，不损坏文件原本完整性。** 处理全程在本机完成，不联网、不采集；允许文件字节与哈希变化，但正文、像素或音视频内容须保持可用。

## 目前做到哪一步

| 部分 | 状态 |
|---|---|
| 红星 OS 文件标记的公开资料调研、格式与系统机制查证 | 已完成，见 [可行性报告](docs/feasibility.md) |
| 合成样本探针：PNG／JPEG／DOCX／AVI 写入、独立读取与撤销 | 已完成（每类单个样本） |
| NTFS 附加数据流（ADS）与普通 ZIP 传递对比 | 已完成 |
| 自有进程 `CopyFileW` IAT Hook 探针 | 已完成 |
| Bern v0.5.1 官方 Windows CLI 下载校验与 `doctor` 前置检测 | 已完成 |
| 真实机器码、签名与内容绑定协议 | 未实现，仅有方案 |
| 后台服务、自动扫描、跨进程 Hook、Bern 原生界面、CLI／MCP | 未实现 |
| 文件系统 minifilter 驱动 | 未实现，仅调研与环境核查 |
| 安装包、发行、界面截图 | 无 |

## 已验证的结论

完整证据保存在 [docs/evidence](docs/evidence) 的 4 份 JSON 摘要中，原理与来源见 [可行性报告](docs/feasibility.md)。所有实验只使用合成文件和演示值 `synthetic-device-A`，不读取真实设备信息，不修改真实用户文件。

- **Rust 探针**：启用 `-D warnings` 编译、链接并运行通过；Rust 写入 PNG `tEXt` 块、JPEG `COM` 段与 NTFS ADS，Python 负责独立读取和 DOCX／AVI 实验。
- **PNG**：新增 `JiafengProof` 文本块后像素完全相同；移除新增块后与原始文件逐字节一致。
- **JPEG**：新增 `COM` 段后解码像素相同、未重编码；移除后逐字节还原。
- **DOCX**：通过标准自定义属性（`docProps/custom.xml` 及 OPC 关系、内容类型）写入，ZIP CRC、正文与原内容部件检查通过；Word／WPS 实际打开未测。
- **AVI**：对简单 AVI 1.0 样本追加 `JUNK` 块并更新 RIFF 长度，三帧解码结果一致、原主体与索引字节不变、可逐字节撤销；样本为 MJPEG、无音轨。
- **传递与清除**：普通 ZIP 往返保留四种内嵌文件；ADS 不改默认数据流且标记可读，但经普通 ZIP 传递会丢失；PNG 不带元数据重编码后像素仍相同，标记却会消失，说明这类标记可被清除。
- **复制 Hook**：在自有单线程测试进程中修改自身 `CopyFileW` 导入槽，命中 2 次；复制内容、失败返回值与 `GetLastError` 均保留，直接读写会绕过 Hook，子进程不受影响，恢复导入槽后不再命中。尚未与标记写入联动，也未做跨进程部署。
- **Bern**：核对官方 Windows x64 CLI 发行附件 SHA-256 一致，版本输出为 `bern 0.5.1`，`doctor` 的 Rust 与 Windows 两项前置检测通过；未完整编译或启动原生 GUI 应用。
- **驱动与身份**：仅完成 FltMgr、USN、目录通知、C2PA 等资料查证和限定范围的构建环境检查；没有驱动构建／加载、真实机器码算法或读前留痕的成功证据。

## 已知限制

- 可读取不等于不可清除：元数据可被清理、重编码或另存丢弃；普通 ZIP 传递会丢 ADS。
- 离线记录只说明写入设备曾签发该记录，不能自动获知未运行本工具的设备和完整传播路线。
- 尚未证明真实硬件身份、签名验真、自动目录处理、Word／WPS 实开、大文件与复杂变体兼容、跨平台 UI 或发行包。
- `tools/` 下的脚本是研究探针，不是产品 CLI，也不代表首版能力已经交付。

## 复现验证

维护用探针需要 Windows x64、可链接的 Rust（MSVC）以及安装了 Pillow、OpenCV、NumPy、python-docx 的 Python。这些只是研究依赖，不是应用运行要求；应用本身尚未实现。

在仓库根目录执行，`--temp-root` 指向一个已存在的临时父目录，脚本会在其下新建独立目录保存样本与 `result.json`，不会覆盖或删除已有文件：

```powershell
python tools/verify_feasibility.py --temp-root "$env:TEMP" --rustc rustc
python tools/verify_copy_hook.py --temp-root "$env:TEMP" --rustc rustc
```

Bern 前置检测需要联网下载官方 CLI 并使用 GitHub CLI，不属于产品运行流程：

```powershell
python tools/check_bern_environment.py --temp-root "$env:TEMP" --gh gh
```

各脚本的验证内容与证据边界见 [tools/README.md](tools/README.md)。

## 文档

- [可行性报告](docs/feasibility.md)：红星 OS 样本证据、各格式写入路径、Windows 自动处理机制与资料来源
- [机器码与全自动留痕专项](docs/automatic-tracing.md)：机器码方案、驱动路线与 I/O 时序实验
- [复制 API Hook 专项](docs/copy-hook.md)：Hook 入口、实测结果与实施顺序
- 证据摘要：[可行性](docs/evidence/feasibility-2026-12-09.json)、[Bern](docs/evidence/bern-2026-12-09.json)、[自动留痕调研](docs/evidence/automatic-research-2026-12-09.json)、[复制 Hook](docs/evidence/copy-hook-2026-12-09.json)
- [验证脚本说明](tools/README.md)
- [发布清单](发布清单.md)：发行范围与验收草稿，当前没有发行包

## 目录结构

```text
.
├─ assets/          项目图标（icon.png 原图，另附 256／128 px）
├─ docs/            调研报告与专项方案
│  └─ evidence/     机器可读的验证结果摘要
├─ tools/           合成样本探针与复现脚本（Rust／Python）
├─ 发布清单.md       拟交付范围、打包原则与验收草稿
├─ LICENSE          Apache License 2.0
├─ README.md        中文说明
└─ README.en.md     English README
```

## 许可

自有代码与文档采用 [Apache License 2.0](LICENSE)。

调研中另行安装并调用的第三方工具不随本仓库分发，许可归各自权利人所有：Pillow、OpenCV、NumPy、python-docx 等 Python 包按其各自许可使用；[Bern](https://github.com/AimesSoft/Bern) v0.5.1 为 MIT 许可，仅作为 UI 框架候选核查，未随仓库分发。文档中引用的规范、论文与文章归各自权利人所有。

## Community

- [Linux.Do](https://linux.do) — 本项目非常认可 LinuxDo 社区！
