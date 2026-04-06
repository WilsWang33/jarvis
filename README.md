# Dota Chess JARVIS

Dota 自走棋实时 AI 助手。通过屏幕截图识别商店与界面文字，结合本地策略库给出阵容与操作建议。

**全程本地推理，不读游戏内存，不上传任何数据。**

## 环境要求

- Windows 10/11
- Python 3.10+（已验证 3.14 可用）
- 能跑 RapidOCR / PyQt6 即可（可选 GPU 加速，非必须）

## 安装

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**不要将 `.venv` 提交到 Git。** 仓库已包含 `.gitignore`（忽略 `.venv/`、`__pycache__/` 等）；依赖以 `requirements.txt` 为准，各环境自行创建虚拟环境。

## 启动方式

| 方式 | 说明 |
|------|------|
| `run_live.bat` | **实盘**：截图 + OCR + 策略（双击即可，需先建好 `.venv`） |
| `.\run.ps1` 或 `.\run.ps1 main.py` | 同上，PowerShell 下强制 UTF-8，中文日志正常 |
| `.\run.ps1 main.py --demo` 或 `run_demo.bat` | **仅演示**：注入固定假数据、**不截图**，状态栏显示「演示模式 \| 非真实数据」 |
| `.venv\Scripts\python.exe -X utf8 main.py` | 实盘，命令行等价写法 |

打真局请务必 **不要** 加 `--demo`；若悬浮窗一直显示演示文案，说明仍在演示模式。

## 使用流程

### 1. 演示模式（只测 UI，无需游戏）

```bat
run_demo.bat
```

或：

```bat
.venv\Scripts\python.exe main.py --demo
```

### 2. 校准商店棋子名称区域（OCR 必做）

商店英雄名通过 **RapidOCR** 读取 `data/slot_config.json` 里配置的裁剪框。分辨率或界面比例变化时需要重新校准：

```bat
.venv\Scripts\python.exe tools\calibrate_slots.py --image <你的全屏截图路径>
```

按提示保存后，会更新 `data/slot_config.json`。

### 3. 实盘运行

先启动 Dota 2 并进入自走棋，再执行：

```bat
run_live.bat
```

或 `main.py`（无 `--demo`）。程序会查找标题为 `Dota 2` / `Dota2` 的窗口并用 dxcam 截取客户区。

### 4. （可选）采集数据集 / YOLO 路线

若仍要走检测模型训练（与当前默认 OCR 商店方案并行）：

```bat
.venv\Scripts\python.exe tools/capture_dataset.py
```

游戏内 `Ctrl+Alt+C` 截图，`Ctrl+Alt+Q` 退出。自定义热键示例：`--hotkey f` → `Ctrl+Alt+F`。

标注与训练见原流程：

```bat
pip install labelImg
labelImg dataset/images/train dataset/data.yaml
.venv\Scripts\python.exe scripts/train.py --epochs 100
```

## 商店刷新与推理触发

推理线程并 **非** 对每一帧做 OCR，而是用 **商店条 ROI** 的帧间差异决定是否重跑：

- 对 `frame.shop` 计算相邻帧 uint8 BGR 的 **平均绝对差**；超过阈值则认为商店画面有变化（含刷新），触发识别。
- 另设 **定时兜底**（约每 2.5 秒）：即使差分未过阈值也会跑一次，避免金币/回合等仅靠差分漏更新。

阈值与间隔定义在 `main.py` 顶部常量（`FRAME_DIFF_THRESHOLD`、`FORCE_INFERENCE_SEC`），可按机器与界面动画强度微调。

## 策略与数据

- `engine/strategy.py`：加载 `data/formations.json`、`data/heroes.json`；`formations.json` 内 `_synergy_effects` 为羁绊说明数据源；阵容评分结合 **羁绊阈值进度**、核心棋重叠与 carry 加成；`synergy_tips` 会展示当前激活羁绊效果与下一档目标。
- `heroes.json` 中 `备注` 等非棋子条目会被策略加载时过滤。

## 工具与命令速查

| 命令 | 作用 |
|------|------|
| `tools/calibrate_slots.py` | 校准商店 5 格名称 OCR 区域 → `data/slot_config.json` |
| `tools/roi_calibrator.py` | 可视化调整截图 ROI（分辨率适配） |
| `tools/capture_dataset.py` | 游戏内截图采集数据集 |
| `scripts/train.py` | YOLO 训练 + 导出 OpenVINO（可选） |
| `main.py` | 实盘主程序 |
| `main.py --demo` | 演示模式，假数据 |
| `main.py --mock <图片路径>` | 单张截图测试识别 |

## 项目结构（摘要）

```
dota_chess_jarvis/
├── main.py                  # 入口（推理线程 + 帧差/定时门控）
├── run.ps1                  # PowerShell 启动（UTF-8）
├── run_live.bat             # 实盘快捷启动
├── run_demo.bat             # 演示快捷启动
├── capture/
│   └── screen_capture.py    # dxcam 截图 + ROI 裁剪
├── recognition/
│   ├── hero_detector.py     # 商店英雄：RapidOCR + heroes.json 匹配
│   └── number_ocr.py        # 金币/等级/回合等数字 OCR
├── engine/
│   ├── game_state.py        # GameState
│   └── strategy.py          # 策略引擎（羁绊 + 阵容评分）
├── ui/
│   └── overlay.py           # PyQt6 透明悬浮窗
├── data/
│   ├── formations.json      # 阵容与 _synergy_effects
│   ├── heroes.json          # 英雄费用/种族/职业
│   └── slot_config.json     # 商店名称 OCR 裁剪框（校准生成）
├── models/                  # 可选 YOLO/OpenVINO 输出目录
├── dataset/                 # 数据集与说明文档
├── scripts/
└── tools/
```

## 性能目标（量级）

| 阶段 | 目标 |
|------|------|
| 截图 | 低延迟（dxcam） |
| 商店 OCR + 数字 OCR | 视 CPU/GPU，通常百毫秒级内可接受 |
| 策略计算 | 毫秒级 |

端到端延迟受是否触发 OCR、模型与分辨率影响；推理线程内另有最小间隔（`INFERENCE_INTERVAL_MS`）与差分门控。

## 操作提示

- 悬浮窗 **标题栏** 可左键拖动；有关闭按钮。
- ROI 默认按常见 1920×1080 比例估算；若数字/商店位置不准，请用 `roi_calibrator.py` / `calibrate_slots.py` 调整。

## 技术栈

- 截图：`dxcam`（DirectX）
- 商店英雄名：`rapidocr-onnxruntime` + 槽位校准
- 数字 OCR：`rapidocr-onnxruntime`
- UI：`PyQt6`
- 可选：`ultralytics` YOLO + OpenVINO（训练脚本路线）
