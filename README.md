# Dota Chess JARVIS

Dota 自走棋实时 AI 助手。通过屏幕截图识别当前局面，实时推荐阵容策略。

**全程本地推理，不读游戏内存，不上传任何数据。**

## 环境要求

- Windows 10/11
- Python 3.10+（已验证 3.14 可用）
- Intel Arc 显卡（OpenVINO 加速）或任何 CPU

## 安装

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 使用流程

### 第一步：演示模式（验证 UI，无需游戏）

```bat
.venv\Scripts\python.exe main.py --demo
```

### 第二步：采集训练数据

启动 Dota 2 并进入自走棋，然后运行：

```bat
.venv\Scripts\python.exe tools/capture_dataset.py
```

在商店刷出不同棋子时按 `Ctrl+Alt+C` 截图（无需切换窗口，游戏内直接按），尽量每种棋子截 20+ 张。

按 `Ctrl+Alt+Q` 退出采集工具。

如需自定义触发键（默认 C）：

```bat
.venv\Scripts\python.exe tools/capture_dataset.py --hotkey f
```

这样截图快捷键就变成 `Ctrl+Alt+F`。

### 第三步：标注数据

安装并打开 LabelImg：

```bat
pip install labelImg
labelImg dataset/images/train dataset/data.yaml
```

每个棋子头像画一个矩形框，标注对应英雄名称。

### 第四步：训练模型

```bat
.venv\Scripts\python.exe scripts/train.py --epochs 100
```

训练完成后自动导出 OpenVINO 格式到 `models/hero_yolo_openvino/`。

### 第五步：实时运行

```bat
.venv\Scripts\python.exe main.py
```

启动 Dota 2 进入自走棋后，悬浮窗会自动识别并给出建议。

## 工具

| 命令 | 作用 |
|------|------|
| `tools/roi_calibrator.py` | 可视化调整 ROI 区域（适配不同分辨率）|
| `tools/capture_dataset.py` | 游戏内快速截图采集数据集 |
| `scripts/train.py` | 训练 + 导出 OpenVINO 模型 |
| `main.py --demo` | 演示模式，注入假数据测试 UI |
| `main.py --mock <图片路径>` | 使用截图测试识别效果 |

## 项目结构

```
dota_chess_jarvis/
├── main.py                  # 入口
├── capture/
│   └── screen_capture.py    # dxcam 截图 + ROI 裁剪
├── recognition/
│   ├── hero_detector.py     # YOLOv8n 棋子识别
│   └── number_ocr.py        # RapidOCR 数字识别
├── engine/
│   ├── game_state.py        # GameState 数据结构
│   └── strategy.py          # 策略库 + 评分推荐
├── ui/
│   └── overlay.py           # PyQt6 透明悬浮窗
├── models/
│   └── hero_yolo_openvino/  # 训练后的 OpenVINO 模型（训练后生成）
├── data/
│   ├── formations.json      # 阵容策略库
│   └── heroes.json          # 英雄属性数据
├── dataset/                 # 训练数据集（自行采集）
├── scripts/
│   └── train.py             # 训练脚本
└── tools/
    ├── roi_calibrator.py    # ROI 可视化校准
    └── capture_dataset.py   # 数据集采集
```

## 性能目标

| 阶段 | 目标延迟 |
|------|---------|
| 截图 | < 10ms |
| YOLO 推理 | < 30ms（OpenVINO） |
| OCR | < 20ms |
| 策略计算 | < 5ms |
| **端到端** | **< 100ms** |

## 操作提示

- `Alt + 鼠标左键拖动` ：移动悬浮窗位置
- ROI 默认适配 1920×1080。其他分辨率请运行 `roi_calibrator.py` 调整

## 技术栈

- 截图：`dxcam`（DirectX 低延迟）
- 检测：`ultralytics YOLOv8n` + `OpenVINO`
- OCR：`rapidocr-onnxruntime`
- UI：`PyQt6`
