# 加封 · 机器码与全自动留痕专项可行性

更新：2026-12-09。当前定义来源：`AGENTS.md` 中用户追加裁决。项目已暂停；本文件仅为留存技术研究与方案，未验证项不作为已交付能力。

**后续裁决已更新可靠性要求：用户明确“尽力交付”。当前采用失败放行、复制 Hook + 后台自动处理的路线，见 [复制 Hook 专项](copy-hook.md)。本文件保留严格驱动路线研究；读前必定加封和驱动构建不再作为尽力首版的前置门槛。**

## 1. 已明确的产品要求

用户原话：

> 1. 内容上不变，哈希肯定会变呀。
> 2. 签上机器码。
> 3. 全部自动！红星os同款。经过该机器就自动留痕。

据此确定：

- 内容保真允许文件字节、长度、文件哈希变化；格式必须保持可用。
- 标记携带机器码，不用随机安装实例 ID 替代设备标识。
- 发现和写入均为系统级自动处理，包含启动后现有文件、新接入卷及后续文件访问／创建／修改；首版最低对标 DOCX、JPEG、PNG、AVI。
- 目标是原文件自动留下标记，不以手动选文件、指定目录或另存副本替代需求。
- 仍属本地离线工具；硬件字段仅用于生成机器码，不扩展采集账户、位置或传输私人信息。

“全部自动”描述触发方式，不使不可写介质获得写能力，也不让未挂载的加密内容或未知格式可被安全解析。对这些对象需如实显示覆盖和失败状态。

## 2. 结论与工程规模

**Windows 的主动自动发现、访问捕获与支持格式原地加封有明确技术路径：文件系统 minifilter + Rust 后台服务 + Bern 管理界面。** 目录监听、USN、周期扫描仅作补偿层，不能充当“经过就留痕”的唯一核心。

**最严格的成功条件尚未证明：** 对可写、支持、稳定的文件，读取／复制得到的数据已经携带本机记录。需要内核 I/O 时序实验，不能由“能监听打开事件”或之前四格式写入探针推导成功。

项目由原来的小工具体量升级为包含驱动与服务的系统软件。当前最大不确定性：Rust minifilter 工程可用性、并发打开时的安全改写、缓存／内存映射路径、签名分发与故障恢复。

## 3. 候选架构

```text
受管理的已挂载文件系统
   │ 自动扫描发现；文件打开/读取/写入/重命名/映射等事件
   ▼
Windows minifilter (.sys)
   ├─ 文件对象身份、访问代次、轻量状态、有限等待与取消
   ├─ 在允许的 I/O 路径协调“先加封，再交付读取”
   └─ FltMgr 通信端口（受访问控制保护，无网络端口）
             │
             ▼
Rust Windows Service
   ├─ 机器码、签发密钥与记录协议
   ├─ DOCX/JPEG/PNG/AVI 适配器、内容绑定与验签
   ├─ 卷到达/启动补扫、去重队列、重试和恢复日志
   └─ 内容校验、写入、持久化、确认成功
             │ 本地受控命令接口
             ▼
Bern GUI / CLI / MCP stdio
   └─ 状态、覆盖情况、待处理/失败、设置与人工诊断
```

格式解析、ZIP/XML 解包、图片／视频容器处理和密钥操作留在用户态；内核只做必要的文件事件与 I/O 协调。Bern GUI 与后台服务分开运行，界面关闭不停止自动处理。

微软 Scanner 示例 [A1] 已展示“内核找时机 + 用户态工作线程 + 双向回复”的分层，但它检查数据，不是对正在打开的文件安全扩容改写的完整范例。

## 4. 自动发现与实际触发范围

| 入口 | 预期处理 | 验证重点 |
|---|---|---|
| 安装启用／系统启动 | 枚举实际纳管卷，补扫现有支持文件，同时处理在线访问 | 大量扫描有预算；不能把仍在扫描的卷标成全量完成 |
| 插入 U 盘／挂载新卷 | 无需打开文件便发现与加封可写支持对象 | NTFS／FAT32／exFAT 分测、拔盘取消、未完成状态 |
| 打开／读取已有文件 | 检查本机有效记录及当前内容代次，必要时先协调加封 | 不仅是“看到事件”；复制首读数据应包含记录 |
| 新建／下载／软件保存 | 写入中标记 dirty；稳定后加封，新读取者需处理 dirty 状态 | 半文件、临时文件替换、同句柄读写、持续写入 |
| 重命名／硬链接 | 跟随实际文件对象，不因路径变化重复或漏标 | 卷标识 + 文件 ID；不以路径名作为唯一身份 |
| 内存映射／缓存读取 | 单独处理 section／paging／Fast I/O 相关路径 | 不能假设普通 READ 回调覆盖全部读取 |
| 服务重启／驱动重新附加 | 恢复待处理状态、重新核对文件代次，补扫 | 未服务期间已经离开的文件无法事后补写 |

卷枚举和扫描属于用户明确的全自动范围；扩展到远程共享、云占位文件、嵌套压缩包及不属于最低四格式的对象，需要各自适配和证据，不能将“没有观察到事件”算作已覆盖。

## 5. 不能省掉的 I/O 时序实验

### 为什么只在关闭后加封不够

```text
程序打开源文件 → 读出旧数据 → 已经写入副本 → 源文件关闭 → 后台才加封
```

上述路径即使没有丢事件，副本也可能没有机器码，不符合“经过就自动留痕”的强验收。

### 要验证的方向

对尚未交给请求者的适用打开／读路径，按文件对象及内容代次串行协调加封，在确认持久化后允许请求继续。微软预操作回调允许在相应 IRP 路径 pending [A2]，后操作也有完成协调机制 [A3]；这只证明存在协调接口，不证明所有回调均可任意等待或修改文件。

具体限制：

- 高流量 pending 需要取消安全队列及有界资源，不能把所有访问无差别堆进系统工作队列 [A2]。
- paging I/O、非 IRP 操作和受限线程／IRQL 上下文不能套用同一挂起方法；需要按 DDI 契约设计 [A2][A3]。
- `CLEANUP`／`CLOSE` 不能任意返回错误来“强制留痕” [A4]。
- 用户程序已打开文件后，服务再打开它可能遇到 sharing violation；在持锁回调中等待服务，而服务又需要同一锁，会死锁。
- 直接替换已有打开对象背后的路径，不会让已持有句柄自动读取到新对象；不能把“临时文件 + rename”通用于所有在线访问。
- 改动长度和容器头时，必须同时考虑缓存、文件大小查询、内存映射、索引和现存句柄的可见性；不能在一条读取进行中不协调地改写布局。
- 新建文件的写入者若等待自身关闭才能得到标记，不能同时无期限阻塞它自己的读写；连续写入、共享写入与流式转发需单独验收。
- 服务自身 I/O 要有受控的内部处理标记和重入隔离；简单全局“按 PID 放行”不构成完整生命周期机制。

因此第一个驱动原型要证明**稳定文件首次打开 → 自动加封 → 复制副本已带码**，再扩展到修改、缓存、映射和多进程。未通过时，不先承诺全局无遗漏。

## 6. 机器码方案

### 设备身份与签发身份分开

记录至少携带 `machine_code_schema`、`machine_code`、签发公钥标识、内容绑定、前序记录摘要与签名。机器码回答“记录声称经过哪台设备”，签发密钥回答“谁生成此记录”。机器码不是秘密，单独写入或哈希它不能防止伪造身份。

推荐研究起点：

1. 用户态通过 WMI `Win32_ComputerSystemProduct.UUID` 或 `GetSystemFirmwareTable('RSMB', ...)` 获取 SMBIOS System UUID [A5][A6]。
2. 规范化字节序与格式，排除全零、全 FF、已知占位值与取值失败；明确算法版本。
3. 对合法硬件标识作应用域分离后 SHA-256，输出机器码；文件不携带原始 UUID／序列号。
4. 硬件 UUID 不可用时，按版本化策略评估主板等硬件材料；若无可用硬件材料，报 `identity_unavailable`，不能静默换成随机安装 ID。

上述字段与组合仍需真实设备和合成边界验证，尚未实现。优先避免以网卡 MAC、可移除盘或账号名作为主锚；换网卡／插 U 盘不应造成机器码随意改变。需要增加其他字段时先明确稳定性收益和变更语义。

### 必须说明的边界

- 同一硬件重装时，若硬件身份材料不变，机器码应保持一致；丢失签发私钥可能生成新签发身份，不应因此伪称机器换了。
- 主板更换、OEM 重复 UUID、虚拟机克隆、固件修改和硬件伪装可能改变或重复机器码；不能保证绝对唯一、不可伪造。
- 固定应用域前缀不是秘密盐；哈希后的机器码仍可关联文件，不应宣称完全匿名或无法推测来源材料。
- 签名能检验记录和内容绑定，不等于远程硬件证明；自称某机器码的未知签发者不能自动显示为已认证物理设备。
- 多用户自动处理应由服务管理身份密钥，不要求每位用户重新生成一份机器码。可评估服务账户范围 DPAPI + 私有目录 ACL；不能仅因需求是“机器身份”就改用任意本机用户均可解密的 DPAPI machine 范围。

## 7. 不可写与不可见对象

| 情形 | 事实边界 |
|---|---|
| 硬件写保护、真正只读卷、光盘、只读挂载 | 无法向该原件持久写入机器码；驱动不能凭空增加介质写能力 |
| 普通文件只读属性／ACL／独占句柄 | 不等同于物理不可写，但需要合法权限、共享与属性策略；不能默认都能改或都不可改 |
| 未解锁加密卷／加密容器 | 能看到外层不代表能看到内部 DOCX 等；解锁挂载后的覆盖另验 |
| 已有数字签名／校验契约 | 附加标记可能使签名或校验失效；保持内容不变不自动解决该问题 |
| 未适配文件／损坏容器 | 可识别为未覆盖或异常，不盲写；全自动不等于任意尾附 |
| 原始磁盘访问、未受该驱动管理的文件系统、软件未运行时的离线拷贝 | 不在已证明的文件系统留痕路径内 |

只在本机登记一条失败日志，不能冒充文件已携带机器码。ADS／sidecar 也不能自动补足只读原件的便携留痕。

**失败策略已裁决：尽力加封，无法完成则放行并记录未加封。** 以下保留原技术取舍说明：

- 放行访问并记为未加封：保留正常访问，但无法承诺每次经过都留痕。
- 对可控制的受管数据访问返回失败／等待有界重试：更接近留痕门禁，但会使部分文件访问失败；并非所有 I/O 都能这样处理。

当前采用前一种，不把未加封记为成功；后者不是当前交付要求。

## 8. Rust 驱动与开发环境

微软 `windows-drivers-rs` [A7] 提供 WDM／WDF 相关构建与绑定方向，但 README 仍标注早期阶段、不推荐直接生产使用。通用 WDM 支持不能代替 FltMgr minifilter 的完整绑定、INF、链接、回调和生命周期验证。

保留 **Rust + Bern** 要求：首选用 Rust `no_std` 驱动及必要 WDK FFI 验证最小 minifilter。第三方纯 Rust PoC 存在，但例如所查项目已归档并明确不用于生产 [A8]，只能提供可行性线索。若 Rust FltMgr 入口无法达到验收，再提交薄 C 驱动桥的取舍，不能自动把用户选择改成 C/C++ 项目。

本机环境以 env skill 的 `Env.md` 为唯一登记入口。本轮补核标准 Windows Kits，未发现 `fltkernel.h`、`FltMgr.lib`、`Inf2Cat.exe`，现有 SDK 不含 `km`；因此**尚未建立驱动可编译条件**。这不代表其他位置／NuGet／eWDK 全机不存在，亦不影响之前用户态探针和 Bern 前置检测的结果。

官方当前下载文档 [A9] 给出 VS 2026 对应的新 WDK／SDK 路线，并要求 SDK 与 WDK build number 匹配；Rust 驱动库对新组合的兼容还要单独验证，不能认为下载最新套件即可自动通过。

驱动原型应在有恢复点的专用 Windows 测试虚拟机／测试机上加载，配合 Driver Verifier 和内核调试验证。现有虚拟机软件不等于已验证的 Windows 驱动测试客体。本轮没有安装 WDK、构建／加载驱动或启动全盘自动改写。

## 9. 安装与公开分发的新增条件

- 全自动版本需要安装 Windows 服务和 minifilter：一次具备相应权限的部署，后续自动运行；无法继续把“用户双击一个绿色 EXE 就完成所有系统级能力”作为完整交付形态。
- 至少需要服务 EXE、`.sys`、INF、CAT、必要用户态资源与许可；文件名由后续工程决定，不先编造已存在附件。
- 现代 Windows 正常发布需满足内核驱动代码完整性和微软签名渠道要求 [A10]；普通 EXE 的代码签名不代替内核驱动签名。
- 正式公开产品的 minifilter 需要按功能稳定后的流程申请 altitude [A11]；开发测试的值不能冒充本项目已分配的正式值。官方当前说明处理期为 30 个工作日，应纳入发行准备。
- 测试签名产物与普通用户的正式安装包分开。开发者账户、证书／签名渠道和 HLK 等发布条件当前未核实，相关操作不在本轮执行。
- 测试环境的系统签名策略、Secure Boot、恢复点均属实际部署事项，不能为普通用户运行承诺绕过系统保护。

## 10. 严格驱动路线的研究顺序

以下为驱动增强路线，当前首版优先顺序以 [复制 Hook 专项](copy-hook.md#当前实施顺序) 为准。

1. **驱动入口：** 补齐并验证 WDK／SDK、Rust FltMgr 链接、INF 和测试环境；完成仅处理合成目录的可加载／可卸载实验。这是测试阶段，不是将产品缩为指定目录工具。
2. **读前留痕：** 从稳定、可写的 PNG／JPEG 起，证明无需 GUI 点击、首次访问或卷到达自动加封；拷贝第一份副本已携带机器码。
3. **并发与恢复：** 多进程、独占共享、持续写入、映射／缓存、重命名／硬链接、突然拔盘、服务退出、取消和重启；校验无死锁、无内容损坏、状态不虚报。
4. **四格式与跨机：** DOCX／AVI 接入；设备 A 自动写入、设备 B 自动追加，两端离线读取机器码和内容绑定；已存在记录的同一内容代次幂等，不无限追加同机记录。
5. **整机自动覆盖：** 启动补扫、新卷、标准文件管理器复制、命令行复制、Office／图片／播放器真实入口，核验未覆盖与失败策略。
6. **完整交付：** Bern 状态管理、CLI／MCP、本地身份保存、i18n、服务与驱动安装／卸载、正式签名和逐产物验证。

每个阶段只有真实结果通过才解锁相应能力声明。当前仅第 1 阶段之前的资料与环境查证完成，之前格式探针仍是用户态合成样本证据。

## 11. 资料来源

访问日期：2026-12-09。

- **A1** Microsoft：[Scanner minifilter sample](https://github.com/microsoft/Windows-driver-samples/tree/bc620750290b6bd463a8168ade5e54255ab9cac7/filesys/miniFilter/scanner)。源码快照 `bc620750290b6bd463a8168ade5e54255ab9cac7`。
- **A2** Microsoft：[Writing pre-operation callbacks](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/writing-preoperation-callback-routines)、[Pending an I/O operation](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/pending-an-i-o-operation-in-a-preoperation-callback-routine)。
- **A3** Microsoft：[PFLT_POST_OPERATION_CALLBACK](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/fltkernel/nc-fltkernel-pflt_post_operation_callback)。
- **A4** Microsoft：[Completing an I/O operation in a preoperation callback](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/completing-an-i-o-operation-in-a-preoperation-callback-routine)。
- **A5** Microsoft：[Win32_ComputerSystemProduct.UUID](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-computersystemproduct)。
- **A6** Microsoft：[GetSystemFirmwareTable](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemfirmwaretable)。
- **A7** Microsoft：[windows-drivers-rs README](https://github.com/microsoft/windows-drivers-rs/blob/9fc8bd38387493522380ba407fccbe5c68a901d9/README.md)。源码快照 `9fc8bd38387493522380ba407fccbe5c68a901d9`。
- **A8** [SubconsciousCompute/poc-windows-rust-filter](https://github.com/SubconsciousCompute/poc-windows-rust-filter)，查询时已归档、MIT、描述明确仅 PoC；未引入代码或认定其可生产使用。
- **A9** Microsoft：[Download the WDK](https://learn.microsoft.com/en-us/windows-hardware/drivers/download-the-wdk)。工具链路线可能更新，实际安装前按锁定组合复核。
- **A10** Microsoft：[Driver signing policy](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/kernel-mode-code-signing-policy--windows-vista-and-later-)。
- **A11** Microsoft：[Request a filter altitude](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/minifilter-altitude-request)。
- **A12** Microsoft：[User-mode and minifilter communication](https://learn.microsoft.com/en-us/windows-hardware/drivers/ifs/communication-between-user-mode-and-kernel-mode)。
