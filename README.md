# 健康提醒 (Health Reminder)

Windows 桌面健康提醒软件，帮助养成健康习惯。

## 功能

### ⏱ 提醒设置
- 💧 **喝水提醒**：每30分钟提醒喝水
- 🏃 **运动提醒**：每60分钟提醒运动
- 👁 **眼保健操**：20-20-20护眼法则
- 🪑 **久坐提醒**：每45分钟提醒站起来

### 📋 每日活动打卡
- 自定义活动项目（俯卧撑、哑铃、学习等）
- 进度追踪和统计
- 每日数据自动记录

### 其他特性
- 深色主题 UI（Catppuccin Mocha）
- 系统托盘运行
- 开机自启选项
- 窗口可调整大小
- 本地 JSON 数据存储

## 运行要求

- Windows 10/11
- Python 3.13+
- tkinter（Python 内置）

## 使用方法

### 方式一：双击启动
运行 `启动健康提醒.bat`

### 方式二：命令行启动
```powershell
$env:TCL_LIBRARY="C:\Users\你的用户名\AppData\Local\Programs\Python\Python313\tcl\tcl8.6"
$env:TK_LIBRARY="C:\Users\你的用户名\AppData\Local\Programs\Python\Python313\tcl\tk8.6"
python health_reminder.py
```

## 配置

运行后自动生成 `config.json`，包含：
- 提醒间隔设置
- 每日活动列表
- 今日统计数据
- 每日活动记录

## 截图

（待添加）

## 许可

MIT License