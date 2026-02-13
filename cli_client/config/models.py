"""
配置数据模型

定义各种配置的数据结构和验证规则。
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path
import json


@dataclass
class AudioConfig:
    """音频配置"""
    input_device: str = "default"
    output_device: str = "default"
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    output_volume: float = 0.8
    auto_resample: bool = True
    supported_sample_rates: List[int] = field(
        default_factory=lambda: [8000, 16000, 22050, 32000, 44100, 48000]
    )
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.sample_rate not in self.supported_sample_rates:
            return False
        if not (0.0 <= self.output_volume <= 1.0):
            return False
        if self.channels < 1 or self.channels > 2:
            return False
        if self.chunk_size < 64 or self.chunk_size > 8192:
            return False
        return True


@dataclass
class VADConfig:
    """VAD配置"""
    threshold: float = 0.5
    min_speech_duration: float = 0.3
    min_silence_duration: float = 0.5
    model_type: str = "silero"  # "silero", "webrtc", "energy", "funasr_vad"
    enabled: bool = True
    aggressiveness: int = 2  # VAD敏感度 (0-3)
    frame_duration: int = 30  # 帧持续时间 (10, 20, 30ms)
    speech_padding_start: float = 0.5  # 语音开始前的缓冲时间（秒）
    speech_padding_end: float = 0.5  # 语音结束后的缓冲时间（秒）
    
    def validate(self) -> bool:
        """验证配置参数"""
        if not (0.0 <= self.threshold <= 1.0):
            return False
        if self.min_speech_duration < 0.1 or self.min_speech_duration > 2.0:
            return False
        if self.min_silence_duration < 0.1 or self.min_silence_duration > 5.0:
            return False
        if self.model_type not in ["silero", "webrtc", "energy", "funasr_vad"]:
            return False
        if self.aggressiveness < 0 or self.aggressiveness > 3:
            return False
        if self.frame_duration not in [10, 20, 30]:
            return False
        return True


@dataclass
class WhisperConfig:
    """Whisper配置（已废弃，请使用ASRConfig）"""
    model_size: str = "base"
    language: str = "zh"
    device: str = "cpu"
    fp16: bool = False
    enabled: bool = True
    enable_smart_merge: bool = True
    merge_wait_timeout: float = 3.0
    pause_resume_timeout: float = 2.0
    
    def validate(self) -> bool:
        """验证配置参数"""
        valid_models = ["tiny", "base", "small", "medium", "large"]
        if self.model_size not in valid_models:
            return False
        if self.device not in ["cpu", "cuda"]:
            return False
        if self.merge_wait_timeout <= 0:
            return False
        return True


@dataclass
class ASRConfig:
    """ASR（自动语音识别）配置 - 统一的ASR引擎配置"""
    # 引擎选择
    engine_type: str = "whisper"  # "whisper" 或 "funasr"
    
    # 通用配置
    language: str = "auto"
    device: str = "cuda"
    enabled: bool = True
    enable_smart_merge: bool = True
    merge_wait_timeout: float = 2.0
    pause_resume_timeout: float = 0.3
    
    # Whisper特定配置
    model_size: str = "base"  # tiny, base, small, medium, large
    fp16: bool = False
    
    # FunASR特定配置
    model_path: str = ""  # FunASR模型路径
    hotwords: Optional[List[str]] = None  # 热词列表
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.engine_type not in ["whisper", "funasr"]:
            return False
        if self.device not in ["cpu", "cuda"]:
            return False
        if self.merge_wait_timeout <= 0:
            return False
        
        # Whisper特定验证
        if self.engine_type == "whisper":
            valid_models = ["tiny", "base", "small", "medium", "large"]
            if self.model_size not in valid_models:
                return False
        
        # FunASR特定验证
        if self.engine_type == "funasr":
            if not self.model_path:
                return False
        
        return True


@dataclass
class TTSConfig:
    """TTS流式播放配置"""
    immediate_start: bool = True  # 是否立即开始播放
    segment_wait_timeout: float = 30.0  # 等待片段的超时时间（秒）
    max_playback_duration: float = 600.0  # 最大播放时长（秒）
    max_queue_size: int = 100  # 最大队列大小
    enable_reordering: bool = True  # 是否启用片段重排序
    default_sample_rate: int = 32000  # 默认采样率
    audio_format: str = "wav"  # 音频格式
    session_timeout: float = 60.0  # session超时时间（秒）
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.segment_wait_timeout < 1.0 or self.segment_wait_timeout > 300.0:
            return False
        if self.max_playback_duration < 60.0 or self.max_playback_duration > 3600.0:
            return False
        if self.max_queue_size < 10 or self.max_queue_size > 1000:
            return False
        if self.default_sample_rate not in [16000, 22050, 32000, 44100, 48000]:
            return False
        if self.audio_format not in ["wav", "mp3", "ogg"]:
            return False
        if self.session_timeout < 10.0 or self.session_timeout > 600.0:
            return False
        return True


@dataclass
class ConnectionConfig:
    """连接配置"""
    hostname: str = "localhost"
    port: int = 8080
    connection_mode: str = "websocket"
    timeout: int = 30
    retry_attempts: int = 3
    retry_delay: int = 5
    # SSH认证相关字段
    username: Optional[str] = None
    password: Optional[str] = None
    key_filename: Optional[str] = None
    auth_method: str = "key"  # "key" 或 "password"
    
    def validate(self) -> bool:
        """验证配置参数"""
        if not (1 <= self.port <= 65535):
            return False
        if self.connection_mode not in ["websocket", "ssh"]:
            return False
        if self.timeout < 5 or self.timeout > 300:
            return False
        if self.retry_attempts < 0 or self.retry_attempts > 10:
            return False
        if self.retry_delay < 1 or self.retry_delay > 60:
            return False
        if self.auth_method not in ["key", "password"]:
            return False
        return True


@dataclass
class DisplayConfig:
    """显示配置"""
    show_audio_level: bool = True
    update_interval: float = 0.1
    log_level: str = "INFO"
    color_enabled: bool = True
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.update_interval < 0.01 or self.update_interval > 1.0:
            return False
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.log_level not in valid_levels:
            return False
        return True


@dataclass
class CLIConfig:
    """CLI主配置"""
    app_name: str = "CLI Voice Client"
    version: str = "1.0.0"
    debug_mode: bool = False
    auto_start: bool = False
    save_conversations: bool = True
    conversation_format: str = "json"
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.conversation_format not in ["json", "txt"]:
            return False
        return True


@dataclass
class DebugConfig:
    """调试配置"""
    enabled: bool = False
    save_audio_segments: bool = False
    audio_output_dir: str = "debug_audio"
    max_segments: int = 100
    cleanup_on_exit: bool = True
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.max_segments < 0:
            return False
        return True


@dataclass
class LanguageFilterConfig:
    """语言过滤配置"""
    enabled: bool = True
    allowed_languages: List[str] = field(default_factory=lambda: ["zh", "en"])
    detection_method: str = "whisper"
    strict_mode: bool = True
    log_filtered_content: bool = False
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.detection_method not in ["whisper", "langdetect"]:
            return False
        if not self.allowed_languages:
            return False
        return True


@dataclass
class APILoggingConfig:
    """API日志记录配置"""
    enabled: bool = False
    output_directory: str = "tmp"
    log_requests: bool = True
    log_responses: bool = True
    log_websocket_messages: bool = True
    include_audio_data: bool = False
    max_files: int = 1000
    file_prefix: str = "api_log"
    detailed_logging: bool = True
    
    def validate(self) -> bool:
        """验证配置参数"""
        if self.max_files < 0:
            return False
        if not self.output_directory:
            return False
        return True


# 配置类型映射
CONFIG_CLASSES = {
    "audio": AudioConfig,
    "vad": VADConfig,
    "whisper": WhisperConfig,  # 保持向后兼容
    "asr": ASRConfig,  # 新的统一ASR配置
    "connection": ConnectionConfig,
    "display": DisplayConfig,
    "cli": CLIConfig,
    "debug": DebugConfig,
    "tts": TTSConfig,
    "language_filter": LanguageFilterConfig,
    "api_logging": APILoggingConfig
}


def create_default_config(config_type: str) -> Any:
    """
    创建默认配置实例
    
    Args:
        config_type: 配置类型
        
    Returns:
        默认配置实例
    """
    if config_type not in CONFIG_CLASSES:
        raise ValueError(f"未知的配置类型: {config_type}")
    
    return CONFIG_CLASSES[config_type]()


def config_from_dict(config_type: str, data: Dict[str, Any]) -> Any:
    """
    从字典创建配置实例
    
    Args:
        config_type: 配置类型
        data: 配置数据字典
        
    Returns:
        配置实例
    """
    if config_type not in CONFIG_CLASSES:
        raise ValueError(f"未知的配置类型: {config_type}")
    
    config_class = CONFIG_CLASSES[config_type]
    return config_class(**data)


def config_to_dict(config_instance: Any) -> Dict[str, Any]:
    """
    将配置实例转换为字典
    
    Args:
        config_instance: 配置实例
        
    Returns:
        配置数据字典
    """
    if hasattr(config_instance, '__dict__'):
        return config_instance.__dict__
    else:
        # 对于dataclass，使用asdict
        from dataclasses import asdict
        return asdict(config_instance)