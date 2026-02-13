"""
FunASR语音识别引擎

负责语音转文本处理、异步识别和结果回调处理。
"""

import numpy as np
import logging
import time
import threading
import queue
import torch
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass

from ..config.models import ASRConfig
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


class FunASREngine:
    """FunASR语音识别引擎"""
    
    def __init__(self, config: ASRConfig):
        """
        初始化FunASR引擎
        
        Args:
            config: ASR配置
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
        
        self.logger.info("FunASR引擎已初始化")
    
    def load_model(self, model_path: Optional[str] = None) -> bool:
        """
        加载FunASR模型
        
        Args:
            model_path: 模型路径，如果为None则使用配置中的路径
            
        Returns:
            bool: 加载是否成功
        """
        try:
            from funasr import AutoModel
            
            model_to_load = model_path or self.config.model_path
            
            self.logger.info(f"正在加载FunASR模型: {model_to_load}")
            
            # 加载模型
            self.model = AutoModel(
                model=model_to_load,
                trust_remote_code=True,
                remote_code='./Fun-ASR/model.py',
                device=self.config.device,
                disable_update=True
            )
            
            # 更新配置
            if model_path:
                self.config.model_path = model_path
            
            self.logger.info(f"FunASR模型加载成功: {model_to_load}")
            return True
            
        except ImportError:
            self.logger.error("FunASR未安装，请运行: pip install funasr")
            return False
        except Exception as e:
            self.logger.error(f"加载FunASR模型失败: {e}")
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
                name="FunASRWorker"
            )
            self.worker_thread.start()
            
            self.logger.info("FunASR异步处理线程已启动")
            return True
            
        except Exception as e:
            self.logger.error(f"启动异步处理失败: {e}")
            return False
    
    def stop_async_processing(self):
        """停止异步处理线程"""
        try:
            if not self.running:
                return
            
            self.logger.info("正在停止FunASR异步处理...")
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
            
            self.logger.info("FunASR异步处理已停止")
            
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
            audio_tensor = self._prepare_audio(speech_segment.audio_data)
            
            if audio_tensor is None or audio_tensor.shape[0] == 0:
                self.logger.error("准备后的音频数据为空，跳过转录")
                return None
            
            self.logger.debug(f"开始转录音频，原始长度: {len(speech_segment.audio_data)}, 处理后长度: {audio_tensor.shape[0]}")
            
            # 设置转录选项
            generate_kwargs = self._get_transcription_options(audio_tensor)
            
            # 执行转录
            result = self.model.generate(**generate_kwargs)
            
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
    
    def set_hotwords(self, hotwords: List[str]):
        """
        设置热词列表
        
        Args:
            hotwords: 热词列表
        """
        self.config.hotwords = hotwords
        self.logger.info(f"已设置 {len(hotwords)} 个热词")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取引擎状态
        
        Returns:
            Dict: 状态信息
        """
        return {
            'model_loaded': self.model is not None,
            'model_path': self.config.model_path,
            'language': self.config.language,
            'device': self.config.device,
            'async_running': self.running,
            'is_processing': self.is_processing,
            'queue_size': self.recognition_queue.qsize() if self.running else 0,
            'hotwords_count': len(self.config.hotwords) if self.config.hotwords else 0,
            'stats': self.stats.copy()
        }
    
    def is_idle(self) -> bool:
        """
        检查FunASR是否空闲（队列为空且不在识别中）
        
        Returns:
            bool: 是否空闲
        """
        return self.recognition_queue.qsize() == 0 and not self.is_processing
    
    def _recognition_worker(self):
        """异步识别工作线程"""
        self.logger.info("FunASR识别工作线程已启动")
        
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
        self.logger.info("FunASR识别工作线程已停止")
    
    def _prepare_audio(self, audio_data: np.ndarray) -> Optional[torch.Tensor]:
        """
        准备音频数据用于FunASR处理
        
        Args:
            audio_data: 原始音频数据
            
        Returns:
            torch.Tensor: 处理后的音频张量
        """
        try:
            # 转换为float32格式并归一化到[-1, 1]
            if audio_data.dtype == np.int16:
                audio_float = audio_data.astype(np.float32) / 32768.0
            elif audio_data.dtype == np.int32:
                audio_float = audio_data.astype(np.float32) / 2147483647.0
            else:
                audio_float = audio_data.astype(np.float32)
            
            # 确保音频长度至少0.1秒
            min_length = int(0.1 * 16000)  # FunASR使用16kHz
            if len(audio_float) < min_length:
                # 用零填充
                audio_float = np.pad(audio_float, (0, min_length - len(audio_float)))
            
            # 限制最大长度（30秒）
            max_length = int(30.0 * 16000)
            if len(audio_float) > max_length:
                audio_float = audio_float[:max_length]
            
            # 转换为torch.Tensor
            audio_tensor = torch.from_numpy(audio_float)
            
            return audio_tensor
            
        except Exception as e:
            self.logger.error(f"准备音频数据失败: {e}")
            return None
    
    def _get_transcription_options(self, audio_tensor: torch.Tensor) -> Dict[str, Any]:
        """
        获取转录选项
        
        Args:
            audio_tensor: 音频张量
            
        Returns:
            Dict: 转录选项
        """
        options = {
            "input": [audio_tensor],  # 传入Tensor列表
            "cache": {},
            "batch_size": 1,
            "language": self.config.language if self.config.language != "auto" else "auto",
            "itn": True  # 逆文本归一化
        }
        
        # 如果有热词，添加到识别参数中
        if self.config.hotwords:
            options["hotwords"] = self.config.hotwords
        
        return options
    
    def _process_result(self, result: Any, processing_time: float) -> TranscriptionResult:
        """
        处理转录结果
        
        Args:
            result: FunASR转录结果
            processing_time: 处理时间
            
        Returns:
            TranscriptionResult: 处理后的结果
        """
        # 提取文本
        text = ""
        language = "unknown"
        confidence = 0.5
        
        try:
            if isinstance(result, list) and len(result) > 0:
                text = result[0].get("text", "").strip()
                # 基于字符特征检测语言
                language = self._detect_language_by_characters(text)
                # FunASR可能不返回置信度，使用默认值
                confidence = 0.8 if text else 0.0
        except Exception as e:
            self.logger.error(f"解析FunASR结果失败: {e}")
        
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
    
    def _detect_language_by_characters(self, text: str) -> str:
        """
        基于字符特征检测语言
        
        Args:
            text: 要检测的文本
            
        Returns:
            str: 检测到的语言代码
        """
        if not text or not text.strip():
            return "unknown"
        
        # 定义字符范围
        language_ranges = {
            'zh': [
                (0x4e00, 0x9fff),   # CJK统一汉字
                (0x3400, 0x4dbf),   # CJK扩展A
                (0x20000, 0x2a6df), # CJK扩展B
                (0x3007, 0x3007),   # 汉字数字零
                (0xff01, 0xff5e),   # 全角字符
            ],
            'ja': [
                (0x3040, 0x309f),   # 平假名
                (0x30a0, 0x30ff),   # 片假名
            ],
            'ko': [
                (0xac00, 0xd7af),   # 韩文音节
                (0x1100, 0x11ff),   # 韩文字母
                (0x3130, 0x318f),   # 韩文兼容字母
            ],
            'ar': [
                (0x0600, 0x06ff),   # 阿拉伯文
                (0x0750, 0x077f),   # 阿拉伯文补充
            ],
            'ru': [
                (0x0400, 0x04ff),   # 西里尔字母
                (0x0500, 0x052f),   # 西里尔字母补充
            ],
            'th': [
                (0x0e00, 0x0e7f),   # 泰文
            ],
            'hi': [
                (0x0900, 0x097f),   # 天城文（印地语）
            ],
            'he': [
                (0x0590, 0x05ff),   # 希伯来文
            ]
        }
        
        # 统计各语言字符数
        language_scores = {}
        total_chars = 0
        
        for char in text:
            # 跳过空格和标点
            if char.isspace() or char in '.,!?;:()[]{}"\'-':
                continue
            
            total_chars += 1
            char_code = ord(char)
            
            # 检查字符属于哪种语言
            for lang, ranges in language_ranges.items():
                for start, end in ranges:
                    if start <= char_code <= end:
                        language_scores[lang] = language_scores.get(lang, 0) + 1
                        break
        
        # 如果没有统计到任何字符，检查是否包含拉丁字母
        if total_chars == 0:
            return "unknown"
        
        # 如果检测到非拉丁文字符，返回得分最高的语言
        if language_scores:
            max_lang = max(language_scores.items(), key=lambda x: x[1])
            # 只有当该语言字符占比超过20%时才认为是该语言
            if max_lang[1] / total_chars > 0.2:
                self.logger.debug(f"字符检测: {max_lang[0]} ({max_lang[1]}/{total_chars} = {max_lang[1]/total_chars:.2%})")
                return max_lang[0]
        
        # 如果没有检测到非拉丁文字符，检查是否包含拉丁字母
        import re
        if re.search(r'[a-zA-Z]', text):
            self.logger.debug("字符检测: 检测到拉丁字母，判定为英语")
            return "en"
        
        # 默认返回unknown
        return "unknown"
    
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
