# DSA 频谱分析仪控制程序

基于 PyQt5 的 Rigol DSA875 频谱分析仪远程控制界面，通过 VISA/SCPI 协议（TCP/IP）与设备通信。

## 设备要求

- Rigol DSA875 频谱分析仪（固件 00.01.01 及以上）
- 设备与电脑处于同一局域网
- 默认 VISA 地址：`TCPIP0::192.168.2.5::inst0::INSTR`

## 安装

```bash
pip install -r requirements.txt
```

依赖项：
- PyVISA >= 1.14 — VISA 通信库
- PyVISA-py >= 0.7 — 纯 Python VISA 后端（无需安装 NI-VISA 驱动）
- numpy >= 2.0 — 数据处理
- matplotlib >= 3.9 — 绘图
- PyQt5 >= 5.15 — GUI 框架

## 运行

```bash
python main.py
```

## 文件结构

```
DSA/
├── main.py             # 程序入口
├── src/
│   ├── __init__.py
│   ├── dsa.py          # 设备驱动层 (SCPI 通信)
│   └── ui.py           # PyQt5 图形界面
├── requirements.txt    # Python 依赖
├── .gitignore
└── README.md
```

- **main.py** — 启动入口，仅负责初始化 Qt 应用并打开主窗口
- **src/dsa.py** — 封装 SCPI 命令的设备驱动类，包含参数读写、扫描控制、数据采集
- **src/ui.py** — PyQt5 界面，包含连接管理、参数设置、数据捕获与保存

## 功能说明

### 连接管理

| 操作 | 说明 |
|------|------|
| 连接 | 输入 VISA 资源字符串连接设备，失败自动重试一次 |
| 断开 | 断开当前连接 |
| 连接时重置 | 复选框控制是否在连接时发送 `*RST` 复位设备（默认关闭） |

### 参数设置

点击"应用设置"将以下参数一次性下发到设备并触发扫描：

| 参数 | 范围 | 说明 |
|------|------|------|
| 中心频率 | 0 – 7.5 GHz | 单位 Hz，支持科学计数法（如 `3.7e9`） |
| 扫宽 | 0 – 7.5 GHz | 单位 Hz |
| RBW | 1 / 3 / 10 / 30 / 100 / 300 kHz | 分辨率带宽 |
| 视分比 (VBW/RBW) | 0.001 – 1000 | 视频带宽与分辨率带宽的比值 |
| 参考电平 | – | 单位 dBm |
| 输入衰减 | – | 单位 dB |
| 幅度间隔 | 0.1 – 20 dB/格 | Y 轴每格刻度 |
| 扫描次数 | 1 – 9999 | 单次扫描模式下执行几次扫描 |
| 扫描时间 | AUTO 或手动指定（秒） | 设为 AUTO 由设备自动选择 |
| 平均次数 | – | 视频/功率平均的次数 |
| 迹线 | TRACE1 / TRACE2 / TRACE3 | 选择操作的迹线 |
| 迹线类型 | 清除写入 / 视频平均 / 功率平均 / 最大保持 / 最小保持 / 关闭 | 迹线的工作模式 |
| 扫描模式 | 单次 / 连续 | 单次扫描完成后停止；连续模式持续扫描 |

参数设置界面会自动检查中心频率和扫宽是否超出设备范围（0 – 7.5 GHz）。

### 数据捕获与保存

| 操作 | 说明 |
|------|------|
| 捕获 | 读取设备当前指定迹线的频谱数据，显示在图表中，并记录到左侧列表 |
| 保存 | 将当前选中的捕获数据导出为 CSV 文件（频率, 幅度） |
| 双击列表项 | 切换显示对应的捕获数据 |

## 扫描模式说明

### 单次扫描

设置参数后执行指定次数的扫描，完成后自动停止。功率平均和视频平均模式下，界面会实时显示平均进度。

### 连续扫描

设备持续进行扫描，直到用户手动断开或切换模式。适用于需要实时观察频谱变化的场景。

## 迹线类型说明

| 模式 | SCPI 命令 | 说明 |
|------|-----------|------|
| 清除写入 | WRITe | 每次扫描清除旧数据并写入新数据 |
| 视频平均 | VIDeoavg | 对多次扫描结果进行视频平均 |
| 功率平均 | POWeravg | 对多次扫描结果进行功率平均 |
| 最大保持 | MAXHold | 保留所有扫描中的最大值 |
| 最小保持 | MINHold | 保留所有扫描中的最小值 |
| 关闭 | BLANk | 关闭该迹线显示 |

## 程序化使用 (src/dsa.py)

`dsa` 类可以独立于 GUI 使用：

```python
from src.dsa import dsa

# 连接设备（默认不复位）
client = dsa("TCPIP0::192.168.100.189::inst0::INSTR")

# 读取设备信息
print(client.idn)

# 设置参数
client.set_center_freq(3.7e9)      # 中心频率 3.7 GHz
client.set_freq_span(10e6)         # 扫宽 10 MHz
client.set_rbw(10e3)               # RBW 10 kHz
client.ref_level = -30             # 参考电平 -30 dBm
client.atten = 10                  # 输入衰减 10 dB

# 初始化功率平均扫描并执行
client.init(trace="TRACE2", mode="POWeravg", average_count=20, sweep_count=20)
client.perform_sweep(sweep_count=20, need_wait=True)

# 读取频谱数据
x, y = client.get_spectrum(display=False, trace="TRACE2")
print(f"数据点数: {len(x)}, 频率范围: {x[0]/1e9:.3f} - {x[-1]/1e9:.3f} GHz")

# 断开连接
client.close()
```

### 可用属性

| 属性 | 读写 | SCPI 命令 |
|------|------|-----------|
| `idn` | 只读 | `*IDN?` |
| `freq_center` | 读写 | `:SENS:FREQ:CENT` |
| `freq_span` | 读写 | `:SENS:FREQ:SPAN` |
| `rbw` | 读写 | `:SENS:BAND:RES` |
| `vbw` | 读写 | `:SENS:BAND:VID` |
| `vbw_ratio` | 读写 | `:SENS:BAND:VID:RAT` |
| `ref_level` | 读写 | `:DISPlay:WINDow:TRACe:Y:RLEVel` |
| `scale_div` | 读写 | `:DISP:WIN:TRAC:Y:PDIV` |
| `atten` | 读写 | `:SENS:POW:ATT` |

## 已知限制

- DSA875 不支持通过 SCPI 命令读取设备截图文件，因此未提供截图功能
- 设备通信超时为 10 秒，大数据量传输时可能需要调整 (`instr.timeout`)
