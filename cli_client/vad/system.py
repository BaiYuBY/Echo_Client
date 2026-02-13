"""
VAD语音活动检测系统

集成现有VAD模块到新架构，提供可插拔的VAD接口。
"""

import torch
import numpy as np
import time
from typing import List, Optional, Callable, Protocol
from dataclasses import dataclass
from threading import Lock

from ..config.models import VADConfig
from ..utils.logging import get_logger


@dataclass
class SpeechSegment:
    """语音片段数据模型"""
    audio_data: np.ndarray
    start_time: float
    end_time: float
    confidence: float
    sample_rate: int = 16000


class VADInterface(Protocol):
    """VAD接口协议，支持可插拔的VAD实现"""
    
    def detect_speech(self, audio_chunk: np.ndarray) -> bool:
        """
        检测语音活动
        
        Args:
            audio_chunk: 音频数据块
            
        Returns:
            bool: 是否检测到语音
        """
        ...
    
    def set_threshold(self, threshold: float) -> None:
        """
        设置检测阈值
        
        Args:
            threshold: 阈值（0-1）
        """
        ...
    
    def reset(self) -> None:
        """重置VAD状态（可选实现）"""
        pass


class SileroVAD:
    """Silero VAD实现"""
    
    def __init__(self, config: VADConfig):
        self.config = config
        self.model = None
        self.utils = None
        self.sample_rate = 16000
        self.logger = get_logger(__name__)
        self._load_model()
    
    def _load_model(self) -> None:
        """加载Silero VAD模型"""
        try:
            # 加载Silero VAD模型
            self.model, self.utils = torch.hub.load(
                repo_or_dir='snakers4/silero-vad',
                model='silero_vad',
                force_reload=False,
                onnx=False
            )
            
            # 获取工具函数
            (self.get_speech_timestamps,
             self.save_audio,
             self.read_audio,
             self.VADIterator,
             self.collect_chunks) = self.utils
            
            self.logger.info("Silero VAD模型加载成功")
            
        except Exception as e:
            self.logger.error(f"加载Silero VAD模型失败: {e}")
            self.logger.info("将使用能量检测作为备用方案")
            self.model = None
    
    def detect_speech(self, audio_chunk: np.ndarray) -> bool:
        """使用Silero模型检测语音活动"""
        if self.model is None:
            self.logger.warning("Silero模型未加载，使用备用检测")
            # 使用简单的能量检测作为备用
            rms = np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2))
            return rms > 100.0  # 简单的能量阈值
        
        try:
            # 确保音频数据格式正确
            if audio_chunk.dtype != np.float32:
                audio_chunk = audio_chunk.astype(np.float32)
            
            # 归一化到[-1, 1]范围
            if audio_chunk.max() > 1.0:
                audio_chunk = audio_chunk / 32767.0
            
            # 检查音频块大小，VAD模型要求特定的样本数
            expected_samples = 512 if self.sample_rate == 16000 else 256
            if len(audio_chunk) != expected_samples:
                # 如果大小不匹配，进行重采样或截断/填充
                if len(audio_chunk) > expected_samples:
                    audio_chunk = audio_chunk[:expected_samples]
                else:
                    padding = expected_samples - len(audio_chunk)
                    audio_chunk = np.pad(audio_chunk, (0, padding), mode='constant', constant_values=0)
            
            # 转换为torch tensor
            audio_tensor = torch.from_numpy(audio_chunk)
            
            # 使用VAD模型检测
            speech_prob = self.model(audio_tensor, self.sample_rate).item()
            
            # 添加调试信息 - 降低阈值以便看到更多检测结果
            if speech_prob > 0.05:  # 只在有一定概率时记录
                self.logger.debug(f"Silero VAD检测: 概率={speech_prob:.3f}, 阈值={self.config.threshold:.3f}, 结果={'语音' if speech_prob > self.config.threshold else '静音'}")
            
            return speech_prob > self.config.threshold
            
        except Exception as e:
            self.logger.error(f"Silero VAD检测失败: {e}")
            # 使用备用能量检测
            rms = np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2))
            energy_threshold = 0.01  # 降低能量阈值
            is_speech = rms > energy_threshold
            if is_speech:
                self.logger.debug(f"备用能量检测: RMS={rms:.4f} > {energy_threshold}, 检测到语音")
            return is_speech
    
    def set_threshold(self, threshold: float) -> None:
        """设置VAD阈值"""
        if 0 <= threshold <= 1:
            self.config.threshold = threshold
            self.logger.info(f"Silero VAD阈值已设置为: {threshold}")
        else:
            self.logger.warning(f"无效的VAD阈值: {threshold}，应在0-1范围内")
    
    def reset(self) -> None:
        """重置Silero VAD状态"""
        if self.model is not None:
            try:
                self.model.reset_states()
                self.logger.debug("Silero VAD状态已重置")
            except Exception as e:
                self.logger.error(f"重置Silero VAD状态失败: {e}")


class EnergyVAD:
    """基于能量的VAD实现（备用方案）"""
    
    def __init__(self, config: VADConfig):
        self.config = config
        # 将0-1的阈值映射到能量范围
        self.energy_threshold = config.threshold * 1000.0  # 使用更合理的映射
        self.logger = get_logger(__name__)
    
    def detect_speech(self, audio_chunk: np.ndarray) -> bool:
        """使用能量检测语音活动"""
        try:
            # 计算RMS能量
            rms = np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2))
            
            # 简单的阈值检测
            is_speech = rms > self.energy_threshold
            
            # 添加调试信息
            if rms > 1.0 or is_speech:  # 降低调试阈值以便看到更多信息
                self.logger.debug(f"能量VAD检测: RMS={rms:.2f}, 阈值={self.energy_threshold:.2f}, 结果={'语音' if is_speech else '静音'}")
            
            return is_speech
            
        except Exception as e:
            self.logger.error(f"能量检测失败: {e}")
            return False
    
    def set_threshold(self, threshold: float) -> None:
        """设置能量阈值"""
        # 将0-1的阈值映射到能量范围
        self.energy_threshold = threshold * 1000.0
        self.logger.info(f"能量VAD阈值已设置为: {self.energy_threshold}")
    
    def reset(self) -> None:
        """重置能量VAD状态（无状态，无需操作）"""
        pass


class VADSystem:
    """
    VAD语音活动检测系统
    
    提供可插拔的VAD接口，支持多种VAD实现。
    实现语音片段检测和分割功能。
    """
    
    def __init__(self, config: VADConfig, debug_config=None):
        self.config = config
        self.debug_config = debug_config  # 添加debug配置
        self.vad_impl: VADInterface = None
        self.audio_buffer = []
        self.speech_started = False
        self.speech_start_time = 0
        self.speech_start_buffer_pos = 0  # 添加语音开始时的缓冲区位置
        self.silence_start_time = 0
        self.current_timestamp = 0  # 添加当前时间戳跟踪
        self.sample_rate = 16000
        
        # 线程安全锁
        self._lock = Lock()
        
        # 日志记录器
        self.logger = get_logger(__name__)
        
        # 回调函数
        self.speech_start_callback: Optional[Callable] = None
        self.speech_end_callback: Optional[Callable] = None
        
        # 初始化VAD实现
        self._initialize_vad()
    
    def _initialize_vad(self) -> None:
        """初始化VAD实现"""
        try:
            if self.config.model_type == "silero":
                self.vad_impl = SileroVAD(self.config)
            elif self.config.model_type == "energy":
                self.vad_impl = EnergyVAD(self.config)
            elif self.config.model_type == "webrtc":
                # WebRTC VAD实现（待实现）
                self.logger.warning("WebRTC VAD尚未实现，使用能量检测")
                self.vad_impl = EnergyVAD(self.config)
            elif self.config.model_type == "funasr_vad":
                # FunASR VAD实现（待实现）
                self.logger.warning("FunASR VAD尚未实现，使用Silero VAD")
                self.vad_impl = SileroVAD(self.config)
            else:
                # 默认使用能量检测作为备用
                self.vad_impl = EnergyVAD(self.config)
                self.logger.warning(f"未知的VAD模型类型: {self.config.model_type}，使用能量检测")
            
            self.logger.info(f"VAD系统初始化完成，使用: {type(self.vad_impl).__name__}")
            
        except Exception as e:
            self.logger.error(f"VAD系统初始化失败: {e}")
            # 使用能量检测作为最后的备用方案
            self.vad_impl = EnergyVAD(self.config)
    
    def process_audio_chunk(self, audio_data: bytes, timestamp: float) -> Optional[SpeechSegment]:
        """
        处理音频块，返回完整的语音片段
        
        Args:
            audio_data: 音频数据字节
            timestamp: 时间戳
            
        Returns:
            完整的语音片段（如果检测到）
        """
        with self._lock:
            try:
                # 使用相对时间戳而不是绝对时间戳
                if not hasattr(self, '_start_timestamp'):
                    self._start_timestamp = timestamp
                
                relative_timestamp = timestamp - self._start_timestamp
                
                # 转换音频数据
                audio_array = np.frombuffer(audio_data, dtype=np.int16)
                
                # 检测语音活动
                is_speech = self.vad_impl.detect_speech(audio_array)
                
                # 添加到缓冲区
                self.audio_buffer.extend(audio_array)
                
                # 状态机处理
                return self._process_speech_state(is_speech, relative_timestamp)
                
            except Exception as e:
                self.logger.error(f"处理音频块失败: {e}")
                return None
    
    def _process_speech_state(self, is_speech: bool, timestamp: float) -> Optional[SpeechSegment]:
        """处理语音状态机"""
        if is_speech and not self.speech_started:
            # 开始检测到语音
            self.speech_started = True
            self.speech_start_time = timestamp
            self.speech_start_buffer_pos = len(self.audio_buffer)  # 记录语音开始时的缓冲区位置
            self.silence_start_time = 0
            self.logger.debug(f"检测到语音开始，时间: {timestamp:.3f}，缓冲区位置: {self.speech_start_buffer_pos}")
            
            # 触发语音开始回调
            if self.speech_start_callback:
                try:
                    self.speech_start_callback()
                except Exception as e:
                    self.logger.error(f"语音开始回调失败: {e}")
                    
        elif not is_speech and self.speech_started:
            # 检测到静音
            if self.silence_start_time == 0:
                self.silence_start_time = timestamp
                self.logger.debug(f"开始检测静音，时间: {timestamp:.3f}")
            
            # 检查静音持续时间
            silence_duration = timestamp - self.silence_start_time
            self.logger.debug(f"静音持续时间: {silence_duration:.3f}秒，要求: {self.config.min_silence_duration}秒")
            
            if silence_duration >= self.config.min_silence_duration:
                # 语音结束，返回语音片段
                self.logger.debug("静音时间足够，结束语音片段")
                return self._finalize_speech_segment(timestamp)
                
        elif is_speech and self.speech_started:
            # 继续检测到语音，重置静音计时
            if self.silence_start_time > 0:
                self.logger.debug("重新检测到语音，重置静音计时")
                self.silence_start_time = 0
            
            # 添加超时机制：如果语音持续时间过长，强制结束
            speech_duration = timestamp - self.speech_start_time
            max_speech_duration = 10.0  # 最大语音持续时间10秒
            
            if speech_duration >= max_speech_duration:
                self.logger.info(f"语音持续时间过长({speech_duration:.2f}秒)，强制结束")
                return self._finalize_speech_segment(timestamp, forced=True)
        
        # 限制缓冲区大小，避免内存溢出
        self._limit_buffer_size()
        
        return None
    
    def _finalize_speech_segment(self, end_time: float, forced: bool = False) -> Optional[SpeechSegment]:
        """完成语音片段"""
        speech_duration = (self.silence_start_time or end_time) - self.speech_start_time
        
        self.logger.info(f"[VAD_FINALIZE] 开始完成语音片段，时长: {speech_duration:.2f}秒，最小要求: {self.config.min_speech_duration}秒")
        
        if speech_duration >= self.config.min_speech_duration:
            # 计算缓冲区样本数
            padding_start_samples = int(self.config.speech_padding_start * self.sample_rate)
            padding_end_samples = int(self.config.speech_padding_end * self.sample_rate)
            
            # 使用缓冲区位置并应用缓冲
            speech_start_buffer_pos = self.speech_start_buffer_pos - padding_start_samples
            speech_end_buffer_pos = len(self.audio_buffer) + padding_end_samples
            
            # 确保索引在有效范围内
            buffer_length = len(self.audio_buffer)
            speech_start_buffer_pos = max(0, min(speech_start_buffer_pos, buffer_length))
            speech_end_buffer_pos = max(speech_start_buffer_pos, min(speech_end_buffer_pos, buffer_length))
            
            # 提取实际的语音片段音频数据（包含缓冲）
            speech_audio_data = self.audio_buffer[speech_start_buffer_pos:speech_end_buffer_pos]
            
            self.logger.info(f"[VAD_AUDIO_EXTRACT] 提取语音音频（含缓冲）: 开始位置={speech_start_buffer_pos}, 结束位置={speech_end_buffer_pos}, 提取长度={len(speech_audio_data)}")
            self.logger.info(f"[VAD_AUDIO_EXTRACT] 缓冲区总长度={buffer_length}, 语音时长={speech_duration:.2f}秒, 开始缓冲={self.config.speech_padding_start}秒, 结束缓冲={self.config.speech_padding_end}秒")
            
            # 验证提取的音频长度是否合理
            expected_samples = int(speech_duration * self.sample_rate)
            actual_samples = len(speech_audio_data)
            
            if actual_samples == 0:
                self.logger.error(f"[VAD_AUDIO_ERROR] 提取的音频长度为0！开始位置={speech_start_buffer_pos}, 结束位置={speech_end_buffer_pos}")
                self.logger.error(f"[VAD_AUDIO_ERROR] 语音开始时间={self.speech_start_time:.3f}, 结束时间={end_time:.3f}, 时长={speech_duration:.3f}")
                # 重置状态并返回None
                self._reset_state_internal()
                return None
            
            # 计算调整后的时间戳（包含缓冲）
            actual_start_time = self.speech_start_time - self.config.speech_padding_start
            actual_end_time = (self.silence_start_time or end_time) + self.config.speech_padding_end
            
            # 创建语音片段
            segment = SpeechSegment(
                audio_data=np.array(speech_audio_data, dtype=np.int16),
                start_time=max(0, actual_start_time),  # 确保不为负
                end_time=actual_end_time,
                confidence=0.7 if forced else 0.8,
                sample_rate=self.sample_rate
            )
            
            self.logger.info(f"[VAD_SEGMENT_CREATED] 语音片段已创建，音频长度: {len(segment.audio_data)} 样本，预期长度: {expected_samples}")
            
            # 保存语音片段到文件用于调试
            self._save_speech_segment_for_debug(segment)
            
            # 重置状态
            self.logger.info(f"[VAD_RESET_STATE] 准备重置VAD状态")
            self._reset_state_internal()  # 使用内部方法，避免重复获取锁
            self.logger.info(f"[VAD_RESET_COMPLETE] VAD状态重置完成")
            
            self.logger.info(f"语音片段完成，时长: {speech_duration:.2f}秒，音频长度: {len(segment.audio_data)}")
            
            # 触发语音结束回调
            self.logger.info(f"[VAD_CALLBACK_CHECK] 检查语音结束回调: {self.speech_end_callback is not None}")
            self.logger.info(f"[VAD_CALLBACK_CHECK_DETAIL] speech_end_callback对象: {self.speech_end_callback}")
            if self.speech_end_callback:
                try:
                    self.logger.info(f"[VAD_CALLBACK_CALLING] 正在调用语音结束回调函数")
                    self.speech_end_callback(segment)
                    self.logger.info(f"[VAD_CALLBACK_SUCCESS] 语音结束回调调用成功")
                except Exception as e:
                    self.logger.error(f"[VAD_CALLBACK_ERROR] 语音结束回调失败: {e}")
            else:
                self.logger.warning(f"[VAD_CALLBACK_NONE] 语音结束回调函数未设置")
                # 添加更多调试信息
                self.logger.error(f"[VAD_CALLBACK_DEBUG] 当前对象ID: {id(self)}")
                self.logger.error(f"[VAD_CALLBACK_DEBUG] 回调函数状态: start={self.speech_start_callback}, end={self.speech_end_callback}")
            
            self.logger.info(f"[VAD_SEGMENT_RETURN] 返回语音片段")
            return segment
        else:
            # 语音太短，丢弃
            self.logger.debug(f"[VAD_SEGMENT_TOO_SHORT] 语音片段太短({speech_duration:.2f}秒)，已丢弃")
            self._reset_state_internal()  # 使用内部方法，避免重复获取锁
            return None
    
    def _limit_buffer_size(self) -> None:
        """限制缓冲区大小"""
        max_buffer_size = self.sample_rate * 30  # 最多30秒
        if len(self.audio_buffer) > max_buffer_size:
            if self.speech_started:
                # 如果正在录制语音，保留最近的音频
                self.audio_buffer = self.audio_buffer[-max_buffer_size:]
            else:
                # 如果没有语音，清空缓冲区
                self.audio_buffer = []
    
    def reset_state(self) -> None:
        """重置VAD状态"""
        with self._lock:
            self._reset_state_internal()
    
    def _reset_state_internal(self) -> None:
        """内部重置VAD状态（不获取锁）"""
        self.speech_started = False
        self.speech_start_time = 0
        self.speech_start_buffer_pos = 0  # 重置缓冲区位置
        self.silence_start_time = 0
        self.current_timestamp = 0
        self.audio_buffer = []
        # 重置时间戳基准，确保下次检测时重新计算
        if hasattr(self, '_start_timestamp'):
            delattr(self, '_start_timestamp')
        self.logger.debug("VAD状态已完全重置")
    
    def set_threshold(self, threshold: float) -> None:
        """设置VAD阈值"""
        with self._lock:
            if self.vad_impl:
                self.vad_impl.set_threshold(threshold)
    
    def is_speech_active(self) -> bool:
        """检查当前是否有语音活动"""
        with self._lock:
            return self.speech_started
    
    def set_speech_callbacks(self, 
                           start_callback: Optional[Callable] = None,
                           end_callback: Optional[Callable] = None) -> None:
        """设置语音开始和结束的回调函数"""
        self.logger.info(f"[VAD_SET_CALLBACKS] 设置语音回调函数 - start: {start_callback is not None}, end: {end_callback is not None}")
        self.logger.info(f"[VAD_SET_CALLBACKS_DETAIL] start_callback: {start_callback}, end_callback: {end_callback}")
        self.speech_start_callback = start_callback
        self.speech_end_callback = end_callback
        self.logger.info(f"[VAD_CALLBACKS_SET] 语音回调函数设置完成 - 当前end_callback: {self.speech_end_callback is not None}")
        
        # 立即验证回调是否正确设置
        if self.speech_end_callback is None:
            self.logger.error(f"[VAD_CALLBACK_ERROR] 语音结束回调设置后仍为None！")
        else:
            self.logger.info(f"[VAD_CALLBACK_SUCCESS] 语音结束回调设置成功")
    
    def get_current_speech_duration(self) -> float:
        """获取当前语音持续时间"""
        with self._lock:
            if self.speech_started:
                return self.current_timestamp - self.speech_start_time
            return 0.0
    
    def get_vad_status(self) -> dict:
        """获取VAD系统当前状态（用于调试）"""
        with self._lock:
            return {
                'speech_started': self.speech_started,
                'speech_start_time': self.speech_start_time,
                'speech_start_buffer_pos': getattr(self, 'speech_start_buffer_pos', 0),
                'silence_start_time': self.silence_start_time,
                'current_timestamp': getattr(self, 'current_timestamp', 0),
                'start_timestamp': getattr(self, '_start_timestamp', None),
                'audio_buffer_size': len(self.audio_buffer),
                'threshold': self.config.threshold,
                'min_speech_duration': self.config.min_speech_duration,
                'min_silence_duration': self.config.min_silence_duration
            }
    
    def replace_vad_implementation(self, new_vad: VADInterface) -> None:
        """替换VAD实现（支持可插拔设计）"""
        with self._lock:
            old_impl = type(self.vad_impl).__name__ if self.vad_impl else "None"
            self.vad_impl = new_vad
            new_impl = type(self.vad_impl).__name__
            self.logger.info(f"VAD实现已从 {old_impl} 替换为 {new_impl}")
            
            # 重置状态以避免状态不一致
            self.reset_state()
    
    def _save_speech_segment_for_debug(self, segment: SpeechSegment) -> None:
        """保存语音片段到文件用于调试"""
        # 检查debug配置是否启用音频段保存
        if not (self.debug_config and 
                self.debug_config.enabled and 
                self.debug_config.save_audio_segments):
            return
            
        try:
            import wave
            import os
            from datetime import datetime
            
            # 使用配置中的目录
            debug_dir = self.debug_config.audio_output_dir
            os.makedirs(debug_dir, exist_ok=True)
            
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 精确到毫秒
            duration = segment.end_time - segment.start_time
            filename = f"speech_segment_{timestamp}_dur{duration:.2f}s.wav"
            filepath = os.path.join(debug_dir, filename)
            
            # 保存为WAV文件
            with wave.open(filepath, 'wb') as wav_file:
                wav_file.setnchannels(1)  # 单声道
                wav_file.setsampwidth(2)  # 16位
                wav_file.setframerate(segment.sample_rate)
                wav_file.writeframes(segment.audio_data.tobytes())
            
            self.logger.info(f"语音片段已保存到调试文件: {filepath} (时长: {duration:.2f}秒, 样本数: {len(segment.audio_data)})")
            
        except Exception as e:
            self.logger.error(f"保存调试语音片段失败: {e}")


# 工厂函数
def create_vad_system(config: VADConfig) -> VADSystem:
    """
    创建VAD系统实例
    
    Args:
        config: VAD配置
        
    Returns:
        VAD系统实例
    """
    return VADSystem(config)


def create_custom_vad(vad_type: str, config: VADConfig) -> VADInterface:
    """
    创建自定义VAD实现
    
    Args:
        vad_type: VAD类型
        config: VAD配置
        
    Returns:
        VAD实现实例
    """
    if vad_type == "silero":
        return SileroVAD(config)
    elif vad_type == "energy":
        return EnergyVAD(config)
    else:
        raise ValueError(f"不支持的VAD类型: {vad_type}")