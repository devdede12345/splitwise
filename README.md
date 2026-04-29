# Windows Panel

Windows 本地系统监控面板。读取真实系统数据，打包为独立 .exe 可执行文件。

## 一键构建 EXE

双击 `build.bat`，或在 PowerShell 中运行：

```powershell
.\build.bat
```

脚本会自动完成：

1. 创建 Python 虚拟环境 `.venv`
2. 安装所有依赖（Flask / psutil / pywebview / pyinstaller / pywin32）
3. 用 PyInstaller 打包为单文件 EXE

构建完成后，输出文件位于：

```text
dist\WinPanel.exe
```

**双击 `WinPanel.exe` 即可运行**，无需安装 Python。

## 开发模式运行

如果不想打包，也可以直接运行：

```powershell
.\run.bat
```

## 真实数据

读取的 Windows 真实数据包括：

- CPU 占用率、核心数、频率
- 内存占用、已用/总量
- C 盘占用、已用/总量
- 网络上下行实时速度、累计收发量
- 本机 IP、WiFi SSID
- 电池百分比、充放电状态、剩余时间
- 显示器分辨率、刷新率
- 主机名、开机时间、系统运行时长
- 温度与风扇（取决于硬件/驱动）

## 文件结构

```text
app.py                 主程序（Flask + pywebview 原生窗口）
panel.spec             PyInstaller 打包配置
build.bat              一键构建 EXE
run.bat                开发模式启动
requirements.txt       Python 依赖
templates/index.html   页面结构
static/styles.css      深色配色 + 等宽字体
static/app.js          前端实时刷新与图表绘制
```

## 前置条件

构建 EXE 需要 Python 3.10+（安装时勾选 "Add python.exe to PATH"）。
生成的 `WinPanel.exe` 可拷贝到任意 Windows 机器直接运行，不需要 Python。
