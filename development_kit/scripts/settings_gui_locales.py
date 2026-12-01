"""Generate and verify deterministic gettext catalogs for the Settings GUI."""

# ruff: noqa

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settings_gui import GUI_RELEASE
from settings_gui.i18n import MESSAGE_IDS, _LAUNCHER_MESSAGES

LOCALE_ROOT = ROOT / "settings_gui" / "locales"
DOMAIN = "settings_gui"

ZH_CN = {
    "COMSOL MCP Settings": "COMSOL MCP 设置",
    "Interface and Language": "界面和语言",
    "Feature Settings": "功能设置",
    "Independent Feature Extensions": "独立功能扩展",
    "Read/Write Directories": "读写目录",
    "MCP Connection": "MCP 连接方式",
    "Verification and Safety": "验证与安全",
    "Manual Auto-Retrieval": "手册自动检索",
    "Solver Ownership": "仿真器所有权",
    "About": "关于",
    "Settings schema": "设置格式名称",
    "Settings schema version": "设置格式版本",
    "Settings schema identity.": "设置文件使用的格式标识。",
    "Settings schema version.": "设置文件使用的格式版本。",
    "Language": "界面语言",
    "Display Size": "界面大小",
    "Tool Profile": "工具配置",
    "Collaborative Editing": "协同编辑",
    "Progressive Tool Catalog": "渐进式工具目录",
    "Model Manager": "模型管理器",
    "Model Manager Upload": "模型管理器上传",
    "Working Files Folder": "工作文件目录",
    "Resumable Jobs Folder": "可恢复作业目录",
    "Model Read Folders": "模型读取目录",
    "Results Output Folder": "结果输出目录",
    "COMSOL Installation Folder": "COMSOL 安装目录",
    "Java Runtime Folder": "Java 运行时目录",
    "JDK Folder": "JDK 目录",
    "Outcome Contract Validation": "结果契约验证",
    "Artifact Chain Verification": "工件链验证",
    "Summary Claim Verification": "摘要声明验证",
    "Producer Driver Compatibility": "生产者驱动兼容性",
    "Keyword Manual Search": "关键词手册搜索",
    "Manuals Folder": "手册目录",
    "Search Index File": "搜索索引文件",
    "Semantic Manual Search": "语义手册搜索",
    "Semantic Index Folder": "语义索引目录",
    "Semantic Model Folder": "语义模型目录",
    "Solver Owner Name": "仿真器所有者名称",
    "Standalone program (required for Rust shim mode)": "独立程序（Rust shim 模式必需）",
    "Standalone program path": "独立程序路径",
    "Check program": "校验程序",
    "Enter the standalone program path first.": "请先输入独立程序路径。",
    "Transport mode": "传输模式",
    "Python direct (default, fully compatible)": "Python 直连（默认，完全兼容）",
    "Rust shim (lower memory, experimental)": "Rust shim（低内存，实验性）",
    "SHA-256": "SHA-256 校验",
    "File not found.": "文件不存在。",
    "SHA-256 mismatch. Check the published hash.": "SHA-256 不匹配。请核对已发布的哈希值。",
    "Switch transport": "切换传输方式",
    "Confirm transport switch": "确认切换传输方式",
    "Choose how agent clients connect to the COMSOL MCP server. "
    "Switching requires a dedicated confirmation and only takes "
    "effect after every agent session closes and restarts.": (
        "选择 agent 客户端连接 COMSOL MCP 服务器的方式。"
        "切换需要单独确认，且仅在所有 agent 会话关闭并重启后生效。"
    ),
    "COMSOL/Java": "COMSOL/Java",
    "About": "关于",
    "Changes take effect only after restarting Codex or the owning MCP client.": "改动仅在重启 Codex 或当前 MCP 客户端后生效。",
    "Save and Exit": "保存并退出",
    "Apply": "应用",
    "Cancel": "取消",
    "Browse": "浏览",
    "Clear": "清空",
    "Auto-detect": "自动检测",
    "Add folder": "添加文件夹",
    "Remove": "移除",
    "Choose folder": "选择文件夹",
    "Choose file": "选择文件",
    "Choose index file": "选择索引文件",
    "GUI release": "GUI 发布版本",
    "Installed package version": "已安装软件包版本",
    "Desktop shortcut": "桌面快捷方式",
    "Create desktop shortcut": "创建桌面快捷方式",
    "Remove desktop shortcut": "移除桌面快捷方式",
    "Replace existing desktop shortcut?": "要替换现有桌面快捷方式吗？",
    "A different shortcut already uses this name. Replace it?": "已有其他快捷方式使用此名称。是否替换？",
    "Desktop shortcut ready": "桌面快捷方式已就绪",
    "The desktop shortcut now opens this exact settings file.": "此桌面快捷方式现在会打开当前这一设置文件。",
    "Desktop shortcut could not be created": "无法创建桌面快捷方式",
    "The existing Desktop item was preserved.": "现有桌面项目已保留。",
    "Desktop shortcut removed": "桌面快捷方式已移除",
    "The owned desktop shortcut was removed.": "本应用创建的桌面快捷方式已移除。",
    "No owned desktop shortcut was found.": "未找到本应用创建的桌面快捷方式。",
    "Desktop shortcut not removed": "未移除桌面快捷方式",
    "The Desktop item is not owned by this application and was preserved.": "该桌面项目不是由本应用创建的，已予保留。",
    "Repositories and acknowledgements": "仓库与致谢",
    "This repository": "当前仓库",
    "Thanks: upstream project": "感谢上游项目",
    "Thanks: Ching-Chiang project": "感谢 Ching-Chiang 项目",
    "MIT License": "MIT 许可证",
    "English": "English",
    "简体中文": "简体中文",
    "繁體中文": "繁體中文",
    "Language used by this Settings window.": "此设置窗口使用的语言。",
    "Size of text and controls. Following system display settings is recommended. Other choices are previewed immediately and saved for the next opening.": "文字和控件的大小。建议跟随系统显示设置。其他选项会立即预览，并在下次打开时继续使用。",
    "Follow system display settings": "跟随系统显示设置",
    "Experimental Linux: offline tools only. COMSOL execution is disabled. Semantic search is not accepted.": "Linux 为实验性支持，仅提供离线工具。COMSOL 执行已禁用。语义搜索尚未通过验收。",
    "Safety-first default for new users. It offers fewer operations, which lowers the risk of an unintended change. Choose it while learning or when you only need to open and inspect models, manage jobs, run careful single-point checks, or search manuals.": "面向新手的安全默认选项。它提供的操作较少，可降低误操作风险。学习阶段，或只需要打开和查看模型、管理任务、进行谨慎的单点检查或搜索手册时，请选择此项。",
    "Recommended for most users. It covers ordinary FEM model building and result export, and includes tools for making a Windows standalone package. Choose it for general simulation work that does not need a specialist profile.": "推荐大多数用户选择。它覆盖常规 FEM 建模和结果导出，也包含制作 Windows standalone 包的工具。一般仿真不需要专用 profile 时，请选择此项。",
    "For optical and metasurface work. Adds materials, field review, Wave Optics checks, point audits, and staged parameter workflows to Core.": "适合光学和超表面工作。在 Core 基础上增加材料、场结果查看、Wave Optics 检查、单点审计和分阶段参数流程。",
    "Isolated Electrochemistry Module profile. Adds electrochemistry discovery, interface creation, electrode reaction, and electrolyte tools to Core. These tools are not available in the default or Full profiles.": "隔离的电化学模块 profile。在 Core 基础上增加电化学发现、接口创建、电极反应和电解质工具。这些工具在默认或 Full profile 中不可用。",
    "For testing extra helpers that are broader or less mature. Use it only when a required tool is missing from the safer profiles, and check every output carefully.": "适合测试范围更广或尚未成熟的额外工具。只有在较安全的 profile 缺少所需工具时才使用，并仔细检查每项输出。",
    "For old workflows that need nearly every tool. It keeps older broad path behavior and has weaker file containment. New users should not choose it.": "适合需要几乎全部工具的旧流程。它保留较宽松的旧路径行为，文件范围保护较弱；新用户不应选择。",
    "Offline model inspection for computers without COMSOL. Only solver-free read-only inspection tools are available; nothing here can start COMSOL or Java.": "面向未安装 COMSOL 的计算机的离线模型检查。仅提供求解器无关的只读检查工具；此处任何功能都不会启动 COMSOL 或 Java。",
    "Folder for working files and locks. Use an ASCII-only path. \nExample: %PROGRAMDATA%\\comsol_mcp\\runtime": "存放运行文件和锁的文件夹。路径只能含 ASCII 字符。\n示例：%PROGRAMDATA%\\comsol_mcp\\runtime",
    "Optional separate folder for resumable jobs. Leave it empty to use the runtime folder. \nExample: %PROGRAMDATA%\\comsol_mcp\\runtime\\jobs": "可选的可恢复任务文件夹。留空时使用运行目录。\n示例：%PROGRAMDATA%\\comsol_mcp\\runtime\\jobs",
    "Folders where COMSOL MCP may read your .mph files. Chinese paths are supported. \nExample: %LOCALAPPDATA%\\comsol_mcp\\models": "COMSOL MCP 可以读取 .mph 文件的文件夹。支持中文路径。\n示例：%LOCALAPPDATA%\\comsol_mcp\\models",
    "Folder where COMSOL MCP writes results and evidence. Use an ASCII-only path. \nExample: %PROGRAMDATA%\\comsol_mcp\\artifacts": "COMSOL MCP 写入结果和证据的文件夹。路径只能含 ASCII 字符。\n示例：%PROGRAMDATA%\\comsol_mcp\\artifacts",
    "Folder where COMSOL Multiphysics 6.4 is installed. \nExample: C:\\COMSOL64\\Multiphysics": "COMSOL Multiphysics 6.4 的安装文件夹。\n示例：C:\\COMSOL64\\Multiphysics",
    "Java folder used by COMSOL. Auto-detect can fill this value. \nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre": "COMSOL 使用的 Java 文件夹，可由自动检测填写。\n示例：C:\\COMSOL64\\Multiphysics\\java\\win64\\jre",
    "JDK folder used by COMSOL. Auto-detect can fill this value. \nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre": "COMSOL 使用的 JDK 文件夹，可由自动检测填写。\n示例：C:\\COMSOL64\\Multiphysics\\java\\win64\\jre",
    "Enable optional interactive collaboration with a COMSOL Desktop connected to a local Server. This feature composes with every tool profile.": "启用与连接到本机 Server 的 COMSOL Desktop 的可选交互协作。此功能可与任意工具 profile 组合使用。",
    "Enable the COMSOL Model Manager tools for the selected profile. This is a separate optional feature and stays off unless you enable it here.": "为所选工具 profile 启用 COMSOL Model Manager 工具。这是一个独立的可选功能，只有在启用后才会开启。",
    "Experimental progressive tool-schema delivery. It is off by default and only changes discovery pagination; it does not enable tools or change permissions.": "实验性的渐进式工具 schema 下发。此开关默认关闭，仅改变 discovery 分页方式；不会启用任何工具，也不会改变权限。",
    "Allow saving a derived copy back to the COMSOL Model Manager. This is separate from shared Desktop collaboration. Opening, running, and downloading models work without it.": "允许把派生副本保存回 COMSOL Model Manager。此开关独立于共享 Desktop 协作。未开启时仍可打开、运行和下载模型。",
    "Check that execution results and scientific conclusions are reported separately.": "检查运行结果和科学结论是否分开说明。",
    "Check saved result files and their hashes.": "检查保存的结果文件及其哈希。",
    "Check that summary statements match the saved result values.": "检查摘要说明是否与保存的结果数值一致。",
    "Check that a resumed job uses the same producer and driver.": "检查恢复任务是否使用相同的生成器和驱动。",
    "Manual sources and lexical search": "手册来源与词法搜索",
    "Optional semantic search": "可选语义搜索",
    "Enable local keyword search for installed or copied PDF manuals. This is off by default because COMSOL manuals may not be installed.": "启用已安装或复制到本机的 PDF 手册关键词搜索。由于安装 COMSOL 时可能未安装手册，此功能默认关闭。",
    "Folder scanned recursively when generating the manual index. Choose the folder containing the PDF manuals.": "生成手册索引时递归扫描的文件夹。请选择包含 PDF 手册的文件夹。",
    "SQLite FTS5/BM25 index used by manual_search. Enter an ASCII-only SQLite file or destination folder. A folder uses lexical_manuals.sqlite3.": "manual_search 使用的 SQLite FTS5/BM25 索引。请输入仅含 ASCII 字符的 SQLite 文件或目标文件夹；文件夹会使用 lexical_manuals.sqlite3。",
    "Enable optional semantic manual-search tools for the selected profile. This feature requires prepared local indexes and a search model.": "为所选 profile 启用可选的语义手册搜索工具。此功能需要预先准备本地索引和搜索模型。",
    "Optional folder containing the prepared semantic vector index. It is independent from the SQLite lexical index.": "存放已准备语义向量索引的可选文件夹。它与 SQLite 词法索引相互独立。",
    "Optional folder containing the local semantic-search model. \nExample: %LOCALAPPDATA%\\comsol_mcp\\semantic\\models": "存放本地语义搜索模型的可选文件夹。\n示例：%LOCALAPPDATA%\\comsol_mcp\\semantic\\models",
    "Optional name that identifies who owns the COMSOL session.": "用于说明谁在使用 COMSOL 会话的可选名称。",
    (
        "One transport value. 'python' keeps the direct Python entry "
        "point. 'shim' opts into the Rust launcher."
    ): "传输方式单值。'python' 保持 Python 直连入口；'shim' 选用 Rust 启动器。",
    "Absolute path to the shim binary. Required when transport is 'shim'.": "shim 二进制的绝对路径。transport 为 'shim' 时必需。",
    "Expected SHA-256 of the shim binary. Required when transport is 'shim'.": "shim 二进制的预期 SHA-256。transport 为 'shim' 时必需。",
    "Version the verified shim binary reports. Set by the switch confirmation.": "已验证的 shim 独立程序报告的版本。由切换确认写入。",
    "Target triple the verified shim binary reports. Set by the switch confirmation.": "已验证的 shim 独立程序报告的目标平台三元组。由切换确认写入。",
    "Python interpreter that runs the server. The standalone launcher starts the server with it.": "运行服务器的 Python 解释器。独立启动器通过它启动服务器。",
    "Where the trusted SHA-256 came from: a project release or a manual import.": "受信任的 SHA-256 的来源：项目发布版本或手动导入。",
    "Repository that published the release.": "发布该版本的仓库。",
    "Release tag that published the asset.": "发布该文件的版本标签。",
    "Name of the release asset the SHA-256 belongs to.": "该 SHA-256 对应的发布文件名。",
    "Digest the source published. It equals the expected SHA-256.": "来源公布的摘要。它等于预期的 SHA-256。",
    "When the source was last verified.": "上次核实来源的时间。",
    "Python interpreter": "Python 解释器",
    "Use the interpreter of this window": "使用本窗口所在的解释器",
    "Get from GitHub release": "从 GitHub 发布版本获取",
    "Download": "下载",
    "SHA-256 source: GitHub release {tag} ({asset}), verified {time}.": (
        "SHA-256 来源：GitHub 发布版本 {tag}（{asset}），核实时间 {time}。"
    ),
    "SHA-256 source: entered by hand ({time}).": "SHA-256 来源：手动输入（{time}）。",
    "SHA-256 source: not recorded.": "SHA-256 来源：未记录。",
    "Verified against GitHub release {tag}: this file is {asset}.": (
        "已对照 GitHub 发布版本 {tag} 核实：此文件即 {asset}。"
    ),
    " (from the offline copy)": "（来自离线副本）",
    "{file} is not the released {asset} of {tag}. Its SHA-256 is {sha256}.": (
        "{file} 不是 {tag} 发布的 {asset}。其 SHA-256 为 {sha256}。"
    ),
    "No launcher file at {path}. The release {tag} provides {asset}.": (
        "{path} 处没有启动器文件。发布版本 {tag} 提供 {asset}。"
    ),
    "(empty)": "（空）",
    "Nothing can be verified: {detail}": "无法核实任何内容：{detail}",
    "The GitHub release could not be read: {detail}": "无法读取 GitHub 发布版本：{detail}",
    "Looking up the GitHub release...": "正在查询 GitHub 发布版本…",
    "Downloading {asset} from GitHub release {tag}...": "正在从 GitHub 发布版本 {tag} 下载 {asset}…",
    "Generate now": "立即生成",
    "Discovery manifest: not needed for transport python.": "发现清单：transport 为 python 时不需要。",
    "Discovery manifest: ready.": "发现清单：已就绪。",
    "Discovery manifest: out of date. It is generated again at the next start.": (
        "发现清单：已过期。下次启动时重新生成。"
    ),
    "Discovery manifest: none yet. It is generated at the next start.": "发现清单：尚无。下次启动时生成。",
    "Discovery manifest: no interpreter is set, so it cannot be generated.": "发现清单：未设置解释器，无法生成。",
    "Discovery manifest: the last generation failed: {detail}": "发现清单：上次生成失败：{detail}",
    "Discovery manifest: the state is unknown: {detail}": "发现清单：状态未知：{detail}",
    "Generating the discovery manifest...": "正在生成发现清单…",
    "The discovery manifest was not generated: {detail}": "发现清单未生成：{detail}",
    "Client configurations": "客户端配置",
    (
        "Each agent client names the server in its own configuration file. With the "
        "standalone launcher as the entry point, a transport switch in this window "
        "changes no client file."
    ): "每个 agent 客户端在自己的配置文件中指定服务器。以独立启动器作为入口后，在本窗口切换传输方式不需要改动任何客户端文件。",
    "Update client configurations…": "更新客户端配置…",
    "Update client configurations": "更新客户端配置",
    (
        "Select and verify the standalone program first. The client configurations "
        "start it."
    ): "请先选择并校验独立程序。客户端配置启动的就是它。",
    "No configuration file": "没有配置文件",
    "The file cannot be read": "无法读取该文件",
    "Not configured for COMSOL MCP": "未配置 COMSOL MCP",
    "Already up to date": "已是最新",
    "Needs the update": "需要更新",
    "The entry has a shape this window does not edit": "该条目的结构本窗口不编辑",
    (
        "Each agent client names the server in its own configuration file. The change "
        "below brings the COMSOL MCP entry to the one entry point. Each edit keeps a "
        "backup copy beside the file."
    ): "每个 agent 客户端在自己的配置文件中指定服务器。下面的改动把 COMSOL MCP 条目统一到唯一入口。每次编辑都会在文件旁保留一份备份。",
    "Scan again": "重新扫描",
    "Apply with backup": "应用（先备份）",
    "Restore last backup": "恢复上次的备份",
    "Close": "关闭",
    "The client configurations cannot be read: {detail}": "无法读取客户端配置：{detail}",
    "{count} configuration file(s) need the update.": "{count} 个配置文件需要更新。",
    "Nothing needs an update.": "没有需要更新的内容。",
    (
        "Update {count} configuration file(s): {clients}? A backup copy is written "
        "beside each file before the edit."
    ): "更新 {count} 个配置文件（{clients}）？编辑前会在每个文件旁写入一份备份。",
    "Nothing was changed.": "未做任何改动。",
    "Updated: {clients}. Each file has a backup copy beside it.": "已更新：{clients}。每个文件旁都有一份备份。",
    "No backup to restore.": "没有可恢复的备份。",
    "Restored the backup of: {clients}.": "已恢复备份：{clients}。",
    "Nothing was restored.": "未恢复任何内容。",
    "Check and recover…": "检查并恢复…",
    (
        "That host answered discovery only, so the next start recovers the record on "
        "its own."
    ): "该主机只应答过发现请求，下次启动会自行恢复这条记录。",
    "That host started a worker.": "该主机启动过 worker。",
    "That host was the server.": "该主机就是服务器。",
    "That host may have started a server.": "该主机可能启动过服务器。",
    "A previous {mode} host (PID {pid}) left its record. {detail}": (
        "上一个 {mode} 主机（PID {pid}）留下了记录。{detail}"
    ),
    "Check and recover": "检查并恢复",
    "answered discovery only; no worker was started": "只应答过发现请求；没有启动 worker",
    "started a worker": "启动过 worker",
    "was the server": "就是服务器",
    "No record is kept.": "没有留下记录。",
    "The previous host is running or cannot be verified. Close its client normally.": (
        "上一个主机仍在运行或无法核实。请正常关闭它的客户端。"
    ),
    "That host {phase}.": "该主机{phase}。",
    "What the machine found": "机器核实到的结果",
    (
        "Nothing of the previous host remains. The next start recovers the record on "
        "its own."
    ): "上一个主机没有留下任何进程。下次启动会自行恢复这条记录。",
    "The record could not be proven clean: {reason}": "无法证明这条记录已经清理干净：{reason}",
    "Recovery is refused: {reason}": "恢复被拒绝：{reason}",
    "Processes still attributable to the previous host:": "仍可归属到上一个主机的进程：",
    "Stop these first. Nothing is stopped for you.": "请先结束这些进程。本窗口不会替你结束任何进程。",
    (
        "The machine could not read the containment of the previous host. Your "
        "confirmation covers only that."
    ): "机器无法读取上一个主机的遏制范围。你的确认只覆盖这一项。",
    "{count} process(es) are still attributed to the previous host.": "仍有 {count} 个进程可归属到上一个主机。",
    "The record can be recovered now.": "现在可以恢复这条记录。",
    "The next start recovers the record on its own.": "下次启动会自行恢复这条记录。",
    "Recover now": "立即恢复",
    (
        "Confirm that nothing from the previous host (PID {pid}) is still running. Its "
        "record is archived, then removed. Nothing is stopped."
    ): "请确认上一个主机（PID {pid}）没有任何进程仍在运行。它的记录会先归档，再被移除。本窗口不会结束任何进程。",
    "Recovered. The record is archived as {name}.": "已恢复。记录已归档为 {name}。",
    "The record was not recovered: {reason}": "记录未被恢复：{reason}",
    "That host answered discovery only.": "该主机只应答过发现请求。",
    (
        "That host started a worker, which ended with it, so the next start recovers "
        "the record on its own."
    ): "该主机启动过 worker，worker 已随它结束，下次启动会自行恢复这条记录。",
    "Enter a valid absolute path or clear this setting.": "请输入有效的绝对路径，或清空此项。",
    "Enter an ASCII-only full path, or leave this setting empty.": "请输入仅含 ASCII 字符的完整路径，或将此项留空。",
    "Enter a valid absolute path.": "请输入有效的绝对路径。",
    "Enter a valid value for this setting.": "请输入此设置允许的有效值。",
    "Required setting is missing.": "缺少必需设置。",
    "Unknown setting is not supported.": "不支持未知设置。",
    "Disable evidence check?": "要禁用证据检查吗？",
    "Disabling an evidence check makes future results not fully verified. Continue?": "禁用证据检查后，后续结果将不再是完整核验状态。是否继续？",
    "Restart required": "需要重启",
    "Invalid settings": "设置无效",
    "Correct every highlighted field before saving.": "请先修正所有标红字段，再保存。",
    "Save failed": "保存失败",
    "Settings were not saved. Close conflicting editors and try again.": "设置未保存。请关闭冲突的编辑器后重试。",
    "Discard changes?": "要放弃改动吗？",
    "Close without saving the current edits?": "是否放弃当前编辑并关闭窗口？",
    "The configured COMSOL root is not a supported 6.4 installation.": "当前 COMSOL 根目录不是受支持的 6.4 安装。",
    "Multiple COMSOL 6.4 installations were found. Choose one manually.": "检测到多个 COMSOL 6.4 安装，请手动选择。",
    "No supported COMSOL 6.4 installation was found.": "未找到受支持的 COMSOL 6.4 安装。",
    "Replace existing values?": "要替换现有值吗？",
    "Auto-detect would replace these settings: {keys}": "自动检测将替换这些设置：{keys}",
    "Settings conflict": "设置冲突",
    "The settings file changed outside this editor. Close this window and reopen settings.": "设置文件已被其他程序修改。请关闭此窗口并重新打开设置。",
    "The selected language catalog is unavailable; English is active.": "所选语言资源不可用，当前已切换为英文。",
    "No writable settings file exists. Rebuild canonical settings now?\n\nChoose No to exit without writing.": "尚无可写的设置文件。现在创建标准设置吗？\n\n选择“否”将直接退出且不写入文件。",
    "Another settings editor is active. Close it and reopen settings.": "另一个设置编辑器正在运行。请先关闭它，再重新打开设置。",
    "Settings could not be prepared safely.": "无法安全地准备设置文件。",
    "Settings are missing or damaged. Preserve them and rebuild defaults?": "设置文件缺失或已损坏。是否保留原文件并重建默认设置？",
    "Generate Index": "生成索引",
    "Generate manual index": "生成手册索引",
    "Starting index worker...": "正在启动索引工作进程……",
    "Cancelling safely...": "正在安全取消……",
    "{percent}% — {files}/{total_files} PDF(s), {pages}/{total_pages} page(s){source}": "{percent}% — {files}/{total_files} 个 PDF，{pages}/{total_pages} 页{source}",
    "Replace existing index?": "要替换现有索引吗？",
    "A validated new index will atomically replace the existing file. Continue?": "验证通过的新索引将原子替换现有文件。是否继续？",
    "Choose both the PDF folder and SQLite index file first.": "请先同时选择 PDF 文件夹和 SQLite 索引文件。",
    "Index generation could not start. Check the selected paths and permissions.": "无法启动索引生成。请检查所选路径和权限。",
    "Manual index ready": "手册索引已就绪",
    "Indexed {pdfs} PDF(s) and {pages} page(s). Corpus fingerprint: {fingerprint}": "已索引 {pdfs} 个 PDF、{pages} 页。语料指纹：{fingerprint}",
    "Index generation failed": "索引生成失败",
    "The index worker stopped without a completion receipt.": "索引工作进程已停止，但未返回完成凭据。",
    "Index generation cancelled": "已取消索引生成",
    "Temporary files were removed and the previous index was preserved.": "临时文件已清理，原有索引保持不变。",
    "Manual search is not ready": "手册搜索尚未就绪",
    "Choose or generate a valid SQLite manual index before enabling search.": "请先选择或生成有效的 SQLite 手册索引，再启用搜索。",
    "Semantic search is not ready": "语义搜索尚未就绪",
    "Enable manual search and choose valid lexical, semantic-index, and model assets first.": "请先启用手册搜索，并选择有效的词法索引、语义索引和模型资源。",
    "The standalone program path must be absolute.": "独立程序路径必须是绝对路径。",
    "The file cannot be read.": "无法读取该文件。",
    "Enter the published SHA-256 first.": "请先输入已发布的 SHA-256。",
    "The program did not run to report its version.": "该程序未能运行以报告版本。",
    "Unrecognized program: it is not a shim binary.": "无法识别的程序：它不是 shim 独立程序。",
    "Version mismatch: this program is {found}, the package expects {expected}.": "版本不匹配：该程序为 {found}，本软件包需要 {expected}。",
    "Platform mismatch: this program targets {found}; this computer needs {expected}.": "平台不匹配：该程序面向 {found}；本机需要 {expected}。",
    "Verified. SHA-256, version and platform match. Version: {version} ({platform})": "校验通过。SHA-256、版本和平台均匹配。版本：{version}（{platform}）",
    "Current state": "当前状态",
    "Configured mode: {mode}": "已配置的模式：{mode}",
    "Verified active host: {mode} (a restart is required for the configured mode)": "已验证的运行中主机：{mode}（需重启后已配置的模式才生效）",
    "Verified active host: none": "已验证的运行中主机：无",
    "Active host: UNKNOWN ({parts})": "运行中主机：未知（{parts}）",
    "Verified active hosts: {parts}": "已验证的运行中主机：{parts}",
    "Before switching, close every agent session that uses this server (including the one that opened this window). The button refuses while any server process is running or any state is UNKNOWN.": "切换前，请关闭所有使用本服务器的 agent 会话（包括帮你打开本窗口的那个）。只要有服务器进程在运行或任何状态未知，按钮都会拒绝切换。",
    "Save or discard the other changes before switching transport.": "切换传输方式前，请先保存或放弃其他修改。",
    "Refused: the standalone program must pass verification before switching to Rust shim mode.": "已拒绝：切换到 Rust shim 模式前，独立程序必须通过校验。",
    "Refused: server processes are still running ({found}). Close them and try again.": "已拒绝：仍有服务器进程在运行（{found}）。请关闭后重试。",
    "Refused: the running state is UNKNOWN ({found}). Resolve it (or grant access) and try again.": "已拒绝：运行状态未知（{found}）。请先解决（或授予访问权限）后重试。",
    "Refused: the change is not valid ({detail}).": "已拒绝：该修改无效（{detail}）。",
    "Saved: configured mode is now {mode}. It becomes active only after an agent client starts it; this window does not claim it is active.": "已保存：已配置的模式现在是 {mode}。只有在 agent 客户端启动它之后才会生效；本窗口不会声称它已在运行。",
}

ZH_TW = {
    "COMSOL MCP Settings": "COMSOL MCP 設定",
    "Interface and Language": "介面和語言",
    "Feature Settings": "功能設定",
    "Independent Feature Extensions": "獨立功能擴展",
    "Read/Write Directories": "讀寫目錄",
    "MCP Connection": "MCP 連線方式",
    "Verification and Safety": "驗證與安全",
    "Manual Auto-Retrieval": "手冊自動檢索",
    "Solver Ownership": "模擬器所有權",
    "About": "關於",
    "Settings schema": "設定格式名稱",
    "Settings schema version": "設定格式版本",
    "Settings schema identity.": "設定檔使用的格式標識。",
    "Settings schema version.": "設定檔使用的格式版本。",
    "Language": "介面語言",
    "Display Size": "介面大小",
    "Tool Profile": "工具設定檔",
    "Collaborative Editing": "協同編輯",
    "Progressive Tool Catalog": "漸進式工具目錄",
    "Model Manager": "模型管理器",
    "Model Manager Upload": "模型管理器上傳",
    "Working Files Folder": "工作檔案目錄",
    "Resumable Jobs Folder": "可恢復作業目錄",
    "Model Read Folders": "模型讀取目錄",
    "Results Output Folder": "結果輸出目錄",
    "COMSOL Installation Folder": "COMSOL 安裝目錄",
    "Java Runtime Folder": "Java 執行時目錄",
    "JDK Folder": "JDK 目錄",
    "Outcome Contract Validation": "結果契約驗證",
    "Artifact Chain Verification": "工件鏈驗證",
    "Summary Claim Verification": "摘要聲明驗證",
    "Producer Driver Compatibility": "生產者驅動相容性",
    "Keyword Manual Search": "關鍵詞手冊搜尋",
    "Manuals Folder": "手冊目錄",
    "Search Index File": "搜尋索引檔案",
    "Semantic Manual Search": "語義手冊搜尋",
    "Semantic Index Folder": "語義索引目錄",
    "Semantic Model Folder": "語義模型目錄",
    "Solver Owner Name": "模擬器所有者名稱",
    "Standalone program (required for Rust shim mode)": "獨立程式（Rust shim 模式必需）",
    "Standalone program path": "獨立程式路徑",
    "Check program": "校驗程式",
    "Enter the standalone program path first.": "請先輸入獨立程式路徑。",
    "Transport mode": "傳輸模式",
    "Python direct (default, fully compatible)": "Python 直連（預設，完全相容）",
    "Rust shim (lower memory, experimental)": "Rust shim（低記憶體，實驗性）",
    "SHA-256": "SHA-256 校驗",
    "File not found.": "檔案不存在。",
    "SHA-256 mismatch. Check the published hash.": "SHA-256 不匹配。請核對已發布的雜湊值。",
    "Switch transport": "切換傳輸方式",
    "Confirm transport switch": "確認切換傳輸方式",
    "Choose how agent clients connect to the COMSOL MCP server. "
    "Switching requires a dedicated confirmation and only takes "
    "effect after every agent session closes and restarts.": (
        "選擇 agent 用戶端連線 COMSOL MCP 伺服器的方式。"
        "切換需要單獨確認，且僅在所有 agent 連線關閉並重新啟動後生效。"
    ),
    "COMSOL/Java": "COMSOL/Java",
    "About": "關於",
    "Changes take effect only after restarting Codex or the owning MCP client.": "變更僅在重新啟動 Codex 或目前的 MCP 用戶端後生效。",
    "Save and Exit": "儲存並結束",
    "Apply": "套用",
    "Cancel": "取消",
    "Browse": "瀏覽",
    "Clear": "清除",
    "Auto-detect": "自動偵測",
    "Add folder": "新增資料夾",
    "Remove": "移除",
    "Choose folder": "選擇資料夾",
    "Choose file": "選擇檔案",
    "Choose index file": "選擇索引檔案",
    "GUI release": "GUI 發行版本",
    "Installed package version": "已安裝套件版本",
    "Desktop shortcut": "桌面捷徑",
    "Create desktop shortcut": "建立桌面捷徑",
    "Remove desktop shortcut": "移除桌面捷徑",
    "Replace existing desktop shortcut?": "要取代現有桌面捷徑嗎？",
    "A different shortcut already uses this name. Replace it?": "已有其他捷徑使用此名稱。是否取代？",
    "Desktop shortcut ready": "桌面捷徑已就緒",
    "The desktop shortcut now opens this exact settings file.": "此桌面捷徑現在會開啟目前這個設定檔。",
    "Desktop shortcut could not be created": "無法建立桌面捷徑",
    "The existing Desktop item was preserved.": "現有桌面項目已保留。",
    "Desktop shortcut removed": "桌面捷徑已移除",
    "The owned desktop shortcut was removed.": "本應用程式建立的桌面捷徑已移除。",
    "No owned desktop shortcut was found.": "找不到本應用程式建立的桌面捷徑。",
    "Desktop shortcut not removed": "未移除桌面捷徑",
    "The Desktop item is not owned by this application and was preserved.": "該桌面項目不是由本應用程式建立的，已予保留。",
    "Repositories and acknowledgements": "儲存庫與致謝",
    "This repository": "本儲存庫",
    "Thanks: upstream project": "感謝上游專案",
    "Thanks: Ching-Chiang project": "感謝 Ching-Chiang 專案",
    "MIT License": "MIT 授權條款",
    "English": "English",
    "简体中文": "简体中文",
    "繁體中文": "繁體中文",
    "Language used by this Settings window.": "此設定視窗使用的語言。",
    "Size of text and controls. Following system display settings is recommended. Other choices are previewed immediately and saved for the next opening.": "文字和控制項的大小。建議跟隨系統顯示設定。其他選項會立即預覽，並在下次開啟時繼續使用。",
    "Follow system display settings": "跟隨系統顯示設定",
    "Experimental Linux: offline tools only. COMSOL execution is disabled. Semantic search is not accepted.": "Linux 為實驗性支援，僅提供離線工具。COMSOL 執行已停用。語意搜尋尚未通過驗收。",
    "Safety-first default for new users. It offers fewer operations, which lowers the risk of an unintended change. Choose it while learning or when you only need to open and inspect models, manage jobs, run careful single-point checks, or search manuals.": "面向新手的安全預設選項。它提供的操作較少，可降低誤操作風險。學習階段，或只需要開啟和查看模型、管理工作、進行謹慎的單點檢查或搜尋手冊時，請選擇此項。",
    "Recommended for most users. It covers ordinary FEM model building and result export, and includes tools for making a Windows standalone package. Choose it for general simulation work that does not need a specialist profile.": "建議大多數使用者選擇。它涵蓋一般 FEM 建模和結果匯出，也包含製作 Windows standalone 套件的工具。一般模擬不需要專用 profile 時，請選擇此項。",
    "For optical and metasurface work. Adds materials, field review, Wave Optics checks, point audits, and staged parameter workflows to Core.": "適合光學和超表面工作。在 Core 基礎上增加材料、場結果查看、Wave Optics 檢查、單點稽核和分階段參數流程。",
    "Isolated Electrochemistry Module profile. Adds electrochemistry discovery, interface creation, electrode reaction, and electrolyte tools to Core. These tools are not available in the default or Full profiles.": "隔離的電化學模組 profile。在 Core 基礎上增加電化學發現、介面建立、電極反應和電解質工具。這些工具在預設或 Full profile 中不可用。",
    "For testing extra helpers that are broader or less mature. Use it only when a required tool is missing from the safer profiles, and check every output carefully.": "適合測試範圍更廣或尚未成熟的額外工具。只有在較安全的 profile 缺少所需工具時才使用，並仔細檢查每項輸出。",
    "For old workflows that need nearly every tool. It keeps older broad path behavior and has weaker file containment. New users should not choose it.": "適合需要幾乎全部工具的舊流程。它保留較寬鬆的舊路徑行為，檔案範圍保護較弱；新使用者不應選擇。",
    "Offline model inspection for computers without COMSOL. Only solver-free read-only inspection tools are available; nothing here can start COMSOL or Java.": "為未安裝 COMSOL 的電腦提供的離線模型檢查。僅提供求解器無關的唯讀檢查工具；此處任何功能都不會啟動 COMSOL 或 Java。",
    "Folder for working files and locks. Use an ASCII-only path. \nExample: %PROGRAMDATA%\\comsol_mcp\\runtime": "存放工作檔案和鎖定資料的資料夾。路徑只能含 ASCII 字元。\n範例：%PROGRAMDATA%\\comsol_mcp\\runtime",
    "Optional separate folder for resumable jobs. Leave it empty to use the runtime folder. \nExample: %PROGRAMDATA%\\comsol_mcp\\runtime\\jobs": "可選的可恢復工作資料夾。留空時使用執行目錄。\n範例：%PROGRAMDATA%\\comsol_mcp\\runtime\\jobs",
    "Folders where COMSOL MCP may read your .mph files. Chinese paths are supported. \nExample: %LOCALAPPDATA%\\comsol_mcp\\models": "COMSOL MCP 可以讀取 .mph 檔案的資料夾。支援中文路徑。\n範例：%LOCALAPPDATA%\\comsol_mcp\\models",
    "Folder where COMSOL MCP writes results and evidence. Use an ASCII-only path. \nExample: %PROGRAMDATA%\\comsol_mcp\\artifacts": "COMSOL MCP 寫入結果和證據的資料夾。路徑只能含 ASCII 字元。\n範例：%PROGRAMDATA%\\comsol_mcp\\artifacts",
    "Folder where COMSOL Multiphysics 6.4 is installed. \nExample: C:\\COMSOL64\\Multiphysics": "COMSOL Multiphysics 6.4 的安裝資料夾。\n範例：C:\\COMSOL64\\Multiphysics",
    "Java folder used by COMSOL. Auto-detect can fill this value. \nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre": "COMSOL 使用的 Java 資料夾，可由自動偵測填入。\n範例：C:\\COMSOL64\\Multiphysics\\java\\win64\\jre",
    "JDK folder used by COMSOL. Auto-detect can fill this value. \nExample: C:\\COMSOL64\\Multiphysics\\java\\win64\\jre": "COMSOL 使用的 JDK 資料夾，可由自動偵測填入。\n範例：C:\\COMSOL64\\Multiphysics\\java\\win64\\jre",
    "Enable optional interactive collaboration with a COMSOL Desktop connected to a local Server. This feature composes with every tool profile.": "啟用與連線到本機 Server 的 COMSOL Desktop 的可選互動協作。此功能可與任意工具 profile 組合使用。",
    "Enable the COMSOL Model Manager tools for the selected profile. This is a separate optional feature and stays off unless you enable it here.": "為所選工具 profile 啟用 COMSOL Model Manager 工具。這是一個獨立的選用功能，只有在啟用後才會開啟。",
    "Experimental progressive tool-schema delivery. It is off by default and only changes discovery pagination; it does not enable tools or change permissions.": "實驗性的漸進式工具 schema 下發。此開關預設關閉，僅改變 discovery 分頁方式；不會啟用任何工具，也不會改變權限。",
    "Allow saving a derived copy back to the COMSOL Model Manager. This is separate from shared Desktop collaboration. Opening, running, and downloading models work without it.": "允許把衍生副本儲存回 COMSOL Model Manager。此開關獨立於共享 Desktop 協作。未開啟時仍可開啟、執行與下載模型。",
    "Check that execution results and scientific conclusions are reported separately.": "檢查執行結果和科學結論是否分開說明。",
    "Check saved result files and their hashes.": "檢查儲存的結果檔案及其雜湊。",
    "Check that summary statements match the saved result values.": "檢查摘要說明是否與儲存的結果數值一致。",
    "Check that a resumed job uses the same producer and driver.": "檢查恢復工作是否使用相同的產生器和驅動程式。",
    "Manual sources and lexical search": "手冊來源與詞彙搜尋",
    "Optional semantic search": "可選語意搜尋",
    "Enable local keyword search for installed or copied PDF manuals. This is off by default because COMSOL manuals may not be installed.": "啟用已安裝或複製到本機的 PDF 手冊關鍵字搜尋。由於安裝 COMSOL 時可能未安裝手冊，此功能預設關閉。",
    "Folder scanned recursively when generating the manual index. Choose the folder containing the PDF manuals.": "產生手冊索引時遞迴掃描的資料夾。請選擇包含 PDF 手冊的資料夾。",
    "SQLite FTS5/BM25 index used by manual_search. Enter an ASCII-only SQLite file or destination folder. A folder uses lexical_manuals.sqlite3.": "manual_search 使用的 SQLite FTS5/BM25 索引。請輸入僅含 ASCII 字元的 SQLite 檔案或目標資料夾；資料夾會使用 lexical_manuals.sqlite3。",
    "Enable optional semantic manual-search tools for the selected profile. This feature requires prepared local indexes and a search model.": "為所選 profile 啟用可選的語意手冊搜尋工具。此功能需要預先準備本機索引和搜尋模型。",
    "Optional folder containing the prepared semantic vector index. It is independent from the SQLite lexical index.": "存放已準備語意向量索引的可選資料夾。它與 SQLite 詞彙索引相互獨立。",
    "Optional folder containing the local semantic-search model. \nExample: %LOCALAPPDATA%\\comsol_mcp\\semantic\\models": "存放本機語意搜尋模型的可選資料夾。\n範例：%LOCALAPPDATA%\\comsol_mcp\\semantic\\models",
    "Optional name that identifies who owns the COMSOL session.": "用於說明誰在使用 COMSOL 工作階段的可選名稱。",
    (
        "One transport value. 'python' keeps the direct Python entry "
        "point. 'shim' opts into the Rust launcher."
    ): "傳輸方式單值。'python' 保持 Python 直連入口；'shim' 選用 Rust 啟動器。",
    "Absolute path to the shim binary. Required when transport is 'shim'.": "shim 二進位的絕對路徑。transport 為 'shim' 時必需。",
    "Expected SHA-256 of the shim binary. Required when transport is 'shim'.": "shim 二進位的預期 SHA-256。transport 為 'shim' 時必需。",
    "Version the verified shim binary reports. Set by the switch confirmation.": "已驗證的 shim 獨立程式回報的版本。由切換確認寫入。",
    "Target triple the verified shim binary reports. Set by the switch confirmation.": "已驗證的 shim 獨立程式回報的目標平台三元組。由切換確認寫入。",
    "Python interpreter that runs the server. The standalone launcher starts the server with it.": "執行伺服器的 Python 直譯器。獨立啟動器透過它啟動伺服器。",
    "Where the trusted SHA-256 came from: a project release or a manual import.": "受信任的 SHA-256 的來源：專案發布版本或手動匯入。",
    "Repository that published the release.": "發布該版本的儲存庫。",
    "Release tag that published the asset.": "發布該檔案的版本標籤。",
    "Name of the release asset the SHA-256 belongs to.": "該 SHA-256 對應的發布檔名。",
    "Digest the source published. It equals the expected SHA-256.": "來源公布的摘要。它等於預期的 SHA-256。",
    "When the source was last verified.": "上次核實來源的時間。",
    "Python interpreter": "Python 直譯器",
    "Use the interpreter of this window": "使用本視窗所在的直譯器",
    "Get from GitHub release": "從 GitHub 發布版本取得",
    "Download": "下載",
    "SHA-256 source: GitHub release {tag} ({asset}), verified {time}.": (
        "SHA-256 來源：GitHub 發布版本 {tag}（{asset}），核實時間 {time}。"
    ),
    "SHA-256 source: entered by hand ({time}).": "SHA-256 來源：手動輸入（{time}）。",
    "SHA-256 source: not recorded.": "SHA-256 來源：未記錄。",
    "Verified against GitHub release {tag}: this file is {asset}.": (
        "已對照 GitHub 發布版本 {tag} 核實：此檔案即 {asset}。"
    ),
    " (from the offline copy)": "（來自離線副本）",
    "{file} is not the released {asset} of {tag}. Its SHA-256 is {sha256}.": (
        "{file} 不是 {tag} 發布的 {asset}。其 SHA-256 為 {sha256}。"
    ),
    "No launcher file at {path}. The release {tag} provides {asset}.": (
        "{path} 處沒有啟動器檔案。發布版本 {tag} 提供 {asset}。"
    ),
    "(empty)": "（空）",
    "Nothing can be verified: {detail}": "無法核實任何內容：{detail}",
    "The GitHub release could not be read: {detail}": "無法讀取 GitHub 發布版本：{detail}",
    "Looking up the GitHub release...": "正在查詢 GitHub 發布版本…",
    "Downloading {asset} from GitHub release {tag}...": "正在從 GitHub 發布版本 {tag} 下載 {asset}…",
    "Generate now": "立即產生",
    "Discovery manifest: not needed for transport python.": "發現清單：transport 為 python 時不需要。",
    "Discovery manifest: ready.": "發現清單：已就緒。",
    "Discovery manifest: out of date. It is generated again at the next start.": (
        "發現清單：已過期。下次啟動時重新產生。"
    ),
    "Discovery manifest: none yet. It is generated at the next start.": "發現清單：尚無。下次啟動時產生。",
    "Discovery manifest: no interpreter is set, so it cannot be generated.": "發現清單：未設定直譯器，無法產生。",
    "Discovery manifest: the last generation failed: {detail}": "發現清單：上次產生失敗：{detail}",
    "Discovery manifest: the state is unknown: {detail}": "發現清單：狀態未知：{detail}",
    "Generating the discovery manifest...": "正在產生發現清單…",
    "The discovery manifest was not generated: {detail}": "發現清單未產生：{detail}",
    "Client configurations": "用戶端設定",
    (
        "Each agent client names the server in its own configuration file. With the "
        "standalone launcher as the entry point, a transport switch in this window "
        "changes no client file."
    ): "每個 agent 用戶端在自己的設定檔中指定伺服器。以獨立啟動器作為入口後，在本視窗切換傳輸方式不需要改動任何用戶端檔案。",
    "Update client configurations…": "更新用戶端設定…",
    "Update client configurations": "更新用戶端設定",
    (
        "Select and verify the standalone program first. The client configurations "
        "start it."
    ): "請先選擇並校驗獨立程式。用戶端設定啟動的就是它。",
    "No configuration file": "沒有設定檔",
    "The file cannot be read": "無法讀取該檔案",
    "Not configured for COMSOL MCP": "未設定 COMSOL MCP",
    "Already up to date": "已是最新",
    "Needs the update": "需要更新",
    "The entry has a shape this window does not edit": "該條目的結構本視窗不編輯",
    (
        "Each agent client names the server in its own configuration file. The change "
        "below brings the COMSOL MCP entry to the one entry point. Each edit keeps a "
        "backup copy beside the file."
    ): "每個 agent 用戶端在自己的設定檔中指定伺服器。下面的改動把 COMSOL MCP 條目統一到唯一入口。每次編輯都會在檔案旁保留一份備份。",
    "Scan again": "重新掃描",
    "Apply with backup": "套用（先備份）",
    "Restore last backup": "還原上次的備份",
    "Close": "關閉",
    "The client configurations cannot be read: {detail}": "無法讀取用戶端設定：{detail}",
    "{count} configuration file(s) need the update.": "{count} 個設定檔需要更新。",
    "Nothing needs an update.": "沒有需要更新的內容。",
    (
        "Update {count} configuration file(s): {clients}? A backup copy is written "
        "beside each file before the edit."
    ): "更新 {count} 個設定檔（{clients}）？編輯前會在每個檔案旁寫入一份備份。",
    "Nothing was changed.": "未做任何改動。",
    "Updated: {clients}. Each file has a backup copy beside it.": "已更新：{clients}。每個檔案旁都有一份備份。",
    "No backup to restore.": "沒有可還原的備份。",
    "Restored the backup of: {clients}.": "已還原備份：{clients}。",
    "Nothing was restored.": "未還原任何內容。",
    "Check and recover…": "檢查並還原…",
    (
        "That host answered discovery only, so the next start recovers the record on "
        "its own."
    ): "該主機只應答過發現請求，下次啟動會自行還原這條記錄。",
    "That host started a worker.": "該主機啟動過 worker。",
    "That host was the server.": "該主機就是伺服器。",
    "That host may have started a server.": "該主機可能啟動過伺服器。",
    "A previous {mode} host (PID {pid}) left its record. {detail}": (
        "上一個 {mode} 主機（PID {pid}）留下了記錄。{detail}"
    ),
    "Check and recover": "檢查並還原",
    "answered discovery only; no worker was started": "只應答過發現請求；沒有啟動 worker",
    "started a worker": "啟動過 worker",
    "was the server": "就是伺服器",
    "No record is kept.": "沒有留下記錄。",
    "The previous host is running or cannot be verified. Close its client normally.": (
        "上一個主機仍在執行或無法核實。請正常關閉它的用戶端。"
    ),
    "That host {phase}.": "該主機{phase}。",
    "What the machine found": "機器核實到的結果",
    (
        "Nothing of the previous host remains. The next start recovers the record on "
        "its own."
    ): "上一個主機沒有留下任何處理程序。下次啟動會自行還原這條記錄。",
    "The record could not be proven clean: {reason}": "無法證明這條記錄已經清理乾淨：{reason}",
    "Recovery is refused: {reason}": "還原被拒絕：{reason}",
    "Processes still attributable to the previous host:": "仍可歸屬到上一個主機的處理程序：",
    "Stop these first. Nothing is stopped for you.": "請先結束這些處理程序。本視窗不會替你結束任何處理程序。",
    (
        "The machine could not read the containment of the previous host. Your "
        "confirmation covers only that."
    ): "機器無法讀取上一個主機的遏止範圍。你的確認只涵蓋這一項。",
    "{count} process(es) are still attributed to the previous host.": "仍有 {count} 個處理程序可歸屬到上一個主機。",
    "The record can be recovered now.": "現在可以還原這條記錄。",
    "The next start recovers the record on its own.": "下次啟動會自行還原這條記錄。",
    "Recover now": "立即還原",
    (
        "Confirm that nothing from the previous host (PID {pid}) is still running. Its "
        "record is archived, then removed. Nothing is stopped."
    ): "請確認上一個主機（PID {pid}）沒有任何處理程序仍在執行。它的記錄會先歸檔，再被移除。本視窗不會結束任何處理程序。",
    "Recovered. The record is archived as {name}.": "已還原。記錄已歸檔為 {name}。",
    "The record was not recovered: {reason}": "記錄未被還原：{reason}",
    "That host answered discovery only.": "該主機只應答過發現請求。",
    (
        "That host started a worker, which ended with it, so the next start recovers "
        "the record on its own."
    ): "該主機啟動過 worker，worker 已隨它結束，下次啟動會自行還原這條記錄。",
    "Enter a valid absolute path or clear this setting.": "請輸入有效的絕對路徑，或清除此項。",
    "Enter an ASCII-only full path, or leave this setting empty.": "請輸入僅含 ASCII 字元的完整路徑，或將此項留空。",
    "Enter a valid absolute path.": "請輸入有效的絕對路徑。",
    "Enter a valid value for this setting.": "請輸入此設定允許的有效值。",
    "Required setting is missing.": "缺少必要設定。",
    "Unknown setting is not supported.": "不支援未知設定。",
    "Disable evidence check?": "要停用證據檢查嗎？",
    "Disabling an evidence check makes future results not fully verified. Continue?": "停用證據檢查後，後續結果將不再是完整驗證狀態。是否繼續？",
    "Restart required": "需要重新啟動",
    "Invalid settings": "設定無效",
    "Correct every highlighted field before saving.": "請先修正所有標紅欄位，再儲存。",
    "Save failed": "儲存失敗",
    "Settings were not saved. Close conflicting editors and try again.": "設定未儲存。請關閉衝突的編輯器後再試一次。",
    "Discard changes?": "要捨棄變更嗎？",
    "Close without saving the current edits?": "是否捨棄目前的編輯並關閉視窗？",
    "The configured COMSOL root is not a supported 6.4 installation.": "目前的 COMSOL 根目錄不是受支援的 6.4 安裝。",
    "Multiple COMSOL 6.4 installations were found. Choose one manually.": "偵測到多個 COMSOL 6.4 安裝，請手動選擇。",
    "No supported COMSOL 6.4 installation was found.": "找不到受支援的 COMSOL 6.4 安裝。",
    "Replace existing values?": "要取代現有值嗎？",
    "Auto-detect would replace these settings: {keys}": "自動偵測將取代這些設定：{keys}",
    "Settings conflict": "設定衝突",
    "The settings file changed outside this editor. Close this window and reopen settings.": "設定檔已被其他程式修改。請關閉此視窗並重新開啟設定。",
    "The selected language catalog is unavailable; English is active.": "所選語言資源無法使用，目前已切換為英文。",
    "No writable settings file exists. Rebuild canonical settings now?\n\nChoose No to exit without writing.": "目前沒有可寫入的設定檔。現在建立標準設定嗎？\n\n選擇「否」將直接結束且不寫入檔案。",
    "Another settings editor is active. Close it and reopen settings.": "另一個設定編輯器正在執行。請先關閉它，再重新開啟設定。",
    "Settings could not be prepared safely.": "無法安全地準備設定檔。",
    "Settings are missing or damaged. Preserve them and rebuild defaults?": "設定檔遺失或已損壞。是否保留原檔並重建預設設定？",
    "Generate Index": "產生索引",
    "Generate manual index": "產生手冊索引",
    "Starting index worker...": "正在啟動索引工作程序……",
    "Cancelling safely...": "正在安全取消……",
    "{percent}% — {files}/{total_files} PDF(s), {pages}/{total_pages} page(s){source}": "{percent}% — {files}/{total_files} 個 PDF，{pages}/{total_pages} 頁{source}",
    "Replace existing index?": "要取代現有索引嗎？",
    "A validated new index will atomically replace the existing file. Continue?": "驗證通過的新索引將原子取代現有檔案。是否繼續？",
    "Choose both the PDF folder and SQLite index file first.": "請先同時選擇 PDF 資料夾和 SQLite 索引檔案。",
    "Index generation could not start. Check the selected paths and permissions.": "無法啟動索引產生。請檢查所選路徑和權限。",
    "Manual index ready": "手冊索引已就緒",
    "Indexed {pdfs} PDF(s) and {pages} page(s). Corpus fingerprint: {fingerprint}": "已索引 {pdfs} 個 PDF、{pages} 頁。語料指紋：{fingerprint}",
    "Index generation failed": "索引產生失敗",
    "The index worker stopped without a completion receipt.": "索引工作程序已停止，但未回傳完成憑據。",
    "Index generation cancelled": "已取消索引產生",
    "Temporary files were removed and the previous index was preserved.": "暫存檔案已清理，原有索引保持不變。",
    "Manual search is not ready": "手冊搜尋尚未就緒",
    "Choose or generate a valid SQLite manual index before enabling search.": "請先選擇或產生有效的 SQLite 手冊索引，再啟用搜尋。",
    "Semantic search is not ready": "語意搜尋尚未就緒",
    "Enable manual search and choose valid lexical, semantic-index, and model assets first.": "請先啟用手冊搜尋，並選擇有效的詞彙索引、語意索引和模型資源。",
    "The standalone program path must be absolute.": "獨立程式路徑必須是絕對路徑。",
    "The file cannot be read.": "無法讀取該檔案。",
    "Enter the published SHA-256 first.": "請先輸入已發布的 SHA-256。",
    "The program did not run to report its version.": "該程式未能執行以回報版本。",
    "Unrecognized program: it is not a shim binary.": "無法識別的程式：它不是 shim 獨立程式。",
    "Version mismatch: this program is {found}, the package expects {expected}.": "版本不匹配：該程式為 {found}，本套件需要 {expected}。",
    "Platform mismatch: this program targets {found}; this computer needs {expected}.": "平台不匹配：該程式面向 {found}；本機需要 {expected}。",
    "Verified. SHA-256, version and platform match. Version: {version} ({platform})": "校驗通過。SHA-256、版本和平台皆匹配。版本：{version}（{platform}）",
    "Current state": "目前狀態",
    "Configured mode: {mode}": "已設定的模式：{mode}",
    "Verified active host: {mode} (a restart is required for the configured mode)": "已驗證的執行中主機：{mode}（需重新啟動後已設定的模式才生效）",
    "Verified active host: none": "已驗證的執行中主機：無",
    "Active host: UNKNOWN ({parts})": "執行中主機：未知（{parts}）",
    "Verified active hosts: {parts}": "已驗證的執行中主機：{parts}",
    "Before switching, close every agent session that uses this server (including the one that opened this window). The button refuses while any server process is running or any state is UNKNOWN.": "切換前，請關閉所有使用本伺服器的 agent 連線（包括幫你開啟本視窗的那個）。只要有伺服器程序在執行或任何狀態未知，按鈕都會拒絕切換。",
    "Save or discard the other changes before switching transport.": "切換傳輸方式前，請先儲存或放棄其他修改。",
    "Refused: the standalone program must pass verification before switching to Rust shim mode.": "已拒絕：切換到 Rust shim 模式前，獨立程式必須通過校驗。",
    "Refused: server processes are still running ({found}). Close them and try again.": "已拒絕：仍有伺服器程序在執行（{found}）。請關閉後重試。",
    "Refused: the running state is UNKNOWN ({found}). Resolve it (or grant access) and try again.": "已拒絕：執行狀態未知（{found}）。請先解決（或授予存取權限）後重試。",
    "Refused: the change is not valid ({detail}).": "已拒絕：該修改無效（{detail}）。",
    "Saved: configured mode is now {mode}. It becomes active only after an agent client starts it; this window does not claim it is active.": "已儲存：已設定的模式現在是 {mode}。只有在 agent 用戶端啟動它之後才會生效；本視窗不會聲稱它已在執行。",
}


for _table in (ZH_CN, ZH_TW):
    for _old, _new in _LAUNCHER_MESSAGES.items():
        _table[_new] = (
            _table[_old].replace("桌面快捷方式", "应用启动器").replace("桌面捷徑", "應用程式啟動器")
        )


def _header(language: str) -> str:
    plural = (
        "nplurals=1; plural=0;" if language.startswith("zh_") else "nplurals=2; plural=(n != 1);"
    )
    return (
        f"Project-Id-Version: comsol-mcp {GUI_RELEASE}\n"
        "MIME-Version: 1.0\n"
        "Content-Type: text/plain; charset=UTF-8\n"
        "Content-Transfer-Encoding: 8bit\n"
        f"Language: {language}\n"
        f"Plural-Forms: {plural}\n"
    )


def _quoted(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\t", "\\t")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )
    return f'"{escaped}"'


def _render_po(language: str, translations: dict[str, str]) -> bytes:
    lines = [
        "# Generated deterministically; edit the generator, not this file.",
        'msgid ""',
        f"msgstr {_quoted(_header(language))}",
        "",
    ]
    for message in MESSAGE_IDS:
        lines.extend((f"msgid {_quoted(message)}", f"msgstr {_quoted(translations[message])}", ""))
    return ("\n".join(lines).rstrip() + "\n").encode("utf-8")


def _render_pot() -> bytes:
    lines = [
        "# Generated deterministic gettext template for COMSOL MCP Settings.",
        'msgid ""',
        f"msgstr {_quoted(_header(''))}",
        "",
    ]
    for message in MESSAGE_IDS:
        lines.extend((f"msgid {_quoted(message)}", 'msgstr ""', ""))
    return ("\n".join(lines).rstrip() + "\n").encode("utf-8")


def _compile_mo(language: str, translations: dict[str, str]) -> bytes:
    catalog = {"": _header(language), **translations}
    keys = sorted(catalog)
    encoded_ids = [key.encode("utf-8") for key in keys]
    encoded_values = [catalog[key].encode("utf-8") for key in keys]
    count = len(keys)
    original_table = 28
    translated_table = original_table + count * 8
    original_strings = translated_table + count * 8
    translated_strings = original_strings + sum(len(item) + 1 for item in encoded_ids)

    chunks = [struct.pack("<7I", 0x950412DE, 0, count, original_table, translated_table, 0, 0)]
    offset = original_strings
    for item in encoded_ids:
        chunks.append(struct.pack("<2I", len(item), offset))
        offset += len(item) + 1
    offset = translated_strings
    for item in encoded_values:
        chunks.append(struct.pack("<2I", len(item), offset))
        offset += len(item) + 1
    chunks.append(b"\0".join(encoded_ids) + b"\0")
    chunks.append(b"\0".join(encoded_values) + b"\0")
    return b"".join(chunks)


def expected_files() -> dict[Path, bytes]:
    inventories = {
        "en": {message: message for message in MESSAGE_IDS},
        "zh_CN": ZH_CN,
        "zh_TW": ZH_TW,
    }
    for language, translations in inventories.items():
        if set(translations) != set(MESSAGE_IDS) or any(
            not value for value in translations.values()
        ):
            raise ValueError(f"{language} catalog is incomplete")
    result = {LOCALE_ROOT / f"{DOMAIN}.pot": _render_pot()}
    for language, translations in inventories.items():
        base = LOCALE_ROOT / language / "LC_MESSAGES" / DOMAIN
        result[base.with_suffix(".po")] = _render_po(language, translations)
        result[base.with_suffix(".mo")] = _compile_mo(language, translations)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    mismatches = []
    for path, expected in expected_files().items():
        if args.check:
            if not path.is_file() or path.read_bytes() != expected:
                mismatches.append(path.relative_to(ROOT).as_posix())
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected)
    if mismatches:
        raise SystemExit("locale files are stale: " + ", ".join(mismatches))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
