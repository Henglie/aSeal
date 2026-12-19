# 可行性验证工具

研究用合成样本探针，不是产品 CLI，也不是完整文件格式实现。

## 验证内容

- Rust 写入 PNG `tEXt`、JPEG `COM` 和 NTFS 附加数据流（ADS）。
- Pillow 独立解码图片、读取标记；比较像素，并检查 PNG／JPEG 去掉新增标记后与原始文件逐字节一致。
- Python 在 DOCX 增加标准自定义属性，ZIP／XML 与 python-docx 检查原内容部件和正文不变。
- Python 为简单 AVI 1.0 增加 `JUNK` 块并更新 RIFF 长度；OpenCV 比较三帧解码结果。
- 普通 ZIP 往返保留四种内嵌文件的全部字节；本次 Python ZIP 传递丢失 ADS。
- PNG 不带元数据重编码后，像素仍相同，但标记消失。

所有标记都是 `synthetic-device-A` 等演示值，不读取真实设备信息。

## 复现

维护环境需要 Windows、支持 ADS 的临时卷、可链接的 Rust/MSVC，以及带 Pillow、OpenCV、numpy、python-docx 的 Python。应用不因本工具而依赖 Python。

在项目根运行，替换解释器和 Rust 路径为实际入口；临时父目录必须已存在：

```powershell
python tools/verify_feasibility.py --temp-root "$env:TEMP" --rustc rustc
```

脚本在临时父目录下创建独立样本目录，输出 `result.json`；不覆盖用户文件，不清理既有样本。每次执行重新编译 Rust 探针，`-D warnings`。

## 证据边界

一个样本通过仅证明该路径可行。Word／WPS GUI、复杂图像、多轨／OpenDML AVI、实际设备信息、签名协议、自动处理、掉电恢复及跨平台 UI 均未由这些探针验证。

`docx_word_wps_gui_validated: false` 是明确的未测项，不是脚本失败。

## Bern 前置条件核查

`check_bern_environment.py` 通过 GitHub CLI 下载固定 `v0.5.1` 的 Windows x64 官方 CLI，核对发布附件 SHA-256，仅提取临时 `bern.exe`，运行版本查询和 `doctor`。不执行安装、建工程或完整 GUI 编译。

```powershell
python tools/check_bern_environment.py --temp-root "$env:TEMP" --gh gh
```

该脚本需要联网下载开发工具，不属于产品运行流程。摘要固定在脚本与证据中；上游换版本时需重新核对。`doctor` 的退出码不代表所有平台通过，应逐项读取状态。

## CopyFileW Hook 验证

`copy_hook_probe.rs` 在自有测试进程中修改自身 IAT 的 `CopyFileW` 导入槽，验证拦截、原复制／错误码保留、手写读写绕过、子进程不受影响和恢复。只处理新临时目录中的合成文件，不包含标记写入或全系统部署。

```powershell
python tools/verify_copy_hook.py --temp-root "$env:TEMP" --rustc rustc
```

无需 WDK 或第三方 Hook 库；脚本以 `-D warnings` 编译 Rust，结果写入新临时目录的 `result.json`。
