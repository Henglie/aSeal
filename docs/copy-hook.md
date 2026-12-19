# 加封 · 复制 API Hook 与尽力自动留痕

更新：2026-12-09。项目已按用户要求暂停，以下方案留存参考。已明确内容不变、机器码、全自动、尽力交付；无法加封时放行原有操作、记录未完成状态，不要求百分百覆盖或以强制留痕门禁作为首版前置条件。

## 结论

**可以 Hook Windows 复制 API，而且本机已运行 Rust 小型验证。** 当前合理路线是“复制 Hook + 后台服务自动扫描／文件变化处理”，组合扩大常用路径的覆盖。minifilter 保留为后续工程增强，不作为所有首版功能开工的门槛。

不存在一个替换后便覆盖所有程序、所有复制与所有文件访问的唯一 Windows 用户态复制函数。Hook 通常作用于目标进程地址空间；覆盖多少程序，取决于实际部署、入口和调用路径。

## Hook 什么

| 入口 | 价值 | 边界 |
|---|---|---|
| `CopyFileW`／`CopyFileExW`／`CopyFile2` | 提供源、目标及复制完成状态，适合复制前后协调留痕 | 不承诺这些函数相互委托；每个入口单独验证 |
| Shell `IFileOperation` | 提供复制、移动、重命名等 Shell 操作语义及结果 | `Advise` 是特定操作对象的通知，不是自动订阅全系统资源管理器操作；具体 Explorer 调用路径需实测 |
| 普通文件读写、内存映射、应用另存、解压／下载 | 解释仅 Hook CopyFile 系列为何仍会漏 | 由后台扫描、文件变化处理与后续接入补足 |
| 文件系统 minifilter | 后续扩大系统级观察范围 | 另需 WDK、驱动验证和签名；本轮不因此停止用户态交付 |

IAT Hook 修改某个模块的导入槽；inline detour 修改进程中目标函数入口，覆盖语义不同。微软 Detours 提供 MIT 许可的 API 插桩实现，可作为 Rust FFI 候选。当前探针只用 IAT，不冒称完成 Detours 集成或跨进程部署。

## 本机实际验证

代码：[Rust 探针](../tools/copy_hook_probe.rs)、[编译执行脚本](../tools/verify_copy_hook.py)。结果：[JSON 摘要](evidence/copy-hook-2026-12-09.json)。

- 在自有、单线程测试进程中修改自身 `CopyFileW` 导入槽：调用被拦截。
- 调用原函数后，复制文件内容一致。
- 原函数复制不存在的文件时，失败返回值与 `GetLastError` 保持一致。
- 显式打开源／目标并读写复制：不经过这个 `CopyFileW` Hook。
- 启动未安装 Hook 的子进程调用 `CopyFileW`：复制成功，不触发父进程 Hook。
- 恢复导入槽后正常复制，Hook 命中数不再增加。

编译启用 `-D warnings`。标记写入尚未与 Hook 连通；当前证明的是复制 API 可拦截及其覆盖边界，不是完整自动留痕产品。未验证资源管理器、CopyFileExW／CopyFile2、跨进程部署或受保护进程。

## 当前实施顺序

1. **共享处理核心：** 将机器码、四格式适配、内容校验与幂等做成 Rust 核心，由后台任务调用。
2. **全自动底座：** 启动／新卷自动扫描，文件变化后稳定性检查与重试；无需用户逐个选文件。文件占用、只读、超时均放行并记未完成。
3. **复制路径增强：** 将 CopyFile 系列通知与处理核心连通，验证常用复制路径及实际宿主；尽力在适用 API 返回前完成目标加封，同时保持原 API 的结果、错误码、取消和进度语义。
4. **完整界面与入口：** Bern 管理状态，CLI／MCP 共用处理核心；后台继续运行。按实际命中路径报告覆盖，不伪造通用覆盖率。
5. **覆盖补强：** 根据真实漏标样本评估 Shell 路径、更多进程与 minifilter，保留原研究和待办。

Hook 负责提供及时的操作时机，格式核心负责安全改写。回调保持轻量，交给服务做有界处理；服务超时或不可达则继续原操作。避免递归进入自身 Hook，保持多线程生命周期与卸载一致。

复制目标在原复制成功后更适合进行尽力加封；源文件仍由自动扫描／适用的复制前处理留下记录。目标只读或被其他程序抢占时，不影响原复制成功结果。读前加封可提升存活率，但现阶段不作为无条件门禁。

## 验收口径

- 正常样本自动留下机器码，内容和文件可用性保留。
- 常用复制路径分别记录已测命中、未命中和失败；已有样本的漏标作为改进依据。
- 自定义读写、其他进程或特殊文件未覆盖时诚实报告，不用单进程 Hook 成功代替全系统验证。
- 失败放行、后台重试、幂等与恢复是产品行为，不再询问是否阻止文件访问。

## 来源

- Microsoft：[CopyFileW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-copyfilew)、[CopyFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-copyfileexw)、[CopyFile2](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-copyfile2)。
- Microsoft：[IFileOperation](https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-ifileoperation)、[ReadFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile)。
- Microsoft：[Detours README／MIT 许可](https://github.com/microsoft/Detours)。仅核查作为候选，未引入库或声明生产兼容。

访问与实测日期均为 2026-12-09。
