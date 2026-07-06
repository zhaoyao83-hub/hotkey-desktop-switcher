# 通用热键映射工具 Spec（v1.0）

## 1. 文档信息

- 文档名称：`HOTKEY_MAPPER_SPEC.md`
- 版本：`v1.0`
- 状态：`Draft`
- 目标读者：开发者、测试、后续维护者
- 运行平台：`Windows 10/11`

## 2. 背景与目标

当前项目已具备以下能力：

- 全局热键注册/注销
- Windows 消息循环监听（`WM_HOTKEY`）
- GUI 配置入口（Tkinter）
- 配置持久化（JSON）

本 Spec 的目标是将“虚拟桌面切换脚本”升级为“通用热键映射工具”。

## 3. 产品目标（Goals）

1. 用户可通过 GUI 配置多条热键规则。
2. 每条规则可映射到不同动作（而非固定切桌面）。
3. 工具可后台常驻、可启停、可查看日志。
4. 配置可持久化，重启后自动恢复。
5. 保持零第三方依赖（Python 标准库优先）。

## 4. 非目标（Non-Goals）

1. 不在 v1.0 实现 Linux/macOS 支持。
2. 不在 v1.0 做复杂脚本语言（如 AHK 级别 DSL）。
3. 不在 v1.0 做云同步、账号系统。
4. 不在 v1.0 实现插件市场。

## 5. 术语定义

- 触发热键（Trigger）：用户按下的全局组合键。
- 动作（Action）：热键触发后执行的行为。
- 规则（Mapping Rule）：`Trigger -> Action` 的映射单元。
- 运行时（Runtime）：负责注册热键、监听消息、分发动作的后台模块。

## 6. 用户故事（User Stories）

1. 作为用户，我希望把 `Ctrl + Alt + T` 绑定为启动终端。
2. 作为用户，我希望把 `F8/F9` 绑定为桌面上一页/下一页切换。
3. 作为用户，我希望临时禁用某条规则而不是删除它。
4. 作为用户，我希望一键停止全部热键监听。
5. 作为用户，我希望看到规则注册失败的具体原因（冲突/格式错误）。

## 7. 功能范围（v1.0）

### 7.1 必做功能（P0）

1. 规则增删改查（GUI）
2. 全局启动/停止监听
3. 配置文件读写（JSON）
4. 热键合法性校验
5. 冲突检测（同配置内重复热键）
6. 运行日志（时间戳、动作结果）

### 7.2 建议功能（P1）

1. 配置导入/导出
2. 规则排序（优先级）
3. 托盘最小化运行

## 8. 动作类型定义（v1.0）

v1.0 只要求实现以下动作类型：

1. `switch_desktop_prev`：切换到上一个虚拟桌面
2. `switch_desktop_next`：切换到下一个虚拟桌面
3. `run_command`：执行命令（`subprocess`）
4. `open_app`：启动应用（可视为 `run_command` 的语义别名）
5. `send_text`：向当前焦点窗口输入文本（基础版）

说明：

- 若 `send_text` 在特定场景不稳定，允许 v1.0 标记为“实验性”。
- `run_command` 与 `open_app` 可在实现层复用同一执行器。

## 9. 数据模型设计

## 9.1 顶层配置结构

```json
{
  "version": "1.0",
  "app": {
    "auto_start_listener": false,
    "log_level": "info"
  },
  "mappings": []
}
```

## 9.2 规则结构

```json
{
  "id": "rule_001",
  "name": "切到上一个桌面",
  "enabled": true,
  "hotkey": "F8",
  "action": {
    "type": "switch_desktop_prev",
    "args": {}
  },
  "when": {
    "process_name": null
  }
}
```

字段说明：

- `id`：全局唯一，建议 UUID 或递增 ID
- `name`：规则名称，用于 UI 展示
- `enabled`：是否启用
- `hotkey`：触发热键文本，标准化后存储（如 `Ctrl + Alt + Q`）
- `action.type`：动作类型
- `action.args`：动作参数（按类型解释）
- `when.process_name`：进程条件（v1.0 可选实现）

## 10. 热键语法规范

支持修饰键：

- `Ctrl`
- `Alt`
- `Shift`
- `Win`

主键支持：

- `A-Z`
- `0-9`
- `F1-F24`
- `Left/Right/Up/Down`
- `Esc/Tab/Enter/Space/Delete/Home/End/PageUp/PageDown/Insert`

规则：

1. 一个热键必须且只能有一个主键。
2. 修饰键可 0~4 个。
3. 输入不区分大小写，但存储统一标准化格式。

示例：

- 合法：`F8`、`Ctrl + Alt + Q`、`Ctrl + Shift + Alt + Left`
- 非法：`Ctrl + Alt`（无主键）、`Q + E`（多主键）

## 11. 运行时行为规范

## 11.1 启动监听

1. 读取配置
2. 过滤 `enabled == true` 规则
3. 逐条解析热键并注册
4. 建立 `hotkey_id -> rule` 映射
5. 进入消息循环监听

若某条规则注册失败：

- 策略 A（推荐）：跳过失败规则，记录错误，继续其余规则
- 策略 B：整体启动失败

v1.0 推荐策略 A，提升可用性。

## 11.2 触发执行

1. 收到 `WM_HOTKEY`
2. 通过 `hotkey_id` 查规则
3. 异步执行动作（避免阻塞消息循环）
4. 输出执行日志（成功/失败）

## 11.3 停止监听

1. 发送退出消息或设置停止标志
2. 注销已注册全部热键
3. 清理线程状态
4. 更新 UI 状态

## 12. GUI 规范（Tkinter）

## 12.1 页面布局

1. 顶部：应用状态（未启动/监听中）
2. 中部：规则表格区
   - 列：启用、名称、热键、动作类型、参数摘要
3. 右侧或下方：规则编辑区
4. 底部：操作按钮 + 日志区

## 12.2 必备交互

1. 新增规则
2. 编辑规则
3. 删除规则
4. 启用/禁用规则
5. 保存配置
6. 启动监听 / 停止监听
7. 恢复默认规则（可选）

## 12.3 交互约束

1. 监听运行中允许编辑，但保存后需手动“重载/重启监听”才生效（v1.0 简化方案）。
2. 保存前必须做前端校验（空值、重复、格式合法）。
3. 错误通过弹窗 + 日志双通道提示。

## 13. 默认规则（v1.0）

首次启动（配置不存在）时，初始化如下默认规则：

1. `F8` -> `switch_desktop_prev`
2. `F9` -> `switch_desktop_next`
3. `F10` -> `stop_listener`（内部保留动作，不在规则列表直接删除）

说明：

- `stop_listener` 可定义为系统保留动作，用于安全退出监听。
- 若不实现 `stop_listener`，则至少保留 GUI 按钮“停止监听”。

## 14. 日志与可观测性

日志字段建议：

- `timestamp`
- `level`（info/warn/error）
- `rule_id`
- `hotkey`
- `action_type`
- `message`

示例：

- `[11:20:30] INFO rule_001 hotkey=F8 action=switch_desktop_prev 成功`
- `[11:20:31] ERROR rule_003 hotkey=Ctrl + Alt + T action=run_command 失败: 文件不存在`

## 15. 错误处理规范

1. 热键解析失败：阻止保存，提示具体错误位置
2. 热键冲突（配置内）：阻止保存
3. 热键注册失败（系统占用）：启动监听时记录失败规则，继续其他规则
4. 动作执行异常：捕获异常并记录，不使监听线程崩溃
5. 配置文件损坏：回退默认配置并提示用户

## 16. 安全与权限

1. 禁止默认执行高危命令（如删除系统目录）
2. `run_command` 建议默认关闭 `shell=True`（除非用户明确配置）
3. 所有外部命令执行结果写日志
4. 不上传、不联网传输用户配置

## 17. 性能要求

1. 空闲 CPU：接近 0%
2. 内存占用：< 100MB（目标）
3. 热键触发延迟：< 100ms（常见场景）
4. 规则规模：至少支持 100 条规则注册（可按系统能力降级）

## 18. 测试验收标准（Acceptance Criteria）

## 18.1 功能验收

1. 可创建 >= 10 条规则并持久化保存
2. 重启应用后规则仍可正确加载
3. 启动监听后，已启用规则可触发对应动作
4. 停止监听后热键全部失效（已注销）
5. 任意一条规则动作失败不影响其他规则继续生效

## 18.2 边界验收

1. 非法热键格式会被拦截
2. 重复热键会被拦截
3. 配置文件损坏可自恢复到默认配置
4. 高频触发（200+次）无崩溃

## 19. 里程碑建议

1. M1（核心引擎）
   - 数据模型 + 热键解析 + 动作分发 + JSON 持久化
2. M2（GUI 完整）
   - 规则 CRUD + 启停监听 + 日志面板
3. M3（稳定性）
   - 错误恢复 + 压测 + 文档完善
4. M4（增强）
   - 托盘、导入导出、条件规则

## 20. 后续扩展方向（v1.1+）

1. 条件触发（仅特定进程生效）
2. 组合动作（一个热键触发多个动作）
3. 延迟动作/循环动作
4. 托盘常驻 + 开机自启
5. 规则导入导出与模板市场

## 21. 实施备注

1. 代码建议拆分模块：
   - `hotkey_parser.py`
   - `runtime.py`
   - `actions.py`
   - `config_store.py`
   - `ui_tk.py`
2. 若短期仍保持单文件，也应按“解析/运行时/动作/UI”分段组织。
3. 文档驱动开发：先完成数据模型和动作接口，再填 GUI。

## 22. 跨平台兼容设计（Windows + macOS）

### 22.1 目标与边界

1. v1.x 支持 `Windows 10/11` 与 `macOS 12+`。
2. 保持同一套规则模型与 GUI，不同平台仅替换系统后端。
3. Linux 暂不纳入本阶段范围。

### 22.2 分层架构

架构拆分为三层：

1. Core 层（平台无关）
   - 配置加载/保存
   - 热键语法解析与标准化
   - 规则校验与动作分发
2. Backend 层（平台相关）
   - 全局热键注册/注销
   - 系统按键注入
   - 平台能力探测与权限检查
3. UI 层（Tkinter）
   - 规则管理与状态展示
   - 调用 Core API，不直接访问系统 API

建议目录：

- `platform/backend_base.py`
- `platform/windows_backend.py`
- `platform/macos_backend.py`
- `core/runtime.py`
- `core/actions.py`
- `ui/ui_tk.py`

### 22.3 后端接口规范（统一抽象）

建议定义统一接口，供 Core 调用：

```python
class HotkeyBackend:
    def platform_name(self) -> str: ...
    def check_permissions(self) -> tuple[bool, str]: ...
    def parse_hotkey(self, text: str): ...
    def register_hotkey(self, hotkey_id: int, hotkey_obj) -> None: ...
    def unregister_hotkey(self, hotkey_id: int) -> None: ...
    def run_loop(self, on_hotkey) -> None: ...
    def stop_loop(self) -> None: ...
    def send_key_combo(self, keys) -> None: ...
```

约束：

1. `run_loop` 必须阻塞运行，并在 `stop_loop` 后可安全退出。
2. `register_hotkey` 抛出明确异常（占用、权限、参数错误）。
3. 后端不得直接依赖 GUI 对象。

### 22.4 平台能力映射

Windows（现有能力可复用）：

1. 全局热键：`RegisterHotKey` + `WM_HOTKEY`
2. 消息循环：`GetMessageW`
3. 按键注入：`SendInput`（回退 `keybd_event`）

macOS（新增实现）：

1. 全局热键监听：`Quartz Event Tap` 或 Carbon HotKey（建议通过 `pyobjc`）
2. 按键注入：`CGEventCreateKeyboardEvent`
3. 消息循环：CoreFoundation RunLoop（由后端托管）

### 22.5 热键语义映射（Windows vs macOS）

1. 规则层统一使用逻辑键名：`Ctrl/Alt/Shift/Win`。
2. macOS 后端内部映射：
   - `Ctrl` -> `Control`
   - `Alt` -> `Option`
   - `Win` -> `Command`
3. 文档需提示用户：跨平台导入配置时，`Win` 在 macOS 等价为 `Command`。

### 22.6 权限与安全要求（macOS）

macOS 下必须处理系统权限：

1. 辅助功能（Accessibility）
2. 输入监控（Input Monitoring，视监听实现而定）

规范：

1. 启动时执行权限检测，失败时给出明确引导文案。
2. UI 提供“重新检测权限”按钮。
3. 权限不足时允许进入“只读配置模式”（可编辑规则，不可启动监听）。

### 22.7 依赖策略

1. Core 与 Windows 后端保持标准库优先。
2. macOS 后端允许引入 `pyobjc` 作为可选依赖。
3. 安装策略：
   - Windows：默认安装（无额外依赖）
   - macOS：检测缺失依赖时提示安装指令

建议安装提示：

```bash
pip install pyobjc
```

### 22.8 配置兼容策略

在配置中加入平台能力字段：

```json
{
  "version": "1.1",
  "platform": {
    "target": "auto",
    "strict_mode": false
  }
}
```

规则可选增加：

- `supported_platforms`: `["windows", "macos"]`

行为：

1. 当前平台不支持的规则显示为“已跳过”并记录日志。
2. `strict_mode=true` 时，若存在不兼容规则则拒绝启动监听。

### 22.9 测试补充（跨平台）

Windows 与 macOS 均需覆盖：

1. 热键注册/注销
2. 动作触发成功路径
3. 非法热键拦截
4. 运行中停止监听
5. 配置导入后的兼容处理

macOS 额外覆盖：

1. 未授权时的提示与降级行为
2. 授权后无需重装即可恢复监听（重启应用可接受）

### 22.10 分阶段落地计划

1. Phase A（抽象层）
   - 提取 `HotkeyBackend` 接口
   - Windows 实现迁移到 `windows_backend.py`
2. Phase B（macOS MVP）
   - 实现全局热键监听 + `run_command` 动作
   - 完成权限检测与提示
3. Phase C（功能对齐）
   - 对齐 `switch_desktop_prev/next` 与 `send_text`
   - 完成跨平台配置兼容与测试回归
