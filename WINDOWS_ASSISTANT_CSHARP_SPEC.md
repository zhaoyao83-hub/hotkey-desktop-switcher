# Windows 系统辅助工具 Spec（C# 可实行版）

## 1. 文档信息

| 项 | 内容 |
|---|---|
| 文档名称 | `WINDOWS_ASSISTANT_CSHARP_SPEC.md` |
| 版本 | `v1.0-feasible` |
| 状态 | `Draft` |
| 基线来源 | `Windows全能系统辅助工具（AI Native MCP-Skill版）功能设计文档.pdf` V2.0 |
| 运行平台 | Windows 10 / Windows 11（x64） |
| 技术栈 | .NET 8、WPF、MCP（C# SDK）、Vanara / PInvoke |
| 目标读者 | 开发者、测试、大赛评审、后续维护者 |

## 2. 文档目的

本文档在 PDF 原设计基础上，**仅保留 C# 技术栈下可稳定实现、可演示、可交付的能力**，明确：

1. V1.0 必做范围（P0）与建议范围（P1）；
2. 必须降级或移出版本的范围（Non-Goals）；
3. 双交付形态：本地 WPF 客户端 + MCP Skill 服务；
4. 可执行的模块接口、里程碑与验收标准。

**设计原则：**

- GUI 与 MCP **共用同一套 Skill 执行层**，禁止重复实现业务逻辑；
- 系统底层操作优先使用 .NET 标准 API，复杂 Win32 使用 Vanara / PInvoke；
- AI 编排依赖外部 LLM（Trae / Cursor），本地只做 Skill 暴露与固定工作流；
- 所有高风险操作必须：备份 → 确认 → 日志 → 可回滚。

---

## 3. 产品定位（可实行版）

### 3.1 一句话描述

一款基于 C# 的 Windows 系统辅助工具，提供托盘 GUI 与标准 MCP Skill 服务，覆盖热键、定时、代理、网络诊断、截图、开机项、系统监控等高频运维场景，并支持 2–3 条可演示的跨模块自动化链路。

### 3.2 双交付形态

| 形态 | 面向用户 | 交付物 |
|---|---|---|
| **本地 GUI 客户端** | 普通用户 | 单文件或自包含 `.exe`，托盘常驻，可视化配置 |
| **MCP Skill 服务** | AI / 开发者 | stdio MCP Server，Trae IDE 可接入全部 Skill |

### 3.3 与 PDF 原设计的差异说明

| PDF 原设计 | 本 Spec 决策 | 原因 |
|---|---|---|
| V1.0 11 个 Skill 全满血 | V1.0 实现 **7 个核心 Skill** + 2 个简化 Skill | 工程量与安全复杂度控制 |
| AI Agent 通用编排引擎 | 外部 LLM 调用 MCP + **3 条预置工作流** | 本地通用 Agent 成本高、收益有限 |
| 内存 < 20MB | 目标 **< 50MB 常驻**（典型场景 < 40MB） | .NET 可优化但 20MB 需 NativeAOT 且功能裁剪 |
| 启动 < 0.5s | 目标 **< 1s 冷启动** | 自包含发布 + WPF 初始化现实值 |
| 摄像头硬件级禁用 | 改为 **占用检测 + 告警 + 结束进程** | Windows 无稳定统一禁用 API |
| 轻量安全扫描 + AI 评级 + 一键修复 | 改为 **启发式体检 + 人工确认修复** | 避免做成杀毒软件 |
| 键鼠侧键宏 / 全局钩子宏录制 | 移入 **V1.1** | 钩子稳定性与杀软兼容风险高 |

---

## 4. 技术架构

### 4.1 分层结构

```
┌─────────────────────────────────────────────────────┐
│  交互层                                              │
│  ┌──────────────────┐    ┌──────────────────────┐  │
│  │ WPF GUI + 托盘    │    │ MCP Server (stdio)   │  │
│  └────────┬─────────┘    └──────────┬───────────┘  │
└───────────┼─────────────────────────┼──────────────┘
            │                         │
            ▼                         ▼
┌─────────────────────────────────────────────────────┐
│  Skill 编排层                                        │
│  SkillRegistry / WorkflowEngine（预置工作流）         │
└─────────────────────────┬───────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│  Skill 执行层（7+2 Skills，统一接口）                 │
└─────────────────────────┬───────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│  Windows 底层引擎层                                   │
│  Win32 / Registry / WMI / Process / Network         │
└─────────────────────────────────────────────────────┘
```

### 4.2 推荐解决方案结构

```
WindowsAssistant/
├── src/
│   ├── WindowsAssistant.App/          # WPF 主程序 + 托盘
│   ├── WindowsAssistant.Mcp/            # MCP Server 入口（可同进程或独立 exe）
│   ├── WindowsAssistant.Core/           # 配置、日志、权限、备份回滚
│   ├── WindowsAssistant.Skills/         # 全部 Skill 实现
│   ├── WindowsAssistant.Workflows/      # 预置跨 Skill 工作流
│   └── WindowsAssistant.Windows/        # Win32/PInvoke/WMI 封装
├── tests/
│   └── WindowsAssistant.Skills.Tests/
├── docs/
│   ├── MCP_SKILLS_API.md
│   └── WORKFLOWS.md
└── WindowsAssistant.sln
```

### 4.3 核心 NuGet 依赖

| 包 | 用途 |
|---|---|
| `ModelContextProtocol` 或社区 MCP C# SDK | MCP Server |
| `CommunityToolkit.Mvvm` | WPF MVVM |
| `Vanara.PInvoke.User32, Shell32, ...` | Win32 API |
| `System.Management` | WMI 查询 |
| `Hardcodet.NotifyIcon.Wpf` | 托盘图标 |

可选（P1）：

| 包 | 用途 |
|---|---|
| `Windows.Media.Ocr` / Tesseract | OCR |
| `ScreenRecorderLib` 或自研 GDI+ 帧采集 | GIF 录屏 |

### 4.4 Skill 统一接口

```csharp
public interface ISkill
{
    string Name { get; }           // 如 "hotkey"
    string DisplayName { get; }    // 如 "全局热键"
    SkillResult Execute(SkillRequest request);
}

public record SkillRequest(
    string Action,
    IReadOnlyDictionary<string, object?> Parameters,
    SkillContext Context
);

public record SkillResult(
    bool Success,
    object? Data,
    string? ErrorCode,
    string Message
);
```

所有 Skill 入参 / 出参 / 错误码在 `docs/MCP_SKILLS_API.md` 中标准化。

---

## 5. V1.0 Skill 范围

### 5.1 P0 — 必做（7 个）

#### Skill 1：HotkeySkill（全局热键）

**可实现能力：**

- 全局组合键注册 / 注销（`RegisterHotKey` + 消息循环）
- 热键绑定到任意 Skill 动作（不仅限于桌面切换）
- 冲突检测（配置内重复 + 注册失败提示）
- 规则启用 / 禁用、持久化 JSON
- 保留动作：`switch_desktop_prev` / `switch_desktop_next`

**V1.0 不做：**

- 键鼠侧键重映射
- 宏录制与回放
- 低级键盘钩子（`WH_KEYBOARD_LL`）

**关键 API：** `RegisterHotKey`, `UnregisterHotKey`, `SendInput`

---

#### Skill 2：ScheduleSkill（定时调度）

**可实现能力：**

- 一次性 / 每日 / 每周 cron 式调度
- 触发动作：关机、重启、休眠、锁屏、执行指定 Skill
- 任务列表 CRUD、执行日志、失败重试（最多 3 次）
- 与 HotkeySkill / ProxySkill 联动（定时切换代理）

**V1.0 不做：**

- 自然语言自动生成 cron（交给外部 LLM 解析后写入配置）
- 复杂条件分支（如「连续两次网络失败才…」→ 用 Workflow 实现）

**实现方式：** `System.Threading.Timer` + 持久化任务队列；系统级可靠性要求高时可写 Windows 计划任务。

---

#### Skill 3：ProxyManageSkill（代理管理）

**可实现能力：**

- 读取 / 设置系统代理（注册表 `Internet Settings`）
- 多套命名配置（办公 / 居家 / 开发 / 直连）
- 手动代理（IP:Port）与 PAC URL 模式
- 内网绕过地址（`<local>` + 自定义域名列表）
- 一键开启 / 关闭代理、切换配置组
- 修改前自动备份注册表项，失败回滚
- 代理端口 TCP 连通性测试

**V1.0 不做：**

- PAC 脚本内容深度解析与劫持检测
- 自动识别运营商劫持（仅提供连通性测试结果）

**关键路径：**

```
HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings
  ProxyEnable, ProxyServer, AutoConfigURL, ProxyOverride
```

---

#### Skill 4：NetworkDiagnoseSkill（网络诊断）

**可实现能力：**

- 网卡列表、当前 IP / 网关 / DNS
- Ping 网关、Ping 公网 DNS（114.114.114.114 / 8.8.8.8）
- Traceroute（`tracert` 解析或 raw socket 简化版）
- 外网 HTTP 连通测试（HEAD 请求）
- 代理链路检测（对比直连 vs 代理）
- 一键修复：刷新 DNS（`ipconfig /flushdns`）、重置 Winsock（需管理员 + 确认）、清理 ARP 缓存
- 故障分类（规则引擎）：本地网卡 / 网关 / DNS / 代理 四类

**V1.0 不做：**

- 实时网速悬浮窗（P1）
- 端口扫描（P1）
- Hosts 可视化编辑器（P1）

---

#### Skill 5：ScreenshotSkill（截图）

**可实现能力：**

- 全屏 / 主屏 / 指定矩形区域截图
- 延时截图（1–10 秒）
- 保存到本地路径 + 写入剪贴板
- 多显示器基础支持（逐屏枚举）

**V1.0 不做（P1）：**

- 窗口截图（需 DWM 缩略图或 Graphics Capture）
- 标注、马赛克、GIF 录屏
- OCR 文字识别

**实现方式：** `Graphics.CopyFromScreen` 或 Windows Graphics Capture（Win11 优先）。

---

#### Skill 6：WindowDesktopSkill（窗口与桌面）

**可实现能力：**

- 虚拟桌面：上一页 / 下一页 / 新建 / 关闭（已有 Python 逻辑可迁移）
- 窗口：置顶、取消置顶、最小化、关闭（按 HWND 或进程名）
- 获取前台窗口信息（标题、进程名、HWND）

**V1.0 不做：**

- 桌面布局保存与恢复
- 分屏布局（Win+方向键可文档引导，不程序化）
- 桌面图标隐藏

---

#### Skill 7：SystemMonitorSkill（系统监控）

**可实现能力：**

- CPU / 内存 / 磁盘占用率（`PerformanceCounter` / WMI）
- 网络上下行速率（采样两次差值）
- 进程 Top N（按 CPU 或内存）
- 一键清理：触发 `GC.Collect` + 空工作集（效果有限，需 UI 说明）

**V1.0 不做：**

- 硬件温度（部分机器 WMI 无数据，P1 可选）
- 一键「深度优化」（避免虚假宣传）

---

### 5.2 P1 — 建议做（2 个简化版）

#### Skill 8：StartupControlSkill（开机项管控 · 简化）

**可实现能力：**

- 扫描来源：启动文件夹、注册表 Run/RunOnce（HKCU + HKLM）
- 列表展示：名称、路径、来源、启用状态
- 启用 / 禁用（改注册表或移出启动文件夹，需确认）
- 基础签名检查（`Authenticode` 有无签名）

**V1.0 不做：**

- 计划任务 / 服务全量扫描
- 风险 AI 评级
- 后台实时监控新增自启

---

#### Skill 9：ClipboardSkill（剪贴板 · 基础）

**可实现能力：**

- 读取 / 写入文本剪贴板
- 固定常用文本片段（本地 JSON 存储，热键粘贴）
- 剪贴板历史（最近 20 条，内存 + 可选持久化）

**V1.0 不做：**

- 图片剪贴板历史
- 云同步

---

### 5.3 明确不做（V1.0 Non-Goals）

| 模块 | 说明 |
|---|---|
| SecurityScanSkill（完整版） | 不做病毒查杀、浏览器劫持修复、一键批量修复 |
| MediaDeviceSkill（硬件禁用） | 不做驱动级摄像头禁用；P1 仅做麦克风音量 / 静音 + 占用进程列表 |
| 键鼠宏 / 侧键 | 钩子方案留 V1.1 |
| AI 通用 Agent 引擎 | 不本地实现 LLM；通过 MCP 交给 Trae |
| 配置云同步 | V1.1 |
| 语音指令 | V1.1 |
| Linux / macOS | 不在范围 |

---

## 6. 预置工作流（跨 Skill 联动）

V1.0 实现 **3 条固定工作流**，用于大赛演示「AI 自愈」概念，不实现通用 DAG 引擎。

### Workflow A：网络异常自愈

```
触发：手动 / ScheduleSkill 定时 / MCP 复合调用
  1. NetworkDiagnoseSkill.run_full_diagnose
  2. 若 外网超时 && 代理已启用：
       a. ProxyManageSkill.disable_proxy
       b. NetworkDiagnoseSkill.reset_dns
       c. NetworkDiagnoseSkill.run_full_diagnose（复检）
  3. ScreenshotSkill.capture_fullscreen → 保存到 %Desktop%\诊断报告_yyyyMMdd_HHmmss.png
  4. 返回结构化报告 JSON
```

### Workflow B：离岗防护（简化版）

```
触发：系统闲置 >= N 分钟（默认 5，可配置）
  1. 记录当前代理配置 ID
  2. ProxyManageSkill.disable_proxy
  3. 系统锁屏（LockWorkStation）
  4. 用户唤醒后：
       a. 恢复先前代理配置
       b. 写日志
```

**V1.0 不做：** 摄像头关闭（无稳定 API）；仅锁屏 + 断代理。

### Workflow C：定时办公切换

```
触发：ScheduleSkill 每日 09:00 / 18:00
  1. ProxyManageSkill.switch_profile("office" | "home")
  2. 写执行日志
  3. （可选）ScreenshotSkill 保存切换确认截图
```

工作流定义格式（JSON）：

```json
{
  "id": "wf_network_heal",
  "name": "网络异常自愈",
  "steps": [
    { "skill": "network", "action": "run_full_diagnose" },
    { "skill": "network", "action": "branch_on_result", "params": { "..." : "..." } }
  ]
}
```

---

## 7. MCP 服务设计

### 7.1 部署模式

**推荐：双 exe，共享 Core 类库**

| 程序 | 说明 |
|---|---|
| `WindowsAssistant.exe` | WPF GUI + 内嵌 Skill 层 |
| `WindowsAssistant.Mcp.exe` | 纯控制台 MCP Server，stdio 通信 |

两者引用相同的 `WindowsAssistant.Skills` 项目，配置文件共用 `%AppData%\WindowsAssistant\`。

### 7.2 MCP Tool 映射

每个 Skill 的 `action` 映射为一个 MCP Tool，命名规范：`{skill}_{action}`。

示例：

| MCP Tool | 说明 |
|---|---|
| `hotkey_list` | 列出所有热键规则 |
| `hotkey_add` | 新增热键规则 |
| `proxy_get_status` | 获取当前代理状态 |
| `proxy_switch_profile` | 切换代理配置组 |
| `network_diagnose` | 执行完整网络诊断 |
| `network_fix_dns` | 刷新 DNS |
| `screenshot_capture` | 截图 |
| `schedule_create` | 创建定时任务 |
| `workflow_run` | 执行预置工作流 |
| `monitor_get_stats` | 获取系统占用 |

### 7.3 统一返回结构

```json
{
  "success": true,
  "data": { },
  "error_code": null,
  "message": "操作成功",
  "timestamp": "2026-07-08T08:00:00+08:00"
}
```

### 7.4 权限与安全

| 操作级别 | 示例 | 策略 |
|---|---|---|
| 只读 | 查询代理、诊断、监控 | 直接执行 |
| 普通写 | 切换代理、增删热键 | 写日志 + 备份 |
| 高危 | Winsock 重置、删开机项、改 HKLM | MCP 返回 `confirmation_required`；GUI 弹窗二次确认 |
| 禁止 | 删系统文件、改驱动 | 不实现 |

---

## 8. GUI 客户端设计

### 8.1 基础特性（P0）

1. **托盘常驻**：`NotifyIcon`，右键菜单：
   - 打开主面板
   - 一键开关代理
   - 网络诊断
   - 截图
   - 退出
2. **主窗口**：左侧导航 + 右侧内容区，对应各 Skill 配置页
3. **全局状态栏**：监听状态、当前代理配置、最近操作
4. **操作日志面板**：筛选（级别 / Skill / 时间）、导出 CSV
5. **配置持久化**：`%AppData%\WindowsAssistant\config.json`
6. **导入 / 导出**：热键、代理、定时任务配置

### 8.2 各面板范围

| 面板 | P0 内容 |
|---|---|
| 热键映射 | 规则 CRUD、绑定 Skill 动作、启停监听 |
| 定时调度 | 任务 CRUD、执行日志 |
| 代理管理 | 配置组 CRUD、切换、连通测试 |
| 网络诊断 | 一键诊断、修复按钮、结果展示 |
| 截图 | 模式选择、延时、保存路径 |
| 系统监控 | 实时刷新占用率（2s 间隔） |
| 开机项 | 简化列表 + 启用禁用 |
| 工作流 | 3 条预置流启用 / 参数配置 |
| 关于 | 版本、日志目录、MCP 启动说明 |

### 8.3 AI 对话入口（P0 简化）

- 主窗口底部：**「复制 MCP 连接说明」** 按钮 + 常用指令示例
- 不做内置 LLM 聊天框；用户通过 Trae IDE 连接 MCP 实现自然语言操控
- 提供 `docs/TRAEE_MCP_SETUP.md` 接入教程

---

## 9. 数据模型

### 9.1 顶层配置

```json
{
  "version": "1.0",
  "app": {
    "auto_start_listener": false,
    "minimize_to_tray": true,
    "log_level": "info",
    "idle_lock_minutes": 5
  },
  "proxy_profiles": [],
  "hotkey_rules": [],
  "schedules": [],
  "workflows": [],
  "clipboard_pins": []
}
```

### 9.2 热键规则

```json
{
  "id": "rule_001",
  "name": "切换居家代理",
  "enabled": true,
  "hotkey": "Ctrl + Alt + H",
  "action": {
    "skill": "proxy",
    "action": "switch_profile",
    "params": { "profile_id": "home" }
  }
}
```

### 9.3 代理配置组

```json
{
  "id": "home",
  "name": "居家代理",
  "mode": "manual",
  "proxy_server": "127.0.0.1:7890",
  "pac_url": null,
  "bypass_list": "<local>;192.168.*;10.*"
}
```

---

## 10. 非功能需求（C# 现实目标）

| 指标 | 目标值 | 备注 |
|---|---|---|
| 常驻内存 | < 50MB | 典型 30–40MB；不含 OCR/GIF |
| 冷启动 | < 1s | 自包含单文件发布 |
| MCP 简单调用 | < 200ms | 查询类 |
| MCP 诊断/截图 | < 5s | 允许异步返回 progress |
| 空闲 CPU | ≈ 0% | 无监控面板打开时停止高频采样 |
| 规则规模 | ≥ 100 条热键 | 超出时降级提示 |
| 崩溃率 | 单 Skill 异常不影响主进程 | 全局异常捕获 + 日志 |

### 10.1 稳定性

1. 注册表 / 代理修改：**修改前备份到** `%AppData%\WindowsAssistant\backups\`
2. 配置文件损坏：回退默认 + 弹窗提示
3. 管理员操作：`app.manifest` 声明 `requireAdministrator` 仅用于 `-Admin` 子命令或提权子进程，默认不以管理员运行

### 10.2 发布

```powershell
dotnet publish src/WindowsAssistant.App -c Release -r win-x64 --self-contained -p:PublishSingleFile=true
dotnet publish src/WindowsAssistant.Mcp -c Release -r win-x64 --self-contained -p:PublishSingleFile=true
```

---

## 11. 从现有 Python 项目迁移

| Python 模块 | C# 对应 | 迁移说明 |
|---|---|---|
| `desktop_switcher.py` 热键解析 | `HotkeyParser.cs` | 语法规则沿用 `HOTKEY_MAPPER_SPEC.md` |
| `RegisterHotKey` / 消息循环 | `HotkeyBackend.cs` | ctypes → Vanara P/Invoke |
| `SendInput` 桌面切换 | `DesktopSwitcher.cs` | 逻辑 1:1 迁移 |
| `hotkey_config.json` | `config.json` | 扩展字段，提供迁移脚本或首次导入 |
| Tkinter GUI | WPF `MainWindow.xaml` | 完全重写 |

**迁移策略：** 先迁移 HotkeySkill + WindowDesktopSkill 验证架构，再并行开发 Proxy / Network。

---

## 12. 里程碑

### M1 — 基础框架（1 周）

- [ ] 解决方案骨架 + Core（配置 / 日志 / 备份）
- [ ] HotkeySkill + WindowDesktopSkill
- [ ] WPF 主窗口 + 托盘 + 热键面板
- [ ] 从 Python 功能回归：F8/F9 桌面切换

### M2 — 核心 Skill（2 周）

- [ ] ProxyManageSkill
- [ ] NetworkDiagnoseSkill
- [ ] ScheduleSkill
- [ ] ScreenshotSkill（基础）
- [ ] 对应 GUI 面板

### M3 — MCP + 工作流（1 周）

- [ ] MCP Server exe + 全部 P0 Tool 暴露
- [ ] Workflow A / B / C
- [ ] `MCP_SKILLS_API.md` + Trae 接入文档

### M4 — 完善与交付（1 周）

- [ ] SystemMonitorSkill + StartupControlSkill（简化）+ ClipboardSkill（基础）
- [ ] 导入导出、日志导出
- [ ] 单文件发布、冒烟测试、演示脚本

**合计预估：5 周（1 人全职）或 8–10 周（业余）**

---

## 13. 验收标准

### 13.1 功能验收（P0）

1. GUI 可 CRUD 热键 / 代理 / 定时任务并持久化
2. 托盘菜单可一键切换代理、执行网络诊断、截图
3. MCP Server 可被 Trae 连接，至少 15 个 Tool 可调用
4. Workflow A 可端到端跑通并产出截图报告
5. 代理切换前后注册表备份可一键还原
6. 重启应用后配置与监听状态正确恢复

### 13.2 稳定性验收

1. 单 Skill 执行异常不导致进程退出
2. 配置文件损坏可恢复默认
3. 热键冲突有明确错误提示
4. 连续 200 次热键触发无崩溃

### 13.3 大赛演示清单

1. Trae 自然语言：「切换到居家代理」→ MCP 调用成功
2. Trae：「诊断网络，有问题就关代理并截图」→ Workflow A
3. GUI：托盘切换代理 + 实时日志
4. 定时任务：每日 18:00 自动切换代理配置

---

## 14. V1.1 展望

| 功能 | 说明 |
|---|---|
| MediaDeviceSkill | 麦克风静音 / 音量、占用进程检测与告警 |
| Screenshot 增强 | 窗口截图、标注、Windows OCR |
| SecurityHealthSkill | 启发式体检（Hosts、代理劫持、无签名进程） |
| 键鼠侧键 / 宏 | 评估杀软兼容后实施 |
| 内置 AI 对话 | WebView2 + 用户自备 API Key（可选） |
| NativeAOT | 进一步压缩体积与启动时间 |
| Hosts 编辑器 / 端口扫描 | 网络模块增强 |

---

## 15. 风险登记

| 风险 | 影响 | 缓解 |
|---|---|---|
| 代理注册表结构因 Windows 版本差异 | 切换失败 | 多版本测试 + 备份回滚 |
| Winsock 重置需管理员 | 用户误操作 | 二次确认 + 默认隐藏 |
| 低级钩子被杀软拦截 | 宏功能不可用 | V1.0 不做钩子 |
| MCP SDK 版本变动 | 接口不兼容 | Pin 版本 + 集成测试 |
| 大赛时间不足 | 无法完成 P1 | 保证 P0 + Workflow A + MCP 文档 |

---

## 16. 参考文档

- 原产品设计：`Windows全能系统辅助工具（AI Native MCP-Skill版）功能设计文档.pdf`
- 热键语法：`HOTKEY_MAPPER_SPEC.md`
- 现有实现：`desktop_switcher.py`（迁移参考）
- MCP 协议：https://modelcontextprotocol.io

---

*本文档描述的是基于 C# 的可交付范围，而非 PDF 全量承诺。评审答辩时应主动说明降级项与 V1.1 路线，以体现工程可行性。*
