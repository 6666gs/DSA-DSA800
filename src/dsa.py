import pyvisa
import time
import numpy as np
import matplotlib.pyplot as plt


class dsa:
    '''
    数字信号分析仪或频谱分析仪
    通过VISA进行SCPI通信
    '''

    def __init__(self, resource_string, rst=False):
        try:
            self.rm = pyvisa.ResourceManager()
            self.instr = self.rm.open_resource(resource_string)
            self.instr.timeout = 10000  # ms

            self.idn  # 查询设备ID
            if rst:
                self.write('*RST')  # 复位
                time.sleep(2)

            # 默认参数设置
            self.write(':FORM REAL,32')  # 设置数据格式为32位浮点数

        except Exception as e:
            self.close()
            raise e

    def query(self, message, print_cmd=True):
        '''
        发送查询命令，并接收返回值
        '''
        try:
            data = self.instr.query(message)
            if print_cmd:
                print('Received:', data.strip())
            return data.strip()
        except Exception as e:
            print(f"Error in query: {e}")
            return None

    def write(self, message):
        '''
        发送命令，不接收返回值
        '''
        try:
            self.instr.write(message)
        except Exception as e:
            print(f"Error in write: {e}")

    # 迹线模式映射表
    TRACE_MODES = {
        'clear_write': 'WRITe',  # 清除写入
        'video_avg': 'VIDeoavg',  # 视频平均
        'power_avg': 'POWeravg',  # 功率平均
        'max_hold': 'MAXHold',  # 最大保持
        'min_hold': 'MINHold',  # 最小保持
        'view': 'VIEW',  # 视图
        'blank': 'BLANk',  # 关闭
    }

    # 频率限制 (Hz)
    MAX_FREQ = 7.5e9  # 7.5 GHz
    MIN_FREQ = 0  # 0 Hz

    # RBW有效值列表 (Hz)
    VALID_RBW = [
        1e3,
        3e3,
        10e3,
        30e3,
        100e3,
        300e3,
    ]  # 1kHz, 3kHz, 10kHz, 30kHz, 100kHz, 300kHz

    def init(
        self,
        trace='TRACE2',
        mode='POWeravg',
        average_count=20,
        sweep_count=20,
        continuous=False,
    ):
        '''
        初始化扫描设置

        参数:
            trace: 迹线名称
            mode: 迹线模式
            average_count: 平均次数
            sweep_count: 扫描次数
            continuous: 是否连续扫描模式
        '''
        self.write(':TRAC1:MODE BLAN')  # 关闭trace1
        self.write(f':TRAC{trace[-1]}:MODE {mode}')  # 设置trace模式
        self.write(f':TRAC:AVER:COUNT {average_count}')  # 平均次数
        self.write(f':SENS:SWE:COUNT {sweep_count}')  # 扫描次数

        # 设置扫描模式
        if continuous:
            self.write(':INIT:CONT ON')  # 连续扫描
        else:
            self.write(':INIT:CONT OFF')  # 单次扫描
        time.sleep(0.2)  # 等待设置生效

    def set_sweep_count(self, count):
        '''
        设置单次扫描的次数

        参数:
            count: 扫描次数，范围 1-9999
        '''
        if not 1 <= count <= 9999:
            raise ValueError("扫描次数必须在 1-9999 范围内")
        self.write(f':SENS:SWE:COUNT {count}')

    def get_sweep_count(self):
        '''
        获取当前单次扫描的次数

        返回:
            int: 当前扫描次数
        '''
        result = self.query(':SENS:SWE:COUNT?', print_cmd=False)
        if result is None:
            raise ValueError("获取扫描次数失败")
        return int(float(result))

    def set_sweep_time(self, time_sec):
        '''
        设置扫描时间

        参数:
            time_sec: 扫描时间(秒)，设置为 'AUTO' 或 0 表示自动
        '''
        if time_sec == 'AUTO' or time_sec == 0:
            self.write(':SENS:SWE:TIME:AUTO ON')
        else:
            self.write(':SENS:SWE:TIME:AUTO OFF')
            self.write(f':SENS:SWE:TIME {time_sec}')

    def get_sweep_time(self):
        '''
        获取当前扫描时间

        返回:
            float: 当前扫描时间(秒)
        '''
        result = self.query(':SENS:SWE:TIME?', print_cmd=False)
        if result is None:
            raise ValueError("获取扫描时间失败")
        return float(result)

    def set_center_freq(self, freq):
        '''
        设置中心频率，带范围检查

        参数:
            freq: 频率(Hz)，范围 0 - 7.5GHz
        '''
        if not self.MIN_FREQ <= freq <= self.MAX_FREQ:
            raise ValueError(
                f"中心频率必须在 {self.MIN_FREQ/1e9:.1f}GHz - {self.MAX_FREQ/1e9:.1f}GHz 范围内"
            )
        self.write(f':SENS:FREQ:CENT {freq}Hz')

    def set_freq_span(self, span):
        '''
        设置扫频范围，带范围检查

        参数:
            span: 扫频范围(Hz)，范围 0 - 7.5GHz
        '''
        if not 0 <= span <= self.MAX_FREQ:
            raise ValueError(f"扫频范围必须在 0 - {self.MAX_FREQ/1e9:.1f}GHz 范围内")
        self.write(f':SENS:FREQ:SPAN {span}Hz')

    def set_rbw(self, rbw):
        '''
        设置RBW(分辨率带宽)

        参数:
            rbw: RBW值(Hz)，有效值: 1kHz, 3kHz, 10kHz, 30kHz, 100kHz, 300kHz
        '''
        # 找到最接近的有效RBW值
        closest_rbw = min(self.VALID_RBW, key=lambda x: abs(x - rbw))
        if abs(closest_rbw - rbw) > 1:  # 允许1Hz的误差
            print(f"警告: RBW {rbw}Hz 不是有效值，已自动调整为 {closest_rbw}Hz")
        self.write(f':SENS:BAND:RES {int(closest_rbw)}Hz')

    # 视分比有效值列表
    VALID_VBW_RATIO = [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000]

    def set_vbw_ratio(self, ratio):
        '''
        设置视分比 (VBW/RBW)

        参数:
            ratio: 视分比，有效值: 0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000
        '''
        # 找到最接近的有效视分比值
        closest_ratio = min(self.VALID_VBW_RATIO, key=lambda x: abs(x - ratio))
        if abs(closest_ratio - ratio) > 0.0001:
            print(f"警告: 视分比 {ratio} 不是有效值，已自动调整为 {closest_ratio}")
        self.write(f':SENS:BAND:VID:RAT {closest_ratio}')
        print(f"已设置视分比: {closest_ratio}")

    def get_vbw_ratio(self):
        '''
        获取当前视分比

        返回:
            float: 当前视分比 (VBW/RBW)
        '''
        result = self.query(':SENS:BAND:VID:RAT?', print_cmd=False)
        if result is None:
            raise ValueError("获取视分比失败")
        return float(result)

    def set_trace_mode(self, trace='TRACE1', mode='clear_write'):
        '''
        设置迹线类型

        参数:
            trace: 迹线名称，如 'TRACE1', 'TRACE2', 'TRACE3'
            mode: 迹线模式，可选值:
                - 'clear_write': 清除写入 (每次扫描清除旧数据)
                - 'video_avg': 视频平均
                - 'power_avg': 功率平均
                - 'max_hold': 最大保持
                - 'min_hold': 最小保持
                - 'view': 视图 (冻结当前数据)
                - 'blank': 关闭迹线
        '''
        # 如果传入的是SCPI原始模式，直接使用
        if mode.upper() in [
            'WRITE',
            'VIDEO',
            'POWER',
            'MAXHOLD',
            'MINHOLD',
            'VIEW',
            'BLANK',
            'WRIT',
            'VID',
            'POW',
            'BLAN',
            'WRITe',
            'VIDeo',
            'POWer',
            'MAXHold',
            'MINHold',
            'BLANk',
        ]:
            scpi_mode = mode
        elif mode.lower() in self.TRACE_MODES:
            scpi_mode = self.TRACE_MODES[mode.lower()]
        else:
            valid_modes = list(self.TRACE_MODES.keys())
            raise ValueError(f"无效的迹线模式 '{mode}'，有效值: {valid_modes}")

        trace_num = trace[-1] if trace.upper().startswith('TRACE') else trace
        self.write(f':TRAC{trace_num}:MODE {scpi_mode}')

    def get_trace_mode(self, trace='TRACE1'):
        '''
        获取当前迹线类型

        参数:
            trace: 迹线名称，如 'TRACE1', 'TRACE2', 'TRACE3'

        返回:
            str: 当前迹线模式
        '''
        trace_num = trace[-1] if trace.upper().startswith('TRACE') else trace
        result = self.query(f':TRAC{trace_num}:MODE?', print_cmd=False)
        if result is None:
            raise ValueError(f"获取迹线 {trace} 模式失败")
        return result

    def set_active_trace(self, trace='TRACE1'):
        '''
        设置当前活动迹线（启用指定迹线，其他迹线关闭）

        参数:
            trace: 要激活的迹线，如 'TRACE1', 'TRACE2', 'TRACE3'
        '''
        trace_num = int(trace[-1]) if trace.upper().startswith('TRACE') else int(trace)
        # 关闭所有其他迹线
        for i in range(1, 4):
            if i != trace_num:
                self.write(f':TRAC{i}:MODE BLAN')
        # 确保目标迹线处于可用状态（如果当前是BLANK，设为清除写入）
        current_mode = self.get_trace_mode(f'TRACE{trace_num}')
        if 'BLAN' in current_mode.upper():
            self.write(f':TRAC{trace_num}:MODE WRITe')

    def perform_sweep(
        self,
        sweep_count=20,
        timeout=120,
        progress_callback=None,
        need_wait=True,
        continuous=False,
    ):
        """
        执行扫描

        参数:
            sweep_count: 扫描/平均次数
            timeout: 超时时间(秒)
            progress_callback: 进度回调函数，用于更新UI，签名: callback(current, total)
            need_wait: 是否需要等待平均完成（视频平均/功率平均需要等待）
            continuous: 是否连续扫描模式
        """
        if continuous:
            # 连续扫描模式：设置连续模式并启动，不等待
            self.write(':INIT:CONT ON')
            time.sleep(0.1)
            self.write(':TRAC:AVER:RES')  # 重置平均计数
            time.sleep(0.1)
            self.write(':INIT:IMM')  # 启动扫描
            print("已启动连续扫描")
            return

        # 单次扫描模式
        self.write(':INIT:CONT OFF')
        time.sleep(0.1)

        # 重置平均计数
        self.write(':TRAC:AVER:RES')
        time.sleep(0.1)

        # 启动扫描
        self.write(':INIT:IMM')

        if not need_wait:
            # 不需要等待（清除写入、最大保持、最小保持）
            # 等待一次扫描完成
            print("等待扫描完成...")
            time.sleep(0.5)
            if progress_callback:
                progress_callback(1, 1)
            # 使用 *OPC? 等待操作完成
            try:
                self.query('*OPC?', print_cmd=False)
                print("扫描完成")
            except Exception:
                print("扫描等待超时，继续执行")
            return

        # 需要等待平均完成（视频平均/功率平均）
        start_time = time.time()
        while True:
            # 查询当前平均计数
            result = self.query(':TRAC:AVER:COUNT:CURR?', print_cmd=False)
            if result is None:
                raise ValueError("查询平均计数失败")
            current_count = int(float(result))
            print(f"当前平均进度: {current_count}/{sweep_count}")

            # 调用进度回调（用于保持UI响应）
            if progress_callback:
                progress_callback(current_count, sweep_count)

            if current_count >= sweep_count:
                print("扫描完成")
                break

            # 检查超时
            if time.time() - start_time > timeout:
                print(f"警告: 扫描超时 ({timeout}秒)")
                break

            time.sleep(0.5)  # 每0.5秒查询一次

    def get_spectrum(self, trace='TRACE2', display=True):
        '''
        获取频谱数据
        '''
        try:
            trace_data = self.instr.query_binary_values(
                f':TRAC? {trace}', datatype='f', is_big_endian=False
            )
            trace_values = np.array(trace_data)
            # 获取扫描参数
            start_result = self.query(':SENS:FREQ:STAR?', print_cmd=False)
            if start_result is None:
                raise ValueError("Failed to query start frequency")
            start_freq = float(start_result)
            stop_result = self.query(':SENS:FREQ:STOP?', print_cmd=False)
            if stop_result is None:
                raise ValueError("Failed to query stop frequency")
            stop_freq = float(stop_result)
            x_axis = np.linspace(start_freq, stop_freq, len(trace_values))
            if display:
                plt.figure()
                plt.plot(x_axis, trace_values)
                plt.xlabel('Frequency (Hz)')
                plt.ylabel('Amplitude (dBm)')
                plt.title('Spectrum')
                plt.show()
            return x_axis, trace_values
        except Exception as e:
            self.close()
            raise e

    def close(self):
        '''
        关闭连接
        '''
        try:
            self.instr.close()
            self.rm.close()
        except Exception:
            pass

    @staticmethod
    def dsa_property(query_cmd, set_cmd=None, unit=''):
        def getter(self):
            return self.query(query_cmd)

        def setter(self, value):
            if set_cmd:
                self.write(set_cmd.format(value=value, unit=unit))
            else:
                raise AttributeError("This property is read-only.")

        return property(getter, setter if set_cmd else None)

    # dsa的属性：
    # freq_center, freq_span, rbw, vbw, ref_level, atten, idn
    # 中心频率，扫宽，分辨率带宽，视频带宽，参考电平，输入衰减，设备ID
    freq_center = dsa_property(':SENS:FREQ:CENT?', ':SENS:FREQ:CENT {value}Hz')
    freq_span = dsa_property(':SENS:FREQ:SPAN?', ':SENS:FREQ:SPAN {value}Hz')
    rbw = dsa_property(':SENS:BAND:RES?', ':SENS:BAND:RES {value}Hz')
    vbw = dsa_property(':SENS:BAND:VID?', ':SENS:BAND:VID {value}Hz')
    vbw_ratio = dsa_property(':SENS:BAND:VID:RAT?', ':SENS:BAND:VID:RAT {value}')
    ref_level = dsa_property(
        ':DISPlay:WINDow:TRACe:Y:RLEVel?',
        ':DISPlay:WINDow:TRACe:Y:RLEVel {value}dBm',
    )
    scale_div = dsa_property(
        ':DISP:WIN:TRAC:Y:PDIV?', ':DISPlay:WINDow:TRACe:Y:SCALe:PDIVision {value}'
    )  # 幅度间隔值 (dB/格)
    atten = dsa_property(':SENS:POW:ATT?', ':SENS:POW:ATT {value}')
    idn = dsa_property('*IDN?')

    # 幅度间隔有效值列表 (dB/格)
    VALID_SCALE_DIV = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20]

    def set_scale_div(self, scale):
        '''
        设置幅度间隔值 (Y轴刻度)

        参数:
            scale: 幅度间隔值(dB/格)，有效值: 0.1, 0.2, 0.5, 1, 2, 5, 10, 20
        '''
        # 找到最接近的有效值
        closest_scale = min(self.VALID_SCALE_DIV, key=lambda x: abs(x - scale))
        if abs(closest_scale - scale) > 0.01:
            print(
                f"警告: 幅度间隔 {scale}dB/格 不是有效值，已自动调整为 {closest_scale}dB/格"
            )
        # DSA875 设置幅度间隔值的正确命令
        self.write(f':DISPlay:WINDow:TRACe:Y:SCALe:PDIVision {closest_scale}')
        print(f"已设置幅度间隔: {closest_scale} dB/格")

    def get_scale_div(self):
        '''
        获取当前幅度间隔值

        返回:
            float: 当前幅度间隔值(dB/格)
        '''
        result = self.query(':DISP:WIN:TRAC:Y:PDIV?', print_cmd=False)
        if result is None:
            raise ValueError("获取幅度间隔值失败")
        return float(result)
