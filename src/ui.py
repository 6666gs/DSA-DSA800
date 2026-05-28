import sys
import time
from typing import Any

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from matplotlib import font_manager, rcParams
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from src.dsa import dsa


class EmittingStream:
    """重定向 stdout/stderr 到 QTextEdit"""

    def __init__(self, text_edit: QTextEdit) -> None:
        self.text_edit = text_edit

    def write(self, text: str) -> None:
        if text.strip():
            self.text_edit.append(text)

    def flush(self) -> None:
        pass


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("频谱分析仪控制UI")
        self.client: dsa | None = None
        self.captures: list[tuple[str, tuple[Any, Any]]] = []
        self.current_capture_idx: int | None = None
        self._ch_font_available: bool = self._setup_matplotlib_font()
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout()

        # --- 连接区域 ---
        conn_layout = QHBoxLayout()
        self.resource_edit = QLineEdit("TCPIP0::192.168.2.5::inst0::INSTR")
        self.connect_btn = QPushButton("连接")
        self.disconnect_btn = QPushButton("断开")
        self.status_label = QLabel("未连接")
        conn_layout.addWidget(QLabel("VISA资源:"))
        conn_layout.addWidget(self.resource_edit)
        conn_layout.addWidget(self.connect_btn)
        conn_layout.addWidget(self.disconnect_btn)
        self.rst_checkbox = QCheckBox("连接时重置")
        conn_layout.addWidget(self.rst_checkbox)
        conn_layout.addWidget(self.status_label)
        layout.addLayout(conn_layout)

        # --- 设置区域 ---
        settings_group = QGroupBox("设置")
        settings_layout = QFormLayout()

        self.scan_mode_combo = QComboBox()
        self.scan_mode_combo.addItems(["单次", "连续"])
        settings_layout.addRow("扫描模式:", self.scan_mode_combo)

        self.center_freq_edit = QLineEdit("3.7e9")
        settings_layout.addRow("中心频率 (Hz):", self.center_freq_edit)

        self.span_edit = QLineEdit("10e6")
        settings_layout.addRow("扫宽 (Hz):", self.span_edit)

        self.rbw_combo = QComboBox()
        self.rbw_combo.addItems(
            ["1 kHz", "3 kHz", "10 kHz", "30 kHz", "100 kHz", "300 kHz"]
        )
        self.rbw_combo.setCurrentIndex(2)
        settings_layout.addRow("RBW:", self.rbw_combo)

        self.vbw_ratio_combo = QComboBox()
        self.vbw_ratio_combo.addItems(
            [
                "0.001", "0.003", "0.01", "0.03", "0.1", "0.3",
                "1", "3", "10", "30", "100", "300", "1000",
            ]
        )
        self.vbw_ratio_combo.setCurrentIndex(6)
        settings_layout.addRow("视分比 (VBW/RBW):", self.vbw_ratio_combo)

        self.ref_level_edit = QLineEdit("-30")
        settings_layout.addRow("参考电平 (dBm):", self.ref_level_edit)

        self.atten_edit = QLineEdit("10")
        settings_layout.addRow("输入衰减 (dB):", self.atten_edit)

        self.scale_div_combo = QComboBox()
        self.scale_div_combo.addItems(
            [
                "0.1 dB/格", "0.2 dB/格", "0.5 dB/格", "1 dB/格",
                "2 dB/格", "5 dB/格", "10 dB/格", "20 dB/格",
            ]
        )
        self.scale_div_combo.setCurrentIndex(6)
        settings_layout.addRow("幅度间隔:", self.scale_div_combo)

        self.sweep_count_edit = QLineEdit("20")
        settings_layout.addRow("扫描次数:", self.sweep_count_edit)

        self.sweep_time_edit = QLineEdit("AUTO")
        settings_layout.addRow("扫描时间 (秒/AUTO):", self.sweep_time_edit)

        self.average_count_edit = QLineEdit("20")
        settings_layout.addRow("平均次数:", self.average_count_edit)

        self.trace_combo = QComboBox()
        self.trace_combo.addItems(["TRACE1", "TRACE2", "TRACE3"])
        self.trace_combo.setCurrentIndex(1)
        settings_layout.addRow("迹线:", self.trace_combo)

        self.trace_mode_combo = QComboBox()
        self.trace_mode_combo.addItems(
            [
                "清除写入 (Clear Write)",
                "视频平均 (Video Average)",
                "功率平均 (Power Average)",
                "最大保持 (Max Hold)",
                "最小保持 (Min Hold)",
                "关闭 (Blank)",
            ]
        )
        self.trace_mode_combo.setCurrentIndex(2)
        settings_layout.addRow("迹线类型:", self.trace_mode_combo)

        self.apply_btn = QPushButton("应用设置")
        settings_layout.addRow(self.apply_btn)
        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)

        # --- 捕获按钮 ---
        capture_layout = QHBoxLayout()
        self.capture_btn = QPushButton("捕获")
        self.save_btn = QPushButton("保存")
        capture_layout.addWidget(self.capture_btn)
        capture_layout.addWidget(self.save_btn)
        layout.addLayout(capture_layout)

        # --- 主体区域 ---
        main_layout = QHBoxLayout()
        self.capture_list = QListWidget()
        main_layout.addWidget(self.capture_list, 1)
        self.figure = Figure()
        self.canvas = FigureCanvas(self.figure)
        main_layout.addWidget(self.canvas, 3)
        layout.addLayout(main_layout)

        # --- 日志窗口 ---
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        layout.addWidget(self.log_text)

        self.setLayout(layout)

        # --- 信号绑定 ---
        self.connect_btn.clicked.connect(self._on_connect)
        self.disconnect_btn.clicked.connect(self._on_disconnect)
        self.capture_btn.clicked.connect(self._on_capture)
        self.save_btn.clicked.connect(self._on_save)
        self.capture_list.itemDoubleClicked.connect(self._on_capture_selected)
        self.apply_btn.clicked.connect(self._on_apply_settings)

        # 重定向 print 输出到日志窗口
        sys.stdout = EmittingStream(self.log_text)
        sys.stderr = EmittingStream(self.log_text)

    # ---- Matplotlib 字体 ----

    @staticmethod
    def _setup_matplotlib_font() -> bool:
        candidates = [
            "Microsoft YaHei",
            "SimHei",
            "SimSun",
            "Noto Sans CJK SC",
            "Source Han Sans CN",
            "PingFang SC",
            "Heiti SC",
        ]
        installed = {f.name for f in font_manager.fontManager.ttflist}
        for name in candidates:
            if name in installed:
                current = rcParams.get("font.sans-serif", [])
                rcParams["font.sans-serif"] = [name] + list(current)
                rcParams["font.family"] = "sans-serif"
                rcParams["axes.unicode_minus"] = False
                return True
        rcParams["axes.unicode_minus"] = False
        return False

    # ---- 连接 / 断开 ----

    def _on_connect(self) -> None:
        resource = self.resource_edit.text()
        if self.client:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None
        try:
            self.status_label.setText("正在连接...")
            QApplication.processEvents()
            try:
                rst = self.rst_checkbox.isChecked()
                self.client = dsa(resource, rst=rst)
            except Exception:
                print("第一次连接失败，正在重试...")
                time.sleep(1)
                self.client = dsa(resource, rst=rst)
            device_id = self.client.idn
            self.status_label.setText(f"已连接: {device_id}")
        except Exception as e:
            self.status_label.setText("连接失败")
            QMessageBox.critical(self, "连接失败", str(e))
            self.client = None

    def _on_disconnect(self) -> None:
        if self.client:
            try:
                self.client.close()
            except Exception:
                pass
        self.status_label.setText("已断开")
        self.client = None

    # ---- 捕获 / 显示 / 保存 ----

    def _on_capture(self) -> None:
        if not self.client:
            QMessageBox.warning(self, "错误", "请先连接设备")
            return
        try:
            trace = self.trace_combo.currentText()
            x, y = self.client.get_spectrum(display=False, trace=trace)
            name = time.strftime("捕获_%Y%m%d_%H%M%S") + f"_{trace}"
            self.captures.append((name, (x, y)))
            self.capture_list.addItem(name)
            self.current_capture_idx = len(self.captures) - 1
            self._show_capture(x, y)
            print(f"已捕获数据: {name}")
        except Exception as e:
            QMessageBox.critical(self, "采集失败", str(e))

    def _show_capture(self, x: Any, y: Any) -> None:
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.plot(x, y)
        ax.set_xlabel("Frequency (Hz)")
        ax.set_ylabel("Amplitude (dBm)")
        title = "频谱图" if self._ch_font_available else "Spectrum"
        ax.set_title(title)
        self.canvas.draw()

    def _on_capture_selected(self, item: QListWidget) -> None:
        idx = self.capture_list.row(item)
        self.current_capture_idx = idx
        x, y = self.captures[idx][1]
        self._show_capture(x, y)

    def _on_save(self) -> None:
        if self.current_capture_idx is None:
            QMessageBox.warning(self, "错误", "没有可保存的数据")
            return
        x, y = self.captures[self.current_capture_idx][1]
        path, _ = QFileDialog.getSaveFileName(self, "保存数据", "", "CSV Files (*.csv)")
        if path:
            try:
                with open(path, "w") as f:
                    for xi, yi in zip(x, y):
                        f.write(f"{xi},{yi}\n")
                QMessageBox.information(self, "保存成功", f"数据已保存到 {path}")
            except Exception as e:
                QMessageBox.critical(self, "保存失败", str(e))

    # ---- 应用设置 ----

    _RBW_MAP: dict[int, float] = {
        0: 1e3, 1: 3e3, 2: 10e3, 3: 30e3, 4: 100e3, 5: 300e3,
    }
    _SCALE_DIV_MAP: dict[int, float] = {
        0: 0.1, 1: 0.2, 2: 0.5, 3: 1, 4: 2, 5: 5, 6: 10, 7: 20,
    }
    _TRACE_MODE_MAP: dict[int, str] = {
        0: "clear_write",
        1: "video_avg",
        2: "power_avg",
        3: "max_hold",
        4: "min_hold",
        5: "blank",
    }

    def _on_apply_settings(self) -> None:
        if not self.client:
            QMessageBox.warning(self, "错误", "请先连接设备")
            return
        try:
            center_freq = float(self.center_freq_edit.text())
            span = float(self.span_edit.text())
            max_freq = 7.5e9

            if center_freq < 0 or center_freq > max_freq:
                QMessageBox.warning(
                    self, "参数错误", "中心频率必须在 0 - 7.5GHz 范围内"
                )
                return
            if span < 0 or span > max_freq:
                QMessageBox.warning(
                    self, "参数错误", "扫频范围必须在 0 - 7.5GHz 范围内"
                )
                return
            if (center_freq - span / 2) < 0 or (center_freq + span / 2) > max_freq:
                QMessageBox.warning(
                    self,
                    "参数错误",
                    f"扫频范围超出频谱仪范围\n"
                    f"当前: {(center_freq - span/2)/1e9:.3f}GHz "
                    f"- {(center_freq + span/2)/1e9:.3f}GHz\n"
                    f"有效范围: 0 - 7.5GHz",
                )
                return

            rbw = self._RBW_MAP.get(self.rbw_combo.currentIndex(), 10e3)
            vbw_ratio = float(self.vbw_ratio_combo.currentText())
            ref_level = float(self.ref_level_edit.text())
            atten = float(self.atten_edit.text())

            self.client.set_center_freq(center_freq)
            self.client.set_freq_span(span)
            self.client.set_rbw(rbw)
            self.client.set_vbw_ratio(vbw_ratio)
            self.client.ref_level = ref_level
            self.client.atten = atten

            scale_div = self._SCALE_DIV_MAP.get(
                self.scale_div_combo.currentIndex(), 10
            )
            self.client.set_scale_div(scale_div)

            sweep_count = int(self.sweep_count_edit.text())
            self.client.set_sweep_count(sweep_count)

            sweep_time_text = self.sweep_time_edit.text().strip().upper()
            if sweep_time_text in ("AUTO", "0"):
                self.client.set_sweep_time("AUTO")
            else:
                self.client.set_sweep_time(float(sweep_time_text))

            trace = self.trace_combo.currentText()
            mode = self._TRACE_MODE_MAP.get(
                self.trace_mode_combo.currentIndex(), "power_avg"
            )
            average_count = int(self.average_count_edit.text())
            is_continuous = self.scan_mode_combo.currentIndex() == 1
            need_wait = mode in ("video_avg", "power_avg")

            scpi_mode = self.client.TRACE_MODES.get(mode, "POWeravg")
            self.client.init(
                trace=trace,
                mode=scpi_mode,
                average_count=average_count,
                sweep_count=sweep_count,
                continuous=is_continuous,
            )

            if is_continuous:
                print("启动连续扫描...")
                self.status_label.setText("连续扫描中...")
                QApplication.processEvents()
                self.client.perform_sweep(continuous=True)
                QMessageBox.information(self, "成功", "设置已应用，连续扫描已启动")
            else:
                print("开始扫描...")
                self.status_label.setText("扫描中...")
                QApplication.processEvents()

                def on_progress(current: int, total: int) -> None:
                    self.status_label.setText(f"扫描中: {current}/{total}")
                    QApplication.processEvents()

                self.client.perform_sweep(
                    sweep_count=sweep_count if need_wait else 1,
                    progress_callback=on_progress,
                    need_wait=need_wait,
                    continuous=False,
                )
                self.status_label.setText("扫描完成")
                QMessageBox.information(self, "成功", "设置已应用并完成扫描")
        except Exception as e:
            QMessageBox.critical(self, "设置失败", str(e))
