# Windows 虚拟桌面热键切换工具

这是一个纯 Python 的 Windows 小工具，用于通过全局热键快速切换虚拟桌面，并支持两种运行方式：

- `Tkinter` 图形界面（默认）：用户可配置热键并保存
- CLI 命令行模式（`--cli`）：自动尝试候选热键并常驻监听

## 1. 功能简介

- 全局热键切换到上一个/下一个虚拟桌面
- 支持自定义“上一个 / 下一个 / 退出”热键
- GUI 配置自动保存到 `hotkey_config.json`
- CLI 模式自动尝试多组候选热键，减少冲突导致的启动失败
- 无第三方依赖，使用 Python 标准库即可运行

## 2. 环境要求

- 操作系统：Windows 10 / 11
- Python：3.9+（推荐 3.10 或更新）
- Tkinter：Python 常见发行版默认自带（GUI 模式需要）

## 3. 快速开始

在 `cmd` 中执行：

```bat
cd /d E:\www\hotkey
python -u .\desktop_switcher.py
```

默认会启动 Tkinter 界面。

如需使用旧命令行模式：

```bat
python -u .\desktop_switcher.py --cli
```

## 4. GUI 模式使用说明（默认）

启动 GUI 后可看到 3 个输入框：

- 上一个桌面热键
- 下一个桌面热键
- 退出脚本热键

支持格式示例：

- `F8`
- `Ctrl + Alt + Q`
- `Ctrl + Shift + Alt + Left`

操作流程建议：

1. 修改热键
2. 点击“保存配置”
3. 点击“启动监听”
4. 在日志区确认实际生效的热键

配置会写入脚本同目录的 `hotkey_config.json`。

## 5. CLI 模式热键策略（`--cli`）

CLI 模式会按顺序尝试切换热键（前一桌面 / 后一桌面）：

1. `F8 / F9`
2. `Ctrl + Alt + Q / Ctrl + Alt + E`
3. `Ctrl + Alt + Left / Ctrl + Alt + Right`
4. `Ctrl + Shift + Alt + Left / Ctrl + Shift + Alt + Right`

CLI 模式按顺序尝试退出热键：

1. `F10`
2. `F12`
3. `Ctrl + Alt + X`

> 注意：实际生效组合以启动日志打印为准。

## 6. 退出方式

- GUI 模式：点击“停止监听”，或按配置中的退出热键
- CLI 模式：按启动日志中的退出热键，或在终端按 `Ctrl + C`

终端无响应时可强制结束：

```bat
taskkill /F /IM python.exe
```

## 7. 常见问题排查

### Q1：按热键没反应

请依次确认：

1. 是否有至少两个虚拟桌面（先按 `Win + Ctrl + D` 新建一个）
2. 是否按了“当前日志中显示”的热键，而不是旧配置
3. 脚本进程是否仍在运行（可用任务管理器或 `tasklist` 检查）

### Q2：GUI 提示热键无法注册

- 该热键可能被系统或其他软件占用
- 请更换组合后重试（建议先用 `F8/F9/F10` 一组验证）

### Q3：输入热键格式报错

目前支持：

- 修饰键：`Ctrl` / `Alt` / `Shift` / `Win`
- 主键：`A-Z`、`0-9`、`F1-F24`、`Left/Right/Up/Down` 等常见键
- 每个热键必须且只能有 1 个主键

### Q4：控制台中文乱码

可先执行：

```bat
chcp 65001
```

然后重新运行脚本。

## 8. 文件说明

- `desktop_switcher.py`：主程序（GUI + CLI）
- `hotkey_config.json`：GUI 模式保存的热键配置（首次保存后生成）
- `README.md`：用户使用文档
- `TECHNICAL_DESIGN.md`：技术规划与设计实现文档

## 9. 后续可扩展方向

- 托盘图标（显示状态、点击退出）
- 开机自启动
- 打包为单文件可执行程序（`.exe`）
