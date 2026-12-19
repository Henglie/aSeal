# 加封 · 文件追溯水印可行性报告

调研日期：2026-12-09。状态：创意项目已暂停，以下为留存的调研结论与首版范围草案，不代表首版实现／验收闭环。用户已明确内容保真、机器码、全自动与尽力交付；原始定义和当前基线分别见 `AGENTS.md`、`PROGRESS.md`。方案见 [复制 Hook 专项](copy-hook.md)，严格驱动研究保留于 [全自动留痕专项](automatic-tracing.md)。

## 1. 结论

**可按尽力模式推进用户态版本，不必等待驱动。** 当前方案为复制 API Hook + Rust 后台自动扫描／文件变化处理 + Bern 管理界面；保留全自动携带机器码的目标，加封失败不阻断原有操作。四格式用户态探针与自有进程 CopyFileW Hook 均有实测证据；完整标记联动和常用程序覆盖仍待实现。

已确认的定义与能力边界：

1. **完整性已明确为内容不变，允许文件哈希变化。** 标记携带机器码，不以随机安装实例替代；触发方式为系统级全自动，不收缩为手动或指定目录工具。
2. **离线机器码记录不等于实时回传。** 参与处理的设备可增加本机记录，但无法报告未运行本工具的设备、位置、持有人或完整传播路线。
3. **可读取不等于不可清除。** 格式元数据能被清理或在另存、转码中丢弃。本次实验已证明 PNG 可以像素完全不变地失去标记。

真正只读介质无法在原件上持久写入，未知／加密格式无法仅凭自动化安全改写；这些对象放行并记为未完成，适用时后台重试。完整后台服务仍需部署，驱动只在引入相应增强时增加安装和签名要求。

Rust 适合共享核心和 Windows 文件操作，本机研究探针已编译运行。用户随后补充的上游为 **AimesSoft/Bern**：MIT 许可、原生 UI 路线与需求匹配；已运行官方 `bern 0.5.1 doctor`，本机 Rust／Windows 构建前置检测通过。完整原生应用编译、启动与发行兼容仍待验证。

## 2. 红星 OS 到底实现了什么

研究基于 ERNW 研究者的一手文章 [S1] 和同年 32C3 演讲字幕 [S2]，限定于其分析的 **Red Star OS Desktop 3.0 样本**，不外推为所有红星版本。

- `scnprc`／`opprc` 配合内核组件运行，扫描和文件打开等动作可触发标记。研究者观察到 U 盘文件在未手动修改正文时被改变，也说明自动触发存在失败情形。
- 2015-07 初步文章观察到 DOCX 某个样本在偏移 80 写入 32 字节，尾部有 ASCII `EOF`。这是**该样本观察结果**，不是所有 DOCX 的合法空闲区。
- 2015-12 演讲进一步确认硬盘序列号经过处理、使用程序内固定 DES 密钥加密并写入文件。不能将这种旧式方案作为新项目的密码学设计。
- 字幕 **00:30:48～00:31:11** 明确确认 DOCX、JPEG、PNG、AVI。代码暗示其他类型；早期文章提及传统 Word、Hangul 和音频，但不足以建立完整、已实测的格式表。
- JPEG／AVI 的旧实现可直接在文件末尾追加；这不能证明任意解析器、格式校验、签名和后续编辑均兼容。

**对加封的实际价值：** 参考「把签发来源随文件携带」与 Windows 上自动处理的体验；采用标准格式扩展位置重新实现。完整复刻红星原标记协议、读取其历史标记，属于另一项互通需求，目前未提出。

## 3. 「尽可能兼容一切文件」的技术拆解

| 层级 | 能做什么 | 核心限制 |
|---|---|---|
| 文件内标准扩展 | 随普通字节复制传递；不依赖原文件系统 | 每类格式单独适配，签名／加密／特殊变体需检测 |
| NTFS ADS | 对任意普通文件附加另一条数据流；默认数据流字节可不变 | 有文件系统和复制工具限制；本次普通 ZIP 不保留 |
| 外置清单／sidecar | 原文件不改，通过哈希关联记录 | 清单需一起传递；只收到文件无法据此恢复标记 |
| 包装容器 | 任意文件作为附件完整封装 | 改变用户直接打开方式与外层格式 |
| 媒体鲁棒盲水印 | 在选定攻击模型下提高重编码等操作后的存活率 | 会修改媒体内容；需格式／算法专研，不覆盖任意文件 |

推荐长期走**格式适配器 + 明确的能力分级**。未知格式先报告不支持或提供另行定义的外置记录，不能静默尾附后宣称全格式支持。北极星是扩大覆盖面，不是首版全格式承诺。

### 各类文件的写入路径

| 类型 | 候选机制 | 可以保留 | 风险与验证负担 |
|---|---|---|---|
| PNG | `tEXt`／`iTXt` 或合法私有 ancillary chunk [S3] | 原图像数据、像素及其他块 | 必须守块顺序与 CRC；APNG、多帧及未知块另验；元数据可清除 |
| JPEG | `COM`，或标准 XMP／应用段 [S4] | 原压缩图像数据、已有元数据；无需重编码 | 渐进式、ICC、Exif 方向、MPF／复合照片内部偏移不能一概照搬 |
| DOCX | 标准 `docProps/custom.xml` 属性及 OPC 关系 [S5] | 正文与其他原部件的内容 | 不猜 ZIP 零字节；检查关系、内容类型、数字签名、加密包；Word／WPS 实开 |
| AVI | RIFF 扩展块，例如自有标识的 `JUNK` 内容 [S6] | 原音视频载荷、索引与时间信息 | 要更新容器长度并处理对齐；大文件、OpenDML、多 RIFF 与外部索引另验 |
| PDF／OOXML 其他类型／MP4 等 | 各自的标准元数据／扩展机制 | 依各格式能力而定 | 本轮只研究方向，没有实测，不自动算已支持 |
| EXE、压缩包、数据库、加密及未知格式 | 先识别签名、校验及结构，单独评估 | 不对不可确认的结构盲写 | 不能因部分软件容忍尾部数据就认为普遍安全 |

即使显示和播放不变，也可能改变签名验证、归档一致性、文件时间等状态。遇到已有签名应进入专门策略，不应将其当成普通元数据文件处理。

## 4. Windows 全自动模式：当前尽力组合

用户已要求「全部自动！红星os同款。经过该机器就自动留痕」。当前目标包括现有卷补扫、新卷到达和后续文件访问／创建／修改；在支持范围内对原文件自动写入。

用户随后明确「只要求尽力交付」，并提出 Hook Windows 复制函数。当前先采用 CopyFile 系列 Hook 与后台扫描／文件变化处理互补；文件占用、只读、服务故障与超时均不额外阻断原操作。具体入口、实测结果和接入顺序见 [复制 Hook 专项](copy-hook.md)。

### 文件系统 minifilter：后续覆盖增强路径

更全面观察／干预系统 I/O 采用文件系统 minifilter [S9] 等系统级能力。驱动与用户态服务通过 FltMgr 通信协调，服务承担格式改写、机器码、内容绑定和签名。真正的关键是**适用文件读取／复制前已经成功加封**，不是关闭后才排队写入。

需要处理共享句柄、IRQL、pending 的适用范围、paging／Fast I/O／内存映射、服务 I/O 重入与断电恢复。驱动存在也不能让不认识的文件格式自动变得可安全写入。详细时序、测试顺序和来源见 [专项 §5](automatic-tracing.md#5-不能省掉的-io-时序实验)。

### 用户态扫描、目录通知与 USN：当前自动处理底座

`ReadDirectoryChangesW` [S7] 或 Rust `notify` [S11] 可捕捉选定目录中的创建、写入、改名等变化，再经稳定性检查处理文件。U 盘到达事件可触发指定目录扫描，但写入权限、拔盘和文件占用均需实际处理。

这些机制属于**最终一致的自动处理**，配合复制 Hook 满足当前尽力自动化方向；下列限制如实计入覆盖结果：

- 目录通知会合并、重复或在缓冲区溢出时丢失，要做重扫补偿。
- 文件正在保存时不能只以一个通知判断内容已稳定；需要防止处理自己的写入事件形成循环。
- 软件以临时文件替换原件、重命名、云同步、网络卷时行为不同，需分别验证。
- 只读打开不等于可可靠观察到的内容变更；LAST_ACCESS 不是完整、即时的打开审计机制。
- NTFS USN 日志 [S8] 可辅助增量恢复，但不是跨文件系统方案，也不提供完整读取历史。

当前工程包含常驻服务、Hook 接入和管理界面；完整跨进程部署与真实程序覆盖待验证。只有采用驱动增强时才需要对应内核签名，不以尚未就绪的 WDK 阻止当前路线。

## 5. 追溯身份与隐私

用户已明确「签上机器码」。本机读取生成机器码所需硬件材料、向文件写入机器码属于当前要求；不扩展成账户、位置等额外信息采集或联网回传。

| 身份方式 | 能说明什么 | 代价 |
|---|---|---|
| 本机生成的签发密钥／安装实例 ID | 哪个签发身份产生记录；本地可映射用户自设设备别名 | 不是硬件身份；复制密钥、重装、丢失映射要有明确语义 |
| 硬件／MachineGuid 等派生指纹 | 按选定规则关联设备特征 | 仍是可关联的假名标识；哈希不自动消除隐私影响，重装／换盘／克隆影响稳定性 |
| 将实际主机信息加密给持有解密密钥者 | 对方可离线读取被封装的系统字段 | 必须收集这些字段；需要明确字段、读取者、密钥备份及泄露后果 |

**当前方案：机器码 + 独立签发身份。** 研究起点为合法 SMBIOS System UUID，经规范化、应用域分离与 SHA-256 生成机器码；必要时评估其他硬件材料。文件不必携带原始序列号、账户名或机器路径。身份材料无效时明确失败，不默默改成随机安装 ID。算法版本、OEM 重复、换板、虚拟机克隆与重装语义见 [专项 §6](automatic-tracing.md#6-机器码方案)。

上述表格保留作为技术比较；其中安装实例／本地别名方案已不作为主方案。机器码和签发公钥均可关联多个文件，哈希不等于匿名；签名不等于不可伪造的硬件证明。

## 6. 推荐协议结构与可信度

候选记录应包含协议版本、格式适配器版本、机器码算法版本、机器码、签发公钥／其标识、随机事件 ID、内容摘要、前序记录摘要、操作类型以及签名。时间如保留，标为本机声明时间；离线时间不能充当可信授时证明。

候选密码学组合：成熟实现的 **SHA-256 + Ed25519**。不要复用红星的硬编码 DES，也不要自创加密／签名算法。签名用于验证记录未改及签发密钥，身份字段加密是另一件事。

必须在正式协议验证时处理：

- **避免自引用哈希：** 摘要不能直接包含它自己。按格式定义“去除本工具所属记录后的内容”或明确的载荷／部件摘要，并签入摘要模式与适配器版本。
- **防移植：** 记录绑定内容，复制其他文件的标记不能被当作当前文件的有效签发。
- **可信公钥：** 自带公钥验签成功只证明密钥持有者签过，不证明其自称的设备身份；与本地已识别／用户信任的签发者分开显示。
- **状态分离：** 无标记、结构损坏、签名错误、内容不匹配、有效但签发者未知，应有不同结果。
- **历史边界：** 前序摘要链能揭示所提供记录间的一些改动；无法单独证明没有删掉整个链、截断、分叉或回放较早的有效版本。需要已保存的可信参照才可判断额外历史状态。
- **密钥保护：** Windows 服务可评估其服务账户范围 DPAPI [S12] 与私有目录 ACL，备份迁移另设计；不在源码内置共享私钥，不将私钥明文写盘。机器码不等于应选 DPAPI machine 范围，DPAPI 也不保证对已控制对应账户会话者保密。

本轮没有实现签名协议或真实硬件身份，这些是下一阶段的核心验证，不应由字符串读取实验代替。

## 7. Rust、Bern 与可复用上游

### Rust 核心

候选分层：

```text
Bern GUI / CLI / MCP stdio
                      ↕
Rust 服务：机器码、恢复、补扫、格式适配器与签名核心
                      ↕
复制 Hook + 文件变化处理；后续可接 minifilter 扩大覆盖
```

- 本机已实际编译并执行无第三方依赖的 Rust 研究探针，证明基本编译链接和 Windows 文件 I/O 可用。
- 生产实现优先复用成熟解析与密码学库，`windows`、`notify`、ZIP/XML、签名库均为候选，具体版本与许可在引入时锁定。
- 大文件采用流式读取／复制；研究探针全量读小样本不代表生产内存策略。
- Bern 文档的 Windows 地板为 Windows 10 2004/build 19041；产品最终下限还取决于文件处理依赖和实测。本机验证不覆盖 x86、ARM64、macOS、Linux 或鸿蒙。
- Rust 内核驱动是新增且独立的验证项：微软 Rust 驱动库仍标注早期阶段，现有桌面 Rust 构建不证明 FltMgr minifilter 可构建。本轮标准 Windows Kits 未发现必需 WDK 文件，详见 [专项 §8](automatic-tracing.md#8-rust-驱动与开发环境)。

### Bern：匹配原生 UI 需求，成熟度需纳入计划

原声明写作 `barn`，用户在研究中补充「https://github.com/AimesSoft/Bern 应该是这个」。以下按 **Bern v0.5.1** [S15] 核查。此前按 `barn` 未定位上游的状态已被此链接澄清，原话保留在项目规则。

| 项目 | 上游事实与本项目判断 |
|---|---|
| 实现路线 | Rust 业务核心和 `ui!` 声明，经编译生成各平台 UI，C ABI／FFI 连核心；默认原生后端无需 WebView |
| Windows | C++/WinRT，WinUI 3 + XAML Islands 双前端；已安装 Windows App Runtime 2 时走 WinUI 3，否则可走系统 XAML。单前端配置有不同运行要求 |
| 桌面与移动 | 文档列出 macOS/iOS/watchOS/tvOS 的 SwiftUI、Linux GTK 4、Android/Wear OS Compose，另有 GPUI 和 Web；未据此认定鸿蒙原生支持 |
| 构建要求 | Rust 1.99+、MSVC、VS 2022+ C++ 工作负载、含 cppwinrt 的 Windows 11 SDK；Windows 目标在 Windows 构建 |
| 许可 | 框架 MIT，与自有代码 Apache-2.0 可组合；实际分发须保留 MIT 及所用组件声明 |
| i18n／主题 | `tr!`、编译期缺译检查、运行时切语言、浅／深／跟随系统和主题色；中文代码使用 `zh-Hans`，需与本项目 `zh` 约定映射；中文缺译回退语义仍需验证 |
| CLI／AI | 自带命令目录、伴随 CLI 和 `SKILL.md`，可复用核心；这不是 MCP 协议实现，仍需 MCP stdio 适配。无 GUI 独立处理 CLI 也需单独验证 |
| 发行形态 | 上游 Windows 默认生成应用目录，含 bootstrapper DLL、资源以及按配置生成的 CLI／Skills；不是天然单 EXE |
| 成熟度 | 仓库自称 early preview，API／声明语法仍会变化；适合固定已验证版本开展新项目，需保留核心与框架边界 |

**本机实测：** 下载官方 Windows x64 CLI，SHA-256 与 GitHub 附件摘要相符，`--version` 为 `bern 0.5.1`，`doctor` 中 Rust 和 Windows WinUI 3 两项通过。见 [Bern 结果摘要](evidence/bern-2026-12-09.json)。这不等于 Bern 应用构建通过。

`doctor` 对 Android 报 SDK 未发现，但本机环境档案已有 SDK，其相关环境发现未配置；Web Rust target 亦未就绪。不能将工具的发现失败写成本机没安装 SDK，也不能因 `doctor` 返回 0 就宣称全平台可用。

**接入重点：** 上游说明首次 Windows 构建的 C++/WinRT 头和预编译头约占 2.4 GB／profile，属构建缓存而非发行包体积。本轮未进行该完整构建。下一阶段以最小界面验证文件选择／拖放、中文路径／输入、高 DPI、长任务进度／取消、昼夜切换与 WinUI 3／Islands 两条路径，再冻结依赖和产物清单。

候选架构可直接对应 Bern 的 protocol／core／ui 三层；文件格式与密码学核心保持普通 Rust，减少 UI 框架更新对核心逻辑的影响。Bern 生成的 C++ 原生桥属于其构建链路，业务语言仍为 Rust。

### C2PA / c2pa-rs：值得复用评估

标准化内容来源记录是最接近的现有方向。C2PA 规范 [S13] 定义签名来源声明、内容绑定、嵌入和外置 Manifest。Rust 上游 `contentauth/c2pa-rs` [S14] 的公开格式表包含 JPEG、PNG、AVI、PDF、MP4 等；README 声明主 crate 为 MIT／Apache-2.0 双许可，依赖仍需逐项核查。

优点：避免重造签名容器与媒体嵌入规范，利于互通；仍不承诺标记不可移除或追踪完整传播链。

限制：SDK 功能不等于规范全部功能；已核查的表未明确列出 DOCX，不能据此保证最低四格式全部覆盖。SDK 的证书信任、可选远程读取、构建体积和实际稳定版本都需要专项验证。本轮核查的是源码快照，不是完整 SDK 编译通过。

建议下一阶段先用 JPEG／PNG 对比“直接标准元数据记录”和“c2pa-rs”的离线验证、依赖与体积，再确定生产核心；这不阻碍先冻结产品追溯语义。源码快照见 S14，不能把主分支能力当成已发布依赖承诺。

## 8. 内容保真与可恢复写入

当前按全自动要求尽力对原文件留痕，复制路径同时尽力处理目标。需要内容校验、受控写入、失败恢复和事务记录；备份不替代原文件标记。占用／映射等不能安全处理时放行和重试，不强行改写；适用的稳定文件可先完成用户态闭环。

- 修改前确认文件类型、权限、占用、签名和加密状态；拒绝不认识的结构。
- 写入后既验证新增记录，也通过独立工具验证内容保真与格式可用性；不能仅靠自己写、自己读。
- ACL、已有 ADS、文件属性、硬链接和符号链接都影响替换行为；不能把文件字节恢复等同于所有文件系统状态恢复。
- 新增记录的精确移除，仅在原内容及其他结构未被后续改写时承诺。复杂 DOCX 重打包会改变 ZIP 编排，删除属性不必然还原原始字节；要逐字节恢复需保留原件或准确逆向数据。
- 如果用户已编辑加封后的文件，不能用旧备份直接覆盖为“撤销”。先识别当前内容状态，避免丢失新编辑。

## 9. 已运行的小型验证

脚本：[复现说明](../tools/README.md)、[Rust 探针](../tools/research_probe.rs)、[独立检查](../tools/verify_feasibility.py)。机器摘要：[结果 JSON](evidence/feasibility-2026-12-09.json)。原始输出及临时目录定位保存在内部 `PROGRESS.md`。

使用完全合成的文件与 `synthetic-device-A`，不读取设备标识，不修改真实用户文件。

| 验证 | 实测结果 | 证据范围 |
|---|---|---|
| Rust 编译链接 | 通过，启用 `-D warnings` | Windows 本机研究探针 |
| Bern v0.5.1 CLI／doctor | 版本及发布附件摘要符合；Rust／Windows 前置检测通过 | 未完整编译或启动原生 GUI 应用 |
| PNG 标记／独立读取 | 通过，像素相同，移除新增块后原始字节恢复 | 一个 RGB 静态样本；CRC 亦检查 |
| JPEG 标记／独立读取 | 通过，解码像素相同，移除新增 COM 后原始字节恢复 | 一个基线 JPEG 样本；未重编码 |
| DOCX 标记 | ZIP CRC、XML 标记读取、正文、原内容部件检查通过 | python-docx 读取；Word／WPS GUI 未测 |
| AVI 标记 | 三帧解码相同、原主体／索引字节不变、可逆 | 一个 MJPEG 简单 AVI 1.0 样本，无音轨 |
| 四种内嵌文件 ZIP 传递 | 往返字节一致 | 本次 Python 普通 ZIP 路径，非所有传输工具 |
| 任意二进制 ADS | 默认数据流字节不变，ADS 标记可读 | 本机支持该特性的卷 |
| ADS 普通 ZIP 传递 | 标记丢失，默认数据流完整 | 证明 ADS 不能充当唯一便携追溯层 |
| PNG 元数据清理 | 标记消失，像素仍完全相同 | 直接证明该类标记不抗清洗 |

**未达到产品验收。** 这些结果证明插入路径与限制，不证明设备身份可信、自动处理可靠、所有格式变体兼容、真实应用打开成功或发行包可用。

新增驱动研究只完成资料及限定范围的环境核查，见 [摘要](evidence/automatic-research-2026-12-09.json)。没有驱动构建／加载、真实机器码算法或读取前留痕的成功证据。

新增 [CopyFileW Hook 结果](evidence/copy-hook-2026-12-09.json)：自有进程 IAT 拦截、复制内容／失败错误码保留、手写读写绕过、子进程不受影响及恢复均实测通过。没有据此声明完整标记联动或全系统覆盖。

## 10. 首版要求与实施顺序

用户追加的三项裁决均归入同一 `0.0.1`，不另行升版；以驱动和服务的实际规模安排工程。

### 首版需求

- Windows 下 DOCX、JPEG、PNG、AVI 四类的识别、加封、读取、验证；格式变体边界逐项列明。
- 携带本机机器码与签发记录，保留内容绑定与可信度分级；不能以明文标识冒称验真。
- 全自动尽力发现与留痕，复制 Hook／文件变化处理、任务状态、真实取消与失败恢复；失败放行并记录。
- 原生中文 GUI、zh/en 地基，CLI 与 MCP stdio 共用同一核心。
- 本地离线设置、服务身份保存、后台服务／Hook 部署与状态管理；驱动按覆盖改进需求研究。

### 关键路径

1. 将机器码、格式适配、内容绑定与幂等接成用户态核心。
2. 建立启动／新卷自动扫描与文件变化处理，失败放行并重试。
3. 将复制 Hook 接入核心，验证实际常用宿主、原件／目标标记与 API 语义；逐入口记录覆盖。
4. 完善 Bern 状态界面／CLI／MCP、设置、i18n 和服务管理，完成真实格式与跨机样本测试。
5. 按漏标证据补强 Shell／更多进程或 minifilter；引入驱动时再完成 WDK、签名、altitude 与实包要求。

全自动触发、机器码和内容保真保留，可靠性按尽力交付。逐样本改进覆盖，不以绝对门禁阻止可运行版本，也不把鲁棒盲水印或全格式内嵌当作已经证明。

## 11. 已明确项与剩余裁决

完整性、机器码和全自动均已由用户明确，不重复提问。UI 上游为 Bern。

失败策略也已按“尽力交付”确定：放行原有访问／复制，记录未加封与重试状态，不再重复要求用户选择阻断策略。

英文品牌、图标和最终架构矩阵可在不影响上述研究结论的情况下继续确定。

## 12. 资料来源

全部于 2026-12-09 访问。标准／平台文档用于证明扩展与 API 存在，不代替本项目兼容验收。

- **S1** ERNW / Florian Grunow，2015-07-16：[RedStar OS Watermarking](https://insinuator.net/2015/07/redstar-os-watermarking/)。早期样本观察，部分身份和算法判断当时仍是猜测。
- **S2** Florian Grunow / Niklaus Schiess，32C3，2015-12-27：[Lifting the Fog on Red Star OS](https://media.ccc.de/v/32c3-7174-lifting_the_fog_on_red_star_os)，[英文字幕](https://cdn.media.ccc.de/congress/2015/32c3-7174-en-de-Lifting_the_Fog_on_Red_Star_OS.en.srt)。约 00:29:07 设备序列号，00:30:01 写入方式，00:30:48 已验证类型。
- **S3** W3C：[PNG 第三版规范](https://www.w3.org/TR/2025/REC-png-3-20250624/)，§5 块结构、§11.3.3 文本、§14 编辑器。
- **S4** ExifTool：[JPEG Tags](https://exiftool.org/TagNames/JPEG.html)，COM、APP/XMP、MPF 等位置与既有用途。
- **S5** Microsoft：[Set a custom property in a word processing document](https://learn.microsoft.com/en-us/office/open-xml/word/how-to-set-a-custom-property-in-a-word-processing-document)。
- **S6** Microsoft：[AVI RIFF File Reference](https://learn.microsoft.com/en-us/windows/win32/directshow/avi-riff-file-reference)，RIFF 长度、对齐、索引、JUNK；文档说明未覆盖完整 OpenDML 扩展。
- **S7** Microsoft：[ReadDirectoryChangesW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-readdirectorychangesw)，溢出和重扫要求。
- **S8** Microsoft：[Change Journals](https://learn.microsoft.com/en-us/windows/win32/fileio/change-journals)。
- **S9** Microsoft：[About File System Filter Drivers](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/about-file-system-filter-drivers)。
- **S10** Microsoft：[File Streams](https://learn.microsoft.com/en-us/windows/win32/fileio/file-streams)，命名数据流、时间及共享状态。
- **S11** `notify`：[库文档与已知问题](https://docs.rs/notify/latest/notify/)。采用前需锁具体依赖版本；此处未声称本项目集成完成。
- **S12** Microsoft：[CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)，用户／机器范围与可迁移性边界。
- **S13** C2PA：[固定 2.2 版技术规范](https://c2pa.org/specifications/specifications/2.2/specs/C2PA_Specification.html)，§9 内容绑定、§11 嵌入与外置、§14 信任、附录 A。采用固定文档研究概念，不宣称这是最新版本。
- **S14** `contentauth/c2pa-rs`，核查快照 `f0d70a49047ba68f91c10914ffa2b656cd25979e`：[README](https://github.com/contentauth/c2pa-rs/blob/f0d70a49047ba68f91c10914ffa2b656cd25979e/README.md)、[格式表](https://github.com/contentauth/c2pa-rs/blob/f0d70a49047ba68f91c10914ffa2b656cd25979e/docs/supported-formats.md)。主分支快照，不是已采用的稳定发行依赖。
- **S15** AimesSoft/Bern，`v0.5.1`，核查时主分支快照 `7ea2942b910ed2a1c5c227e67a807cca2d1754dc`：[发行页](https://github.com/AimesSoft/Bern/releases/tag/v0.5.1)、[README](https://github.com/AimesSoft/Bern/blob/v0.5.1/README.md)、[Windows 指南](https://github.com/AimesSoft/Bern/blob/v0.5.1/Docs/Platforms/Windows.md)、[CLI／Skills](https://github.com/AimesSoft/Bern/blob/v0.5.1/Docs/Guides/App-CLI-and-Skills.md)、[i18n／主题](https://github.com/AimesSoft/Bern/blob/v0.5.1/Docs/Guides/Localization-and-Styling.md)、[MIT 许可](https://github.com/AimesSoft/Bern/blob/v0.5.1/LICENSE)。正式应用依赖尚未锁定，当前仅锁定研究所用 CLI 附件。
