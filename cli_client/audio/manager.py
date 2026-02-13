"""
音频管理器

负责音频设备管理、录制和播放功能。
"""

import pyaudio
import numpy as np
import threading
import time
import wave
import io
import struct
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional, Callable, Dict, Any
from dataclasses import dataclass
from ..config.models import AudioConfig
from ..utils.logging import get_logger


@dataclass
class AudioDevice:
    """音频设备信息"""
    index: int
    name: str
    max_input_channels: int
    default_sample_rate: int
    is_default: bool


@dataclass
class AudioLevel:
    """音频级别信息"""
    current_level: float
    peak_level: float
    is_speaking: bool
    timestamp: float


@dataclass
class PlaybackData:
    """音频播放数据"""
    audio_data: bytes
    sample_rate: int
    channels: int = 1
    format: str = "pcm"
    timestamp: float = 0.0


class AudioManager:
    """音频管理器"""
    
    def __init__(self, config: AudioConfig):
        """
        初始化音频管理器
        
        Args:
            config: 音频配置
        """
        self.config = config
        self.logger = get_logger(__name__)
        self.pyaudio_instance = None
        self.input_stream = None
        self.selected_device = None
        self.is_recording = False
        self.level_callback = None
        self.vad_callback = None  # VAD音频数据回调
        self.audio_buffer = []
        self.recording_lock = threading.Lock()
        
        # 音频级别监测
        self.current_level = 0.0
        self.peak_level = 0.0
        self.level_history = []
        self.max_history_length = 10
        
        # 独立音频播放系统
        self.playback_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="AudioPlayback")
        self.playback_lock = threading.Lock()
        self.active_playbacks = {}  # 跟踪活跃的播放任务
        
        # 音频播放停止标志
        self.stop_playback_flag = False
        self.stop_playback_lock = threading.Lock()
        
        # 初始化PyAudio
        self._initialize_pyaudio()
    
    def _initialize_pyaudio(self):
        """初始化PyAudio实例"""
        try:
            self.pyaudio_instance = pyaudio.PyAudio()
            self.logger.info("PyAudio初始化成功")
        except Exception as e:
            self.logger.error(f"PyAudio初始化失败: {e}")
            raise
    
    def list_audio_devices(self) -> List[AudioDevice]:
        """
        列出所有可用的音频输入设备
        
        Returns:
            音频设备列表
        """
        if not self.pyaudio_instance:
            self.logger.error("PyAudio未初始化")
            return []
        
        devices = []
        device_count = self.pyaudio_instance.get_device_count()
        
        self.logger.info(f"检测到 {device_count} 个音频设备")
        
        for i in range(device_count):
            try:
                device_info = self.pyaudio_instance.get_device_info_by_index(i)
                
                # 只包含有输入通道的设备
                if device_info['maxInputChannels'] > 0:
                    device = AudioDevice(
                        index=i,
                        name=device_info['name'],
                        max_input_channels=device_info['maxInputChannels'],
                        default_sample_rate=int(device_info['defaultSampleRate']),
                        is_default=(i == self.pyaudio_instance.get_default_input_device_info()['index'])
                    )
                    devices.append(device)
                    
                    self.logger.debug(f"设备 {i}: {device.name} "
                                    f"(通道: {device.max_input_channels}, "
                                    f"采样率: {device.default_sample_rate})")
            
            except Exception as e:
                self.logger.warning(f"获取设备 {i} 信息失败: {e}")
                continue
        
        # 应用设备去重逻辑
        deduplicated_devices = self._deduplicate_devices(devices)
        
        self.logger.info(f"去重后可用设备数量: {len(deduplicated_devices)}")
        return deduplicated_devices
    
    def _deduplicate_devices(self, devices: List[AudioDevice]) -> List[AudioDevice]:
        """
        设备去重逻辑 - 确保每种采样率的设备只出现一次
        
        Args:
            devices: 原始设备列表
            
        Returns:
            去重后的设备列表
        """
        seen_rates = set()
        deduplicated = []
        
        # 按采样率分组，优先选择默认设备
        rate_groups = {}
        for device in devices:
            rate = device.default_sample_rate
            if rate not in rate_groups:
                rate_groups[rate] = []
            rate_groups[rate].append(device)
        
        # 对每个采样率组，选择最佳设备
        for rate, group in rate_groups.items():
            # 优先选择默认设备
            default_devices = [d for d in group if d.is_default]
            if default_devices:
                selected = default_devices[0]
            else:
                # 选择通道数最多的设备
                selected = max(group, key=lambda d: d.max_input_channels)
            
            deduplicated.append(selected)
            self.logger.debug(f"采样率 {rate}Hz 选择设备: {selected.name}")
        
        # 按设备索引排序
        deduplicated.sort(key=lambda d: d.index)
        return deduplicated
    
    def select_device(self, device_id: int) -> bool:
        """
        选择并验证音频设备
        
        Args:
            device_id: 设备索引
            
        Returns:
            是否选择成功
        """
        if not self.pyaudio_instance:
            self.logger.error("PyAudio未初始化")
            return False
        
        try:
            # 验证设备是否存在
            device_info = self.pyaudio_instance.get_device_info_by_index(device_id)
            
            if device_info['maxInputChannels'] == 0:
                self.logger.error(f"设备 {device_id} 不支持音频输入")
                return False
            
            # 测试设备是否可用
            test_stream = None
            try:
                test_stream = self.pyaudio_instance.open(
                    format=pyaudio.paInt16,
                    channels=1,
                    rate=self.config.sample_rate,
                    input=True,
                    input_device_index=device_id,
                    frames_per_buffer=self.config.chunk_size
                )
                
                # 读取一小段音频测试
                test_stream.read(self.config.chunk_size, exception_on_overflow=False)
                test_stream.close()
                
                self.selected_device = AudioDevice(
                    index=device_id,
                    name=device_info['name'],
                    max_input_channels=device_info['maxInputChannels'],
                    default_sample_rate=int(device_info['defaultSampleRate']),
                    is_default=False
                )
                
                self.logger.info(f"成功选择设备: {self.selected_device.name}")
                return True
                
            except Exception as e:
                if test_stream:
                    test_stream.close()
                self.logger.error(f"设备 {device_id} 测试失败: {e}")
                return False
        
        except Exception as e:
            self.logger.error(f"选择设备 {device_id} 失败: {e}")
            return False
    
    def start_recording(self) -> bool:
        """
        开始录制音频
        
        Returns:
            是否开始成功
        """
        if not self.selected_device:
            self.logger.error("未选择音频设备")
            return False
        
        if self.is_recording:
            self.logger.warning("已在录制中")
            return True
        
        try:
            with self.recording_lock:
                self.input_stream = self.pyaudio_instance.open(
                    format=pyaudio.paInt16,
                    channels=self.config.channels,
                    rate=self.config.sample_rate,
                    input=True,
                    input_device_index=self.selected_device.index,
                    frames_per_buffer=self.config.chunk_size,
                    stream_callback=self._audio_callback
                )
                
                self.input_stream.start_stream()
                self.is_recording = True
                self.audio_buffer.clear()
                
                self.logger.info("开始录制音频")
                return True
        
        except Exception as e:
            self.logger.error(f"开始录制失败: {e}")
            return False
    
    def stop_recording(self) -> bytes:
        """
        停止录制并返回音频数据
        
        Returns:
            录制的音频数据
        """
        if not self.is_recording:
            self.logger.warning("未在录制中")
            return b''
        
        try:
            with self.recording_lock:
                if self.input_stream:
                    self.input_stream.stop_stream()
                    self.input_stream.close()
                    self.input_stream = None
                
                self.is_recording = False
                
                # 合并音频缓冲区
                if self.audio_buffer:
                    audio_data = b''.join(self.audio_buffer)
                    self.audio_buffer.clear()
                    self.logger.info(f"停止录制，获得 {len(audio_data)} 字节音频数据")
                    return audio_data
                else:
                    self.logger.warning("音频缓冲区为空")
                    return b''
        
        except Exception as e:
            self.logger.error(f"停止录制失败: {e}")
            return b''
    
    def _audio_callback(self, in_data, frame_count, time_info, status):
        """
        音频回调函数
        
        Args:
            in_data: 输入音频数据
            frame_count: 帧数
            time_info: 时间信息
            status: 状态
            
        Returns:
            回调结果
        """
        # 处理音频状态警告，但不要过于频繁记录
        if status:
            # 只记录非溢出错误，溢出错误降级为debug
            if status == 2:  # 输入溢出
                # 减少溢出日志频率，每50次记录一次
                if not hasattr(self, '_overflow_count'):
                    self._overflow_count = 0
                self._overflow_count += 1
                if self._overflow_count % 50 == 1:
                    self.logger.debug(f"音频输入溢出 (status={status}) - 处理速度可能跟不上，已发生{self._overflow_count}次")
            else:
                self.logger.warning(f"音频回调状态: {status}")
        
        # 存储音频数据 - 简化处理，减少延迟
        if self.is_recording:
            self.audio_buffer.append(in_data)
            
            # 限制缓冲区大小，防止内存溢出
            max_buffer_chunks = 500  # 减少到约5秒的音频（假设100ms/chunk）
            if len(self.audio_buffer) > max_buffer_chunks:
                # 移除最旧的数据
                self.audio_buffer = self.audio_buffer[-max_buffer_chunks:]
            
            # 实时传递音频数据给VAD处理回调 - 优化错误处理
            if hasattr(self, 'vad_callback') and self.vad_callback:
                try:
                    # 使用更精确的时间戳计算
                    current_time = time.time()
                    self.vad_callback(in_data, current_time)
                except Exception as e:
                    # 降级为debug，避免日志洪水
                    if not hasattr(self, '_vad_error_count'):
                        self._vad_error_count = 0
                    self._vad_error_count += 1
                    if self._vad_error_count % 100 == 1:
                        self.logger.debug(f"VAD回调处理失败: {e} (已发生{self._vad_error_count}次)")
        
        # 计算音频级别 - 在单独线程中处理以减少回调延迟
        try:
            self._calculate_audio_level_fast(in_data)
        except Exception as e:
            if not hasattr(self, '_level_error_count'):
                self._level_error_count = 0
            self._level_error_count += 1
            if self._level_error_count % 100 == 1:
                self.logger.debug(f"音频级别计算失败: {e} (已发生{self._level_error_count}次)")
        
        return (None, pyaudio.paContinue)
    
    def _calculate_audio_level_fast(self, audio_data: bytes):
        """
        快速计算音频级别（优化版本）
        
        Args:
            audio_data: 音频数据
        """
        try:
            # 转换为numpy数组
            audio_array = np.frombuffer(audio_data, dtype=np.int16)
            
            # 计算RMS级别 - 使用更快的方法
            rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
            
            # 转换为分贝 (相对于最大值)
            if rms > 0:
                db_level = 20 * np.log10(rms / 32767.0)
                # 归一化到0-1范围 (假设-60dB为最小值)
                normalized_level = max(0.0, min(1.0, (db_level + 60) / 60))
            else:
                normalized_level = 0.0
            
            # 更新级别信息
            self.current_level = normalized_level
            self.peak_level = max(self.peak_level * 0.95, normalized_level)  # 峰值衰减
            
            # 更新历史记录 - 限制长度
            self.level_history.append(normalized_level)
            if len(self.level_history) > 5:  # 减少历史长度
                self.level_history.pop(0)
            
            # 判断是否在说话 (基于最近几帧的平均级别)
            recent_avg = np.mean(self.level_history[-3:]) if len(self.level_history) >= 3 else normalized_level
            is_speaking = recent_avg > 0.1  # 阈值可配置
            
            # 创建音频级别对象 - 减少频率
            if not hasattr(self, '_last_callback_time'):
                self._last_callback_time = 0
            
            current_time = time.time()
            if current_time - self._last_callback_time > 0.1:  # 每100ms调用一次回调
                audio_level = AudioLevel(
                    current_level=self.current_level,
                    peak_level=self.peak_level,
                    is_speaking=is_speaking,
                    timestamp=current_time
                )
                
                # 调用回调函数
                if self.level_callback:
                    try:
                        self.level_callback(audio_level)
                    except Exception as e:
                        if not hasattr(self, '_callback_error_count'):
                            self._callback_error_count = 0
                        self._callback_error_count += 1
                        if self._callback_error_count % 50 == 1:
                            self.logger.debug(f"音频级别回调失败: {e} (已发生{self._callback_error_count}次)")
                
                self._last_callback_time = current_time
        
        except Exception as e:
            # 静默处理错误，避免影响音频流
            pass
    
    def _calculate_audio_level(self, audio_data: bytes):
        """
        计算音频级别
        
        Args:
            audio_data: 音频数据
        """
        try:
            # 转换为numpy数组
            audio_array = np.frombuffer(audio_data, dtype=np.int16)
            
            # 计算RMS级别
            rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
            
            # 转换为分贝 (相对于最大值)
            if rms > 0:
                db_level = 20 * np.log10(rms / 32767.0)
                # 归一化到0-1范围 (假设-60dB为最小值)
                normalized_level = max(0.0, min(1.0, (db_level + 60) / 60))
            else:
                normalized_level = 0.0
            
            # 更新级别信息
            self.current_level = normalized_level
            self.peak_level = max(self.peak_level * 0.95, normalized_level)  # 峰值衰减
            
            # 更新历史记录
            self.level_history.append(normalized_level)
            if len(self.level_history) > self.max_history_length:
                self.level_history.pop(0)
            
            # 判断是否在说话 (基于最近几帧的平均级别)
            recent_avg = np.mean(self.level_history[-3:]) if len(self.level_history) >= 3 else normalized_level
            is_speaking = recent_avg > 0.1  # 阈值可配置
            
            # 创建音频级别对象
            audio_level = AudioLevel(
                current_level=self.current_level,
                peak_level=self.peak_level,
                is_speaking=is_speaking,
                timestamp=time.time()
            )
            
            # 调用回调函数
            if self.level_callback:
                try:
                    self.level_callback(audio_level)
                except Exception as e:
                    self.logger.error(f"音频级别回调失败: {e}")
        
        except Exception as e:
            self.logger.error(f"计算音频级别失败: {e}")
    
    def get_audio_level(self) -> AudioLevel:
        """
        获取当前音频级别
        
        Returns:
            音频级别信息
        """
        return AudioLevel(
            current_level=self.current_level,
            peak_level=self.peak_level,
            is_speaking=len(self.level_history) > 0 and np.mean(self.level_history[-3:]) > 0.1,
            timestamp=time.time()
        )
    
    def set_level_callback(self, callback: Callable[[AudioLevel], None]) -> None:
        """
        设置音频级别回调函数
        
        Args:
            callback: 回调函数
        """
        self.level_callback = callback
        self.logger.info("设置音频级别回调函数")
    
    def set_vad_callback(self, callback: Callable[[bytes, float], None]) -> None:
        """
        设置VAD音频数据回调函数
        
        Args:
            callback: VAD回调函数，接收(audio_data, timestamp)参数
        """
        self.vad_callback = callback
        self.logger.info("设置VAD音频数据回调函数")
    
    def play_audio_async(self, audio_data: bytes, sample_rate: int) -> None:
        """
        异步播放音频 - 独立线程实现
        
        Args:
            audio_data: 音频数据
            sample_rate: 采样率
        """
        if not audio_data:
            self.logger.warning("音频数据为空，跳过播放")
            return
        
        # 创建播放数据对象
        playback_data = PlaybackData(
            audio_data=audio_data,
            sample_rate=sample_rate,
            channels=1,  # 默认单声道
            format="pcm",
            timestamp=time.time()
        )
        
        # 提交到线程池异步执行
        future = self.playback_executor.submit(self._play_audio_thread, playback_data)
        
        # 跟踪播放任务
        with self.playback_lock:
            task_id = id(future)
            self.active_playbacks[task_id] = future
            
            # 添加完成回调来清理任务
            def cleanup_task(fut):
                with self.playback_lock:
                    self.active_playbacks.pop(task_id, None)
            
            future.add_done_callback(cleanup_task)
        
        self.logger.info(f"提交音频播放任务: {len(audio_data)} 字节, 采样率: {sample_rate}Hz")
    
    def play_audio_sync(self, audio_data: bytes, sample_rate: int) -> bool:
        """
        同步播放音频 - 阻塞直到播放完成
        
        专门用于需要顺序播放的场景（如TTS流式播放）
        
        Args:
            audio_data: 音频数据
            sample_rate: 采样率
            
        Returns:
            是否播放成功
        """
        if not audio_data:
            self.logger.warning("音频数据为空，跳过播放")
            return False
        
        # 重置停止标志（开始新的播放）
        self.reset_stop_playback_flag()
        
        # 创建播放数据对象
        playback_data = PlaybackData(
            audio_data=audio_data,
            sample_rate=sample_rate,
            channels=1,  # 默认单声道
            format="pcm",
            timestamp=time.time()
        )
        
        # 直接在当前线程中播放（阻塞）
        self.logger.debug(f"同步播放音频: {len(audio_data)} 字节, 采样率: {sample_rate}Hz")
        return self._play_audio_thread(playback_data)
    
    def _play_audio_thread(self, playback_data: PlaybackData) -> bool:
        """
        在独立线程中播放音频
        
        Args:
            playback_data: 播放数据
            
        Returns:
            是否播放成功
        """
        output_stream = None
        try:
            # 自适应采样率解析
            resolved_sample_rate = self._resolve_sample_rate(playback_data.sample_rate)
            
            # 解析音频格式
            audio_format, channels, processed_data = self._parse_audio_format(
                playback_data.audio_data, 
                resolved_sample_rate
            )
            
            if not processed_data:
                self.logger.error("音频数据解析失败")
                return False
            
            # 创建输出流
            output_stream = self.pyaudio_instance.open(
                format=audio_format,
                channels=channels,
                rate=resolved_sample_rate,
                output=True,
                frames_per_buffer=self.config.chunk_size
            )
            
            # 分块播放音频
            chunk_size = self.config.chunk_size * channels * 2  # 16位音频，每样本2字节
            total_chunks = len(processed_data) // chunk_size + (1 if len(processed_data) % chunk_size else 0)
            
            self.logger.debug(f"开始播放音频: {len(processed_data)} 字节, "
                            f"{total_chunks} 块, 采样率: {resolved_sample_rate}Hz")
            
            for i in range(0, len(processed_data), chunk_size):
                # 检查停止标志
                if self.check_stop_playback_flag():
                    self.logger.info("🛑 检测到停止标志，中断音频播放")
                    break
                
                chunk = processed_data[i:i + chunk_size]
                
                # 应用音量控制
                if self.config.output_volume != 1.0:
                    chunk = self._apply_volume(chunk, self.config.output_volume)
                
                output_stream.write(chunk)
            
            # 等待播放完成
            output_stream.stop_stream()
            output_stream.close()
            
            self.logger.info(f"音频播放完成: {len(processed_data)} 字节")
            return True
            
        except Exception as e:
            self.logger.error(f"音频播放失败: {e}")
            if output_stream:
                try:
                    output_stream.stop_stream()
                    output_stream.close()
                except:
                    pass
            return False
    
    def _resolve_sample_rate(self, requested_rate: int) -> int:
        """
        自适应采样率解析
        
        Args:
            requested_rate: 请求的采样率
            
        Returns:
            解析后的采样率
        """
        if not self.config.auto_resample:
            return requested_rate
        
        # 如果请求的采样率在支持列表中，直接使用
        if requested_rate in self.config.supported_sample_rates:
            return requested_rate
        
        # 否则选择最接近的支持采样率
        supported_rates = sorted(self.config.supported_sample_rates)
        
        # 找到最接近的采样率
        closest_rate = min(supported_rates, key=lambda x: abs(x - requested_rate))
        
        self.logger.info(f"自适应采样率: {requested_rate}Hz -> {closest_rate}Hz")
        return closest_rate
    
    def _parse_audio_format(self, audio_data: bytes, sample_rate: int) -> tuple:
        """
        解析音频格式并处理数据
        
        Args:
            audio_data: 原始音频数据
            sample_rate: 采样率
            
        Returns:
            (PyAudio格式, 声道数, 处理后的数据)
        """
        try:
            # 尝试检测是否为WAV格式
            if audio_data.startswith(b'RIFF') and b'WAVE' in audio_data[:12]:
                return self._parse_wav_format(audio_data)
            
            # 尝试检测其他常见格式的魔数
            elif audio_data.startswith(b'ID3') or audio_data.startswith(b'\xff\xfb'):
                # MP3格式 - 暂不支持，返回错误
                self.logger.error("不支持MP3格式，请使用PCM或WAV格式")
                return None, 0, None
            
            else:
                # 假设为原始PCM数据
                return self._parse_pcm_format(audio_data, sample_rate)
                
        except Exception as e:
            self.logger.error(f"音频格式解析失败: {e}")
            return None, 0, None
    
    def _parse_wav_format(self, wav_data: bytes) -> tuple:
        """
        解析WAV格式音频
        
        Args:
            wav_data: WAV音频数据
            
        Returns:
            (PyAudio格式, 声道数, 音频数据)
        """
        try:
            # 使用wave模块解析WAV文件
            wav_io = io.BytesIO(wav_data)
            with wave.open(wav_io, 'rb') as wav_file:
                channels = wav_file.getnchannels()
                sample_width = wav_file.getsampwidth()
                framerate = wav_file.getframerate()
                frames = wav_file.readframes(wav_file.getnframes())
                
                # 确定PyAudio格式
                if sample_width == 1:
                    audio_format = pyaudio.paUInt8
                elif sample_width == 2:
                    audio_format = pyaudio.paInt16
                elif sample_width == 4:
                    audio_format = pyaudio.paInt32
                else:
                    self.logger.error(f"不支持的采样位深: {sample_width}")
                    return None, 0, None
                
                self.logger.debug(f"WAV格式解析: {channels}声道, {sample_width*8}位, {framerate}Hz")
                return audio_format, channels, frames
                
        except Exception as e:
            self.logger.error(f"WAV格式解析失败: {e}")
            return None, 0, None
    
    def _parse_pcm_format(self, pcm_data: bytes, sample_rate: int) -> tuple:
        """
        解析PCM格式音频
        
        Args:
            pcm_data: PCM音频数据
            sample_rate: 采样率
            
        Returns:
            (PyAudio格式, 声道数, 音频数据)
        """
        try:
            # 假设为16位单声道PCM数据
            channels = 1
            audio_format = pyaudio.paInt16
            
            # 验证数据长度是否合理
            expected_sample_size = 2  # 16位 = 2字节
            if len(pcm_data) % (expected_sample_size * channels) != 0:
                self.logger.warning("PCM数据长度不是采样大小的整数倍，可能存在格式问题")
            
            self.logger.debug(f"PCM格式解析: {channels}声道, 16位, {sample_rate}Hz")
            return audio_format, channels, pcm_data
            
        except Exception as e:
            self.logger.error(f"PCM格式解析失败: {e}")
            return None, 0, None
    
    def _apply_volume(self, audio_data: bytes, volume: float) -> bytes:
        """
        应用音量控制
        
        Args:
            audio_data: 音频数据
            volume: 音量系数 (0.0-1.0)
            
        Returns:
            调整音量后的音频数据
        """
        try:
            # 转换为numpy数组进行处理
            audio_array = np.frombuffer(audio_data, dtype=np.int16)
            
            # 应用音量
            adjusted_array = (audio_array.astype(np.float32) * volume).astype(np.int16)
            
            return adjusted_array.tobytes()
            
        except Exception as e:
            self.logger.error(f"音量调整失败: {e}")
            return audio_data  # 返回原始数据
    
    def get_active_playback_count(self) -> int:
        """
        获取当前活跃的播放任务数量
        
        Returns:
            活跃播放任务数量
        """
        with self.playback_lock:
            return len(self.active_playbacks)
    
    def stop_all_playbacks(self) -> None:
        """
        停止所有音频播放任务
        """
        with self.playback_lock:
            for task_id, future in list(self.active_playbacks.items()):
                try:
                    future.cancel()
                except:
                    pass
            
            self.active_playbacks.clear()
        
        self.logger.info("已停止所有音频播放任务")
    
    def cleanup(self):
        """清理资源"""
        try:
            if self.is_recording:
                self.stop_recording()
            
            # 停止所有播放任务
            self.stop_all_playbacks()
            
            # 关闭线程池
            if hasattr(self, 'playback_executor'):
                self.playback_executor.shutdown(wait=True)
            
            if self.pyaudio_instance:
                self.pyaudio_instance.terminate()
                self.pyaudio_instance = None
            
            self.logger.info("音频管理器资源清理完成")
        
        except Exception as e:
            self.logger.error(f"清理音频管理器资源失败: {e}")
    
    def set_stop_playback_flag(self):
        """设置停止播放标志"""
        with self.stop_playback_lock:
            self.stop_playback_flag = True
            self.logger.info("🛑 设置音频播放停止标志")
    
    def reset_stop_playback_flag(self):
        """重置停止播放标志"""
        with self.stop_playback_lock:
            self.stop_playback_flag = False
            self.logger.debug("🟢 重置音频播放停止标志")
    
    def check_stop_playback_flag(self) -> bool:
        """检查停止播放标志"""
        with self.stop_playback_lock:
            return self.stop_playback_flag
    
    def __del__(self):
        """析构函数"""
        self.cleanup()