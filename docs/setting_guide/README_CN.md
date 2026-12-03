# COMSOL MCP 设置指南

适用于 COMSOL MCP `0.7.8` 和设置 schema `1.3.0`。

普通用户优先使用设置界面，不需要手工编辑 JSON。直接修改 `settings.json` 的方式仍然
保留，适合开发者、获得用户明确授权的 agent、批量安装、自动部署，以及界面无法打开时
的恢复。两种方式修改的是同一份设置，不会为 Codex、Claude、opencode 或其他 agent
各建一份文件。

保存设置后，必须重启 Codex 或当前使用 MCP 的客户端，新设置才会生效。

## 打开设置界面

可以直接告诉 agent“打开 COMSOL MCP 设置”，agent 会调用：

```text
settings.start
```

也可以在 Windows 命令行中运行：

```powershell
comsol-mcp-settings
comsol-mcp-settings --settings-path "D:\settings\settings.json"
comsol-mcp-settings --settings-path "D:\settings\settings.json" --validate-only
```

这个可执行文件会直接启动 GUI，不要求也不会启动 MCP stdio host、COMSOL 或 Java。
用 `--settings-path` 把它绑定到 MCP client 实际使用的同一设置文件。`--validate-only`
只验证 package、设置目标、GUI runtime 和快捷方式前提，不导入 Tk，也不写文件。

“关于”页提供明确的“创建桌面快捷方式”和“移除桌面快捷方式”操作。等价命令为：

```powershell
comsol-mcp-settings --settings-path "D:\settings\settings.json" --create-desktop-shortcut
comsol-mcp-settings --settings-path "D:\settings\settings.json" --shortcut-status
comsol-mcp-settings --settings-path "D:\settings\settings.json" --remove-desktop-shortcut
```

每用户快捷方式固定命名为 `COMSOL MCP Settings.lnk`，并持续绑定创建时的准确设置文件。
安装、部署、MCP 启动、`settings.start`、首次打开、“保存”和“应用”都不会自动创建它。
同名快捷方式若已过期或属于其他程序，只有用户在 GUI 中确认，或在创建命令中明确追加
`--replace-existing-shortcut` 后才会替换。移除操作只删除本应用拥有的快捷方式，并保留
外来或损坏的桌面项目。

从仓库源码或解压后的源码分发包运行时，也可以使用根目录手动启动器：

```powershell
.\Open_Settings_GUI.ps1
.\Open_Settings_GUI.ps1 -PythonPath "D:\path\to\python.exe"
.\Open_Settings_GUI.ps1 -PythonPath "D:\path\to\python.exe" -SettingsPath "D:\settings\settings.json"
.\Open_Settings_GUI.ps1 -ValidateOnly
```

未指定 `-PythonPath` 时，脚本依次检查当前虚拟环境、`comsol-mcp-settings` 所在环境、
`PATH` 中的 `python.exe`，以及 Windows Python launcher 提供的 CPython 3.14。明确指定的
`-SettingsPath` 必须是绝对文件路径，而且父目录必须已经存在。`-ValidateOnly` 只验证
Python、package import 和可选 settings 定位器，输出不含路径的 JSON receipt。它不会创建
settings 文件、打开 Tk 或启动 COMSOL。

打开设置界面不会启动 COMSOL，也不会开始计算。agent 打开界面后应暂停，让用户完成设置，
不能同时在后台修改同一份 JSON。

第一次使用安装版时，界面会先询问是否创建设置。只有用户确认后，才会创建：

```text
%LOCALAPPDATA%\comsol_mcp\settings.json
%LOCALAPPDATA%\comsol_mcp\models

%PROGRAMDATA%\comsol_mcp\runtime
%PROGRAMDATA%\comsol_mcp\artifacts
```

前两个位置允许 Windows 用户名中出现中文。后两个位置用于运行记录、锁和正式产物，必须
只含 ASCII 字符，所以默认放在通常不含中文的 `%PROGRAMDATA%`。可选功能的目录不会自动
创建。

如果还没有设置 COMSOL 路径，界面会直接打开 `COMSOL/Java` 页，并尝试查找本机的
COMSOL 6.4 和它自带的 Java：

- 只找到一个可用安装时，路径会填入输入框，但不会自动保存。
- 没有找到时，输入框保持空白，不会编造一个默认路径，也不会报错打断使用。
- 找到多个安装时，由用户选择，界面不会猜测。
- 安装或移动 COMSOL 后，可以点击“自动检测”重新查找。
- 也可以点击“浏览”手动选择目录。

## 设置界面怎么用

每个选项旁边都会显示它在 JSON 中的完整名称。路径选项带有例子，也可以用“浏览”选择。

- “应用”：检查并保存，窗口继续保持打开。
- “保存并退出”：检查并保存，然后关闭窗口。
- “取消”：直接关闭，不保存本次修改。
- 输入不合要求时，该项会标红，而且不能保存。
- 修改任何会影响 MCP 的选项后，界面会提醒需要重启。
- 自动找到 COMSOL 或 Java 时，只显示持续可见的重启提示，不会一打开就弹出重启窗口。
- 切换界面语言不会丢失尚未保存的内容，也不会跳回其他页面。
- 调整界面大小会立即预览。一般选择“跟随 Windows 显示设置”。需要固定大小时可选
  100%、125%、150% 或 200%。
- `profile.name` 下方的说明会随选择变化，直接说明该 profile 能做什么、适合什么情况，
  以及何时不应选择。

### “MCP 连接方式”页

“MCP 连接方式”页决定 agent 客户端如何连接服务器。

1. `传输模式` 选择“Python 直连”或“Rust shim”。本页的检查全部通过后，`确认切换传输方式`
   才保存所选的模式。
2. `Python 解释器` 指定运行服务器的解释器。`使用本窗口所在的解释器` 填入运行设置窗口的
   那个解释器。
3. `独立程序路径` 和 `SHA-256 校验` 指定启动器及其发布的摘要。`从 GitHub 发布版本获取`
   读取已安装版本对应的发布信息，并把该文件与发布资产比对。`下载` 把发布的启动器下载到
   工作文件目录内的 `launcher` 文件夹，仅在没有匹配文件时可用。`校验程序` 计算文件的
   哈希并读取它的版本。
4. 按钮下方的一行说明 SHA-256 的来源：GitHub 发布版本，或手动输入。
5. `当前状态` 显示已保存的模式、已验证的运行宿主，以及启动器将使用的发现清单。
   `立即生成` 在下次启动之前先生成清单。
6. `更新客户端配置…` 打开一个窗口，列出 Codex CLI、Claude Code、Zcode CLI 和 DSH web
   profile 的配置文件。窗口显示把每个 COMSOL MCP 条目统一到唯一入口所需的改动。
   `应用（先备份）` 只询问一次，并在编辑前把备份写到每个文件旁。文件仍与写入时一致的
   情况下，`恢复上次的备份` 还原最新的备份。

三个操作示例：

1. **首次选择**。`传输模式` 选 `Rust shim`。点 `使用本窗口所在的解释器` 填入 `Python 解释器`。
   `独立程序路径` 填启动器的路径，点 `从 GitHub 发布版本获取`：文件就是发布资产时，
   `SHA-256 校验` 自动填入发布的摘要；没有匹配文件时 `下载` 才可用，点它把发布的启动器下载到
   工作文件目录内的 `launcher` 文件夹，路径和 SHA-256 随之填入，程序自动校验通过。按钮下方
   写明 SHA-256 的来源：GitHub 发布版本，或手动输入。页内检查全部通过后，点
   `确认切换传输方式`。然后打开 `更新客户端配置…`，看清每个文件的改动，点 `应用（先备份）`。
   这一步只做一次，之后不用再编辑客户端配置。打开客户端，它拿到所选 profile 的完整工具目录。
2. **点 × 重开**。工具目录加载后，或第一次调用返回后，点 × 关闭客户端，再立即打开。新连接
   复用同一个运行目录，加载工具目录，调用成功。关窗后、再次打开之前，“MCP 连接方式”页的
   `当前状态` 说明上一个主机做过什么：关窗前只加载过工具目录时，显示“该主机只应答过发现
   请求，下次启动会自行恢复这条记录”；调用过工具时，显示“该主机启动过 worker，worker 已随
   它结束，下次启动会自行恢复这条记录”。`检查并恢复…` 显示同一个主机的记录，在“机器核实到
   的结果”下写明“上一个主机没有留下任何进程。下次启动会自行恢复这条记录”。下次启动自行
   恢复这条记录，并在新记录里写明恢复情况。
3. **占用后重试**。另一个客户端正在使用同一个运行目录时，新启动的启动器拒绝启动。诊断信息以
   `[admission_domain_busy]` 开头，说明哪个宿主仍在运行，并提示正常关闭它的客户端后重试。
   正常关闭占用的客户端，或用客户端自己的重连功能重新连接，调用成功。客户端异常退出后留下
   记录时，`检查并恢复…` 显示上一个主机、它启动过什么、机器核实到了什么，以及仍能归属到
   它的进程。先自行结束这些进程，再点 `立即恢复`；它只询问一次，先归档记录，再将其移除。

同一份设置一次只能打开一个编辑窗口。再次打开时会提示已有窗口正在使用。设置窗口打开
期间，如果其他程序改了同一文件，当前窗口会停止保存，避免互相覆盖。

语言选项显示语言自称名和保存值：

```text
English (en)
简体中文 (zh-cn)
繁體中文 (zh-tw)
```

旧设置中的 `zh_CN` 和 `zh_TW` 仍能读取，保存时会改为 `zh-cn` 和 `zh-tw`。

## 设置文件在哪里

程序按下面顺序寻找设置：

1. `COMSOL_MCP_SETTINGS_PATH` 指定的绝对文件。
2. 从源码运行时，仓库根目录的 `settings.json`。
3. 安装版的 `%LOCALAPPDATA%\comsol_mcp\settings.json`。
4. 安装包内的只读模板，它只用于第一次创建设置。

设置界面不会写入 `site-packages`。设置文件本身可以位于中文路径，但必须是普通文件，路径
中不能经过符号链接或 junction。

文件必须使用 UTF-8 编码，只包含一个 JSON 对象，不能有重复 key，大小不能超过 64 KiB。
未知字段和非法值会出现在 `capabilities.project_settings.settings_errors` 中，但返回结果
不会暴露本机路径。缺少某个字段时只补该字段的默认值。某一项非法时只回退该项。整个 JSON
损坏时才使用完整默认配置。

## 路径怎么选

读取设置时，程序会展开开头的 `%LOCALAPPDATA%` 和 `%PROGRAMDATA%`。其他环境变量写法
不会自动展开。所有路径都必须是绝对路径。空字符串、相对路径和控制字符都不允许。

| 路径用途 | 是否支持中文 | 默认位置 |
| --- | --- | --- |
| 设置文件 | 支持 | `%LOCALAPPDATA%\comsol_mcp\settings.json` |
| 模型读取目录 | 支持 | `%LOCALAPPDATA%\comsol_mcp\models` |
| 运行目录和求解器锁 | 不支持，只能用 ASCII | `%PROGRAMDATA%\comsol_mcp\runtime` |
| Durable job 单独目录 | 不支持，只能用 ASCII | `null`，从运行目录推导 |
| MCP 自有产物 | 不支持，只能用 ASCII | `%PROGRAMDATA%\comsol_mcp\artifacts` |
| COMSOL 和 Java | 取决于软件安装位置 | `null`，由界面检测 |
| 可选语义资产 | 取决于所用后端，建议用 ASCII | `null` |

模型读取目录可以包含中文。运行目录、durable job 目录和产物目录如果包含中文，设置界面会
在保存前标红。直接修改 JSON 时，后端也会拒绝这些值，不会等到开始计算后才报错。

## 全部设置项

### 文件与界面

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `schema_name` | `"comsol_mcp.settings"` | 设置格式名称，只读，必须完全一致。 |
| `schema_version` | `"1.5.0"` | 新保存的文件使用 `1.5.0`。旧版 `1.0.0`、`1.1.0`、`1.2.0`、`1.3.0` 和 `1.4.0` 可以读取，并在内存中转换。 |
| `transport` | `"python"` | `"python"` 或 `"shim"`。单值，不是两个开关。`"shim"` 需要 `shim_binary.path`、`shim_binary.sha256`、`shim_binary.version` 和 `shim_binary.platform` 共同精确指认同一个二进制。 |
| `shim_binary.path` | `null` | shim 二进制的绝对路径。`transport` 为 `"shim"` 时必需。 |
| `shim_binary.sha256` | `null` | shim 二进制的预期 SHA-256。`transport` 为 `"shim"` 时必需。 |
| `shim_binary.version` | `null` | shim 二进制 `--version` 报告的版本。`transport` 为 `"shim"` 时必需；由切换确认在校验通过后写入。 |
| `shim_binary.platform` | `null` | shim 二进制 `--version` 报告的目标平台三元组，例如 `x86_64-pc-windows-msvc`。`transport` 为 `"shim"` 时必需。 |
| `shim_binary.source.kind` | `null` | `shim_binary.sha256` 的来源：`"github_release"` 表示项目发布版本，`"manual"` 表示用户手动输入的 SHA-256。`null` 表示未记录来源。切换确认写入 `"manual"`。 |
| `shim_binary.source.repository` | `null` | 发布该版本的仓库。`shim_binary.source.kind` 为 `"github_release"` 时必需。 |
| `shim_binary.source.tag` | `null` | 发布该文件的版本标签。`shim_binary.source.kind` 为 `"github_release"` 时必需。 |
| `shim_binary.source.asset` | `null` | 该 SHA-256 对应的发布文件名。`shim_binary.source.kind` 为 `"github_release"` 时必需。 |
| `shim_binary.source.digest` | `null` | 来源公布的摘要，等于 `shim_binary.sha256`。两者不同时来源记录被清空，并在 `settings_errors` 中报告。 |
| `shim_binary.source.verified_at` | `null` | 上次核实的 UTC 时间，ISO 8601 格式，例如 `2026-11-16T09:41:07+00:00`。 |
| `python.executable` | `null` | 运行服务器的 Python 解释器的绝对路径。`transport` 为 `"python"` 时由独立启动器启动它；未设置 `COMSOL_MCP_SHIM_CHILD` 时它也是 worker。填写一个不含环境变量引用和 `~` 的字面路径。仅当客户端自己启动 `python -m comsol_mcp.server` 时才可留空。 |
| `gui.language` | `"zh-cn"` | 只能是 `"en"`、`"zh-cn"` 或 `"zh-tw"`。 |
| `gui.scale` | `"system"` | 可选 `"system"`、`"100"`、`"125"`、`"150"` 或 `"200"`。界面把数字显示为百分比。 |

一个运行目录只能有一个宿主。如果上一个宿主已经不在，但留下的记录无法证明已经清理干净
（指没有包含身份的记录，或 Windows 上宿主退出后其作业名不再能打开的
记录），新宿主会以 `admission_state_uncertain`
拒绝启动，保留这条记录，也不终止任何进程。独立启动器有两种记录不需要操作员介入：只应答过
发现请求的会话会在记录中写明自己没有启动过 worker；启动过 worker 的会话也会写明，而它的
worker 树所在的作用域会随启动器一起结束。启动器已不在、记录提到的进程都已结束、且该主机
没有存活的子进程时，下次启动会自行恢复这条记录，并把恢复情况写入新记录。其他记录仍走
操作员流程。诊断信息会给出操作流程：
`python -m comsol_mcp.host_admission --show <运行目录>` 显示记录身份和精确的 `--recover`
命令。只有在独立确认上一个宿主留下的进程都已结束后才运行它。`--show` 还会说明
`--recover` 现在能否执行，并列出仍能归属到上一个宿主的进程（例如它启动的子进程，
或仍在使用的、由它打开的控制台的控制台宿主）；
请先自行结束这些进程，工具不会替你结束任何进程。“MCP 连接方式”页提供同样的流程，不需要命令行：
`检查并恢复…` 显示上一个主机、它启动过什么、机器核实到了什么，以及仍能归属到它的进程。
`立即恢复` 在一次确认后先归档记录，再将其移除。`--recover` 会先归档记录再删除；
只要还能看到上一个宿主留下的进程，就会拒绝执行；它写出的回执会把机器核验的内容
和你的确认所覆盖的内容分开记录。

### 工具范围

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `profile.name` | `"core"` | 可选 `core`、`basic_fem`、`wave_optics`、`electro_chemistry`、`experimental`、`full` 或 `comsolless_read_only`。保存为小写。不支持的值会回落到 `core` 并报告来源。 |

新手在重视安全、希望减少可用操作时，可以从 `core` 开始。大多数进行常规仿真的用户应
选择 `basic_fem`。Profile 只控制 COMSOL 自动化仿真及未来自主探索工具的可见性。手册
检索、语义检索和共享协作使用独立 Boolean 开关，可用于任意 profile，也可同时启用。

| Profile | 适用情况 |
| --- | --- |
| `core` | 面向新手的安全默认项：操作较少，可查看模型、管理任务并进行谨慎的单点检查。 |
| `basic_fem` | 推荐大多数用户选择：常规 FEM 建模、结果导出和 Windows standalone 包。 |
| `wave_optics` | 光学与超表面、场结果查看、Wave Optics 检查、单点审计和分阶段参数流程。 |
| `experimental` | 范围更广或尚未成熟、需要仔细检查输出的额外工具。 |
| `full` | 需要几乎全部非 feature 工具且接受较弱文件范围保护的旧流程迁移。不建议新用户使用。 |
| `comsolless_read_only` | 未安装 COMSOL 的电脑：仅提供离线模型/证据探查工具，无法启动 COMSOL 或 Java。 |
| `electro_chemistry` | 隔离的电化学模块 profile：在 Core 基础上增加电化学发现、接口创建、电极反应与电解质工具。不并入默认或 `full`。 |

### 运行与文件范围

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `runtime.directory` | `%PROGRAMDATA%\comsol_mcp\runtime` | MCP 的运行记录和锁目录。自定义值必须是只含 ASCII 的绝对路径。`null` 只用于兼容旧的平台默认行为。 |
| `runtime.jobs_directory` | `null` | 可选的 durable job 单独目录。`null` 表示从实际运行目录推导。自定义值必须是只含 ASCII 的绝对路径。 |
| `paths.model_read_roots` | `[%LOCALAPPDATA%\comsol_mcp\models]` | 允许读取且不得原地修改的源模型目录。每项必须是不同的绝对路径，可以包含中文。`[]` 表示拒绝读取任何模型。 |
| `paths.artifact_write_root` | `%PROGRAMDATA%\comsol_mcp\artifacts` | MCP 自有的结果、manifest 和证据目录。自定义值必须是只含 ASCII 的绝对路径。`null` 只用于兼容旧的推导方式。 |

设置文件接受某个路径，不代表所有工具都能立刻使用它。实际操作仍会检查文件是否存在、
是否位于允许范围内、扩展名、link/junction、是否覆盖旧文件，以及该工具自己的限制。

### COMSOL 与 Java

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `comsol.installation_root` | `null` | COMSOL Multiphysics 6.4 安装根目录。设置界面可以自动查找。Standalone 工具明确传入的路径优先。 |
| `java.java_home` | `null` | 可选 Java runtime 目录。自动检测优先使用 COMSOL 自带 Java。 |
| `java.jdk_home` | `null` | 可选 JDK 目录。在已验证的 COMSOL 安装中通常与 `java.java_home` 相同。 |

Java 查找顺序是：COMSOL 自带且可用的 Java、`JAVA_HOME`、`JDK_HOME`、`PATH`。自动检测
需要替换已有非空值时，一定会先询问用户。

### 共享模式与所有者

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `shared_server.enabled` | `false` | 独立控制本机 Desktop/Server 交互协作流程。可与任意 profile 组合，也不会启动或关闭用户自己的 COMSOL Server。 |
| `model_manager.enabled` | `false` | 独立控制可选 COMSOL Model Manager 工具的布尔开关。它可与任意 profile 组合，并与 `shared_server.enabled` 双向独立，因此共享会话绝不会顺带授予 Model Manager 访问权限。关闭时这些工具根本不会注册。 |
| `model_manager.upload_enabled` | `false` | 独立控制写回 Model Manager 的布尔开关。它与 `model_manager.enabled` 双向独立，因此启用该功能并不授予写入权限。关闭时 open、run、download 仍可使用。开启后 upload 仍需显式声明派生来源身份，且目标已存在、revision 不匹配或任何 overwrite 都会被拒绝。 |
| `discovery.pagination_enabled` | `false` | 独立控制实验性 `tools/list` 游标分页适配器的布尔开关。它只改变工具列表的下发方式，绝不改变 profile 允许的工具或副作用。关闭时 `tools/list` 返回常规的完整列表，这正是只读取首页的客户端所依赖的契约。开启后列表按有界分页返回，且 `_meta` 会声明真实总数，客户端必须读取该总数并继续获取后续页面，才能发现全部工具。 |
| `ownership.owner` | `null` | 可选的所有者名称。最多 256 个字符，不能为空且不能含控制字符。`null` 时从父进程生成有限长度的名称。 |

### 证据检查

| 设置项 | 默认值 | 作用 |
| --- | --- | --- |
| `evidence_integrity.checks.outcome_contract_validation` | `true` | 检查执行结果和结论的约定格式。 |
| `evidence_integrity.checks.artifact_chain_verification` | `true` | 检查产物内容、来源和哈希链。 |
| `evidence_integrity.checks.summary_claim_verification` | `true` | 对照引用的产物数值检查摘要结论。 |
| `evidence_integrity.checks.producer_driver_compatibility` | `true` | 继续旧任务前检查生成器和驱动身份。 |

关闭任何一项都属于探索性跳过。受影响的正式结果会继续标记为“未完整验证”。

### 手册关键词检索

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `manuals.root` | `null` | “生成索引”递归扫描的原始 COMSOL PDF 根目录。 |
| `lexical_docs.enabled` | `false` | 独立控制 `manual_search` 和 `manual_read_pages`。 |
| `lexical_docs.index_path` | `null` | SQLite 文件或目标文件夹的仅含 ASCII 字符路径。文件夹会解析为其中的 `lexical_manuals.sqlite3`。 |

“文档”页通过隔离后台进程生成索引。进度弹窗显示当前阶段、PDF 文件、已处理
PDF/页数和百分比。新索引通过 SQLite 完整性、元数据和行数验证后才原子替换。
取消或失败会清理精确临时文件并保留原有有效索引。成功建库不会自动开启手册或
语义搜索。

### 可选语义检索

| 设置项 | 默认值 | 作用和可填写内容 |
| --- | --- | --- |
| `semantic_docs.enabled` | `false` | 独立控制隔离式语义工具。可与任意 profile 以及 `shared_server.enabled` 组合。 |
| `semantic_docs.root` | `null` | 已准备语义向量索引的可选根目录，与 SQLite 词法索引分开。 |
| `semantic_docs.model_path` | `null` | 可选的本地语义模型版本目录。 |

三项资产路径保持 `null` 是正常状态。只有事先生成并放好所需资产后，开启
`semantic_docs.enabled` 才能提供相应检索功能。

## 开发者和 Agent 的 JSON 设置方式（高级）

开发者或 agent 需要可复现自动化、设置由安装器/部署脚本统一管理、界面无法使用，或需要
恢复时，可以直接编辑 JSON。Agent 编辑必须获得用户明确请求。编辑前先停止 MCP host 并
关闭设置界面。只修改上文解析出的可写文件，验证后重启真正拥有 MCP 的客户端。

完整默认模板如下：

```json
{
  "schema_name": "comsol_mcp.settings",
  "schema_version": "1.3.0",
  "profile": {"name": "core"},
  "runtime": {
    "directory": "%PROGRAMDATA%/comsol_mcp/runtime",
    "jobs_directory": null
  },
  "paths": {
    "model_read_roots": ["%LOCALAPPDATA%/comsol_mcp/models"],
    "artifact_write_root": "%PROGRAMDATA%/comsol_mcp/artifacts"
  },
  "shared_server": {"enabled": false},
  "model_manager": {"enabled": false, "upload_enabled": false},
  "discovery": {"pagination_enabled": false},
  "evidence_integrity": {
    "checks": {
      "outcome_contract_validation": true,
      "artifact_chain_verification": true,
      "summary_claim_verification": true,
      "producer_driver_compatibility": true
    }
  },
  "manuals": {"root": null},
  "lexical_docs": {"enabled": false, "index_path": null},
  "semantic_docs": {
    "enabled": false,
    "root": null,
    "model_path": null
  },
  "ownership": {"owner": null},
  "java": {"java_home": null, "jdk_home": null},
  "comsol": {"installation_root": null},
  "gui": {"language": "zh-cn", "scale": "system"}
}
```

现有的 `COMSOL_MCP_*`、`COMSOL_SEMANTIC_*`、`JAVA_HOME` 和 `JDK_HOME` 环境变量仍
保留兼容覆盖能力。如果某个变量在 MCP 进程启动前已经存在，它优先于 JSON 转换出的同名
环境值。普通用户的新安装应使用设置界面。开发者和 agent 自动化可使用同一份 JSON，但
不要再建立一套只靠环境变量的独立配置。

## 更新与恢复

### 离线检查与证据工具（alpha7.3）

所有 profile 都提供五个只读、不依赖求解器的工具。它们在 COMSOL 关闭的状态下
检查已保存的 `.mph` 模型与离线证据，绝不导入或启动 COMSOL、Java、MPh、JPype：

| 工具 | 用途 |
| --- | --- |
| `mph_inspect` | 对单个 `.mph` 归档做有界离线检查：声明版本、节点/可运行/求解/预览状态、参数、标签、存档点、确定性的体积分解。 |
| `mph_diff` | 双归档的元数据/标签/参数/条目差异对比，并证明输入未被修改。零差异不是科学等价性证明。 |
| `model_identity` | 源/派生文件的只读身份与检查点就绪状态。活动会话身份默认返回结构化"不可用"，仅在显式请求且会话已连接时读取。 |
| `runtime_compatibility_status` | 当前 Python/MPh/JPype 身份、支持范围、profile 与技能层哈希。仅显式请求时读取已绑定 COMSOL 身份。绝不选择回退运行时。 |
| `offline_export_validate` | 离线检查清单一致性、路径、ID、字节数、哈希和 CSV 实际列。CSV 单位仅为声明，未从文件验证。 |

`comsolless_read_only` profile 只暴露这五个工具，因此未安装 COMSOL 的轻量
计算机也可以探查模型与离线证据。`electro_chemistry` profile 的电化学工具
仅在该 profile 可见，不会并入默认或 `full`。与其他 profile 一样，切换进入或退出
profile 需要重启 MCP host。

这些工具只产生完整性证据，永远不能替代 FEM 校验、求解器证据或持久任务
回执链。

更新或重装 MCP package 前，先备份实际生效的可写 `settings.json`。如果使用了
`COMSOL_MCP_SETTINGS_PATH`，应备份它指向的准确文件。安装后恢复或重新检查设置，重启
MCP 客户端，再查看 `capabilities.project_settings`：

```text
configuration_state: valid
settings_errors: []
setup_required: false
```

文件缺失、JSON 损坏、key 重复、不是 UTF-8、超过大小限制或使用不支持的未来 schema 时，
设置界面只提供恢复或退出，不会猜测如何修补。用户确认恢复后，程序会保留一份受大小限制
的损坏文件副本，再用原子写入方式保存标准 `1.3.0` 设置。

证据检查的详细含义见
[`../evidence_integrity/README_CN.md`](../evidence_integrity/README_CN.md)。默认关闭的共享
Desktop/Server 工作流见
[`../interactive_shared_session/README_CN.md`](../interactive_shared_session/README_CN.md)。
