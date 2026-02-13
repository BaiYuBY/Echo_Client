"""
Whisper语音识别引擎

负责语音转文本处理、异步识别和结果回调处理。
"""

import whisper
import numpy as np
import logging
import time
import threading
import queue
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass

from ..config.models import WhisperConfig
from ..utils.logging import get_logger


@dataclass
class SpeechSegment:
    """语音片段数据模型"""
    audio_data: np.ndarray
    start_time: float
    end_time: float
    confidence: float = 0.0
    sample_rate: int = 16000


@dataclass
class TranscriptionResult:
    """转录结果数据模型"""
    text: str
    language: str
    confidence: float
    processing_time: float
    timestamp: float


class WhisperEngine:
    """Whisper语音识别引擎"""
    
    def __init__(self, config: WhisperConfig):
        """
        初始化Whisper引擎
        
        Args:
            config: Whisper配置
        """
        self.config = config
        self.model = None
        self.logger = get_logger(__name__)
        
        # 异步处理相关
        self.recognition_queue = queue.Queue(maxsize=10)
        self.worker_thread = None
        self.running = False
        self.is_processing = False  # 标记是否正在识别中
        
        # 回调函数
        self.result_callback: Optional[Callable[[TranscriptionResult], None]] = None
        self.error_callback: Optional[Callable[[Exception], None]] = None
        
        # 统计信息
        self.stats = {
            'total_recognitions': 0,
            'successful_recognitions': 0,
            'failed_recognitions': 0,
            'average_processing_time': 0.0
        }
        
        self.logger.info("Whisper引擎已初始化")
    
    def load_model(self, model_name: Optional[str] = None) -> bool:
        """
        加载Whisper模型
        
        Args:
            model_name: 模型名称，如果为None则使用配置中的模型
            
        Returns:
            bool: 加载是否成功
        """
        try:
            model_to_load = model_name or self.config.model_size
            
            self.logger.info(f"正在加载Whisper模型: {model_to_load}")
            
            # 加载模型
            self.model = whisper.load_model(
                model_to_load,
                device=self.config.device
            )
            
            # 更新配置
            if model_name:
                self.config.model_size = model_name
            
            self.logger.info(f"Whisper模型加载成功: {model_to_load}")
            return True
            
        except Exception as e:
            self.logger.error(f"加载Whisper模型失败: {e}")
            
            # 尝试加载备用模型
            if model_to_load != "tiny":
                self.logger.info("尝试加载备用模型: tiny")
                try:
                    self.model = whisper.load_model("tiny", device="cpu")
                    self.config.model_size = "tiny"
                    self.config.device = "cpu"
                    self.logger.info("备用Whisper模型加载成功")
                    return True
                except Exception as e2:
                    self.logger.error(f"加载备用模型也失败: {e2}")
            
            return False
    
    def start_async_processing(self) -> bool:
        """
        启动异步处理线程
        
        Returns:
            bool: 启动是否成功
        """
        try:
            if self.running:
                self.logger.warning("异步处理已在运行")
                return True
            
            if not self.model:
                self.logger.error("模型未加载，无法启动异步处理")
                return False
            
            self.running = True
            self.worker_thread = threading.Thread(
                target=self._recognition_worker,
                daemon=True,
                name="WhisperWorker"
            )
            self.worker_thread.start()
            
            self.logger.info("Whisper异步处理线程已启动")
            return True
            
        except Exception as e:
            self.logger.error(f"启动异步处理失败: {e}")
            return False
    
    def stop_async_processing(self):
        """停止异步处理线程"""
        try:
            if not self.running:
                return
            
            self.logger.info("正在停止Whisper异步处理...")
            self.running = False
            
            # 清空队列
            while not self.recognition_queue.empty():
                try:
                    self.recognition_queue.get_nowait()
                except queue.Empty:
                    break
            
            # 等待工作线程结束
            if self.worker_thread and self.worker_thread.is_alive():
                self.worker_thread.join(timeout=2.0)
            
            self.logger.info("Whisper异步处理已停止")
            
        except Exception as e:
            self.logger.error(f"停止异步处理时出错: {e}")
    
    def transcribe(self, speech_segment: SpeechSegment) -> Optional[TranscriptionResult]:
        """
        同步转录语音片段
        
        Args:
            speech_segment: 语音片段
            
        Returns:
            TranscriptionResult: 转录结果，失败时返回None
        """
        if not self.model:
            self.logger.error("模型未加载")
            return None
        
        try:
            start_time = time.time()
            
            # 验证音频数据
            if len(speech_segment.audio_data) == 0:
                self.logger.error("音频数据为空，跳过转录")
                return None
            
            # 准备音频数据
            audio_data = self._prepare_audio(speech_segment.audio_data)
            
            if len(audio_data) == 0:
                self.logger.error("准备后的音频数据为空，跳过转录")
                return None
            
            self.logger.debug(f"开始转录音频，原始长度: {len(speech_segment.audio_data)}, 处理后长度: {len(audio_data)}")
            
            # 设置转录选项
            options = self._get_transcription_options()
            
            # 执行转录
            result = self.model.transcribe(audio_data, **options)
            
            processing_time = time.time() - start_time
            
            # 处理结果
            transcription_result = self._process_result(result, processing_time)
            
            # 更新统计信息
            self._update_stats(transcription_result, processing_time)
            
            return transcription_result
            
        except Exception as e:
            self.logger.error(f"转录失败: {e}")
            self.stats['failed_recognitions'] += 1
            
            if self.error_callback:
                try:
                    self.error_callback(e)
                except Exception as callback_error:
                    self.logger.error(f"错误回调执行失败: {callback_error}")
            
            return None
    
    def transcribe_async(self, speech_segment: SpeechSegment) -> bool:
        """
        异步转录语音片段
        
        Args:
            speech_segment: 语音片段
            
        Returns:
            bool: 是否成功加入队列
        """
        try:
            if not self.running:
                self.logger.error("异步处理未启动")
                return False
            
            self.recognition_queue.put_nowait(speech_segment)
            self.logger.debug("语音片段已加入识别队列")
            return True
            
        except queue.Full:
            self.logger.warning("识别队列已满，丢弃语音片段")
            return False
        except Exception as e:
            self.logger.error(f"加入识别队列失败: {e}")
            return False
    
    def set_result_callback(self, callback: Callable[[TranscriptionResult], None]):
        """
        设置结果回调函数
        
        Args:
            callback: 结果回调函数
        """
        self.result_callback = callback
        self.logger.debug("结果回调函数已设置")
    
    def set_error_callback(self, callback: Callable[[Exception], None]):
        """
        设置错误回调函数
        
        Args:
            callback: 错误回调函数
        """
        self.error_callback = callback
        self.logger.debug("错误回调函数已设置")
    
    def set_language(self, language: str):
        """
        设置转录语言
        
        Args:
            language: 语言代码
        """
        self.config.language = language
        self.logger.info(f"转录语言已设置为: {language}")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取引擎状态
        
        Returns:
            Dict: 状态信息
        """
        return {
            'model_loaded': self.model is not None,
            'model_size': self.config.model_size,
            'language': self.config.language,
            'device': self.config.device,
            'async_running': self.running,
            'is_processing': self.is_processing,
            'queue_size': self.recognition_queue.qsize() if self.running else 0,
            'stats': self.stats.copy()
        }
    
    def is_idle(self) -> bool:
        """
        检查Whisper是否空闲（队列为空且不在识别中）
        
        Returns:
            bool: 是否空闲
        """
        return self.recognition_queue.qsize() == 0 and not self.is_processing
    
    def _recognition_worker(self):
        """异步识别工作线程"""
        self.logger.info("Whisper识别工作线程已启动")
        
        while self.running:
            try:
                # 从队列获取语音片段
                speech_segment = self.recognition_queue.get(timeout=1.0)
                
                if not self.running:
                    break
                
                # 标记开始识别
                self.is_processing = True
                
                # 执行识别
                result = self.transcribe(speech_segment)
                
                # 标记识别完成
                self.is_processing = False
                
                # 调用结果回调
                if result and self.result_callback:
                    try:
                        self.result_callback(result)
                    except Exception as callback_error:
                        self.logger.error(f"结果回调执行失败: {callback_error}")
                
            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"识别工作线程错误: {e}")
                self.is_processing = False  # 确保错误时也重置标志
        
        self.is_processing = False  # 线程结束时重置标志
        self.logger.info("Whisper识别工作线程已停止")
    
    def _prepare_audio(self, audio_data: np.ndarray) -> np.ndarray:
        """
        准备音频数据用于Whisper处理
        
        Args:
            audio_data: 原始音频数据
            
        Returns:
            np.ndarray: 处理后的音频数据
        """
        try:
            # 转换为float32格式
            if audio_data.dtype == np.int16:
                audio_float = audio_data.astype(np.float32) / 32767.0
            elif audio_data.dtype == np.int32:
                audio_float = audio_data.astype(np.float32) / 2147483647.0
            else:
                audio_float = audio_data.astype(np.float32)
            
            # 确保音频长度至少0.1秒
            min_length = int(0.1 * 16000)  # Whisper使用16kHz
            if len(audio_float) < min_length:
                # 用零填充
                audio_float = np.pad(audio_float, (0, min_length - len(audio_float)))
            
            # 限制最大长度（30秒）
            max_length = int(30.0 * 16000)
            if len(audio_float) > max_length:
                audio_float = audio_float[:max_length]
            
            return audio_float
            
        except Exception as e:
            self.logger.error(f"准备音频数据失败: {e}")
            return np.array([], dtype=np.float32)
    
    def _get_transcription_options(self) -> Dict[str, Any]:
        """
        获取转录选项
        
        Returns:
            Dict: 转录选项
        """
        options = {
            "task": "transcribe",
            "fp16": self.config.fp16 and self.config.device != "cpu",
        }
        
        # 设置语言
        if self.config.language and self.config.language != "auto":
            options["language"] = self.config.language
        
        return options
    
    def _process_result(self, result: Dict[str, Any], processing_time: float) -> TranscriptionResult:
        """
        处理转录结果
        
        Args:
            result: Whisper转录结果
            processing_time: 处理时间
            
        Returns:
            TranscriptionResult: 处理后的结果
        """
        # 提取文本
        text = result.get("text", "").strip()
        
        # 提取语言
        language = result.get("language", "unknown")
        
        # 计算置信度
        confidence = self._calculate_confidence(result)
        
        # 创建结果对象
        transcription_result = TranscriptionResult(
            text=text,
            language=language,
            confidence=confidence,
            processing_time=processing_time,
            timestamp=time.time()
        )
        
        if text:
            self.logger.info(f"转录完成: '{text}' (语言: {language}, 耗时: {processing_time:.2f}秒)")
        else:
            self.logger.debug("转录结果为空")
        
        return transcription_result
    
    def _calculate_confidence(self, result: Dict[str, Any]) -> float:
        """
        计算转录置信度
        
        Args:
            result: Whisper转录结果
            
        Returns:
            float: 置信度分数
        """
        try:
            # 从segments中计算平均置信度
            segments = result.get("segments", [])
            if segments:
                total_prob = 0.0
                total_tokens = 0
                
                for segment in segments:
                    # 获取平均对数概率
                    avg_logprob = segment.get("avg_logprob", -1.0)
                    tokens = segment.get("tokens", [])
                    
                    if tokens and avg_logprob > -10:
                        # 将对数概率转换为概率
                        prob = np.exp(avg_logprob)
                        total_prob += prob * len(tokens)
                        total_tokens += len(tokens)
                
                if total_tokens > 0:
                    return min(1.0, max(0.0, total_prob / total_tokens))
            
            # 使用no_speech_prob作为备用
            no_speech_prob = result.get("no_speech_prob", 0.5)
            return max(0.1, 1.0 - no_speech_prob)
            
        except Exception as e:
            self.logger.debug(f"计算置信度失败: {e}")
            return 0.5
    
    def _update_stats(self, result: TranscriptionResult, processing_time: float):
        """
        更新统计信息
        
        Args:
            result: 转录结果
            processing_time: 处理时间
        """
        self.stats['total_recognitions'] += 1
        
        if result.text:
            self.stats['successful_recognitions'] += 1
        
        # 更新平均处理时间
        total = self.stats['total_recognitions']
        current_avg = self.stats['average_processing_time']
        self.stats['average_processing_time'] = (
            (current_avg * (total - 1) + processing_time) / total
        )