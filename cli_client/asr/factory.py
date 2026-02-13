"""
ASR引擎工厂

根据配置创建相应的ASR引擎实例。
"""

from typing import Protocol, Optional, Callable, Dict, Any
from ..config.models import ASRConfig
from ..utils.logging import get_logger


class ASREngineInterface(Protocol):
    """ASR引擎接口协议"""
    
    def load_model(self, model_path: Optional[str] = None) -> bool:
        """加载模型"""
        ...
    
    def start_async_processing(self) -> bool:
        """启动异步处理"""
        ...
    
    def stop_async_processing(self):
        """停止异步处理"""
        ...
    
    def transcribe(self, speech_segment) -> Optional[Any]:
        """同步转录"""
        ...
    
    def transcribe_async(self, speech_segment) -> bool:
        """异步转录"""
        ...
    
    def set_result_callback(self, callback: Callable):
        """设置结果回调"""
        ...
    
    def set_error_callback(self, callback: Callable):
        """设置错误回调"""
        ...
    
    def set_language(self, language: str):
        """设置语言"""
        ...
    
    def get_status(self) -> Dict[str, Any]:
        """获取状态"""
        ...
    
    def is_idle(self) -> bool:
        """是否空闲"""
        ...


def create_asr_engine(config: ASRConfig) -> Optional[ASREngineInterface]:
    """
    根据配置创建ASR引擎
    
    Args:
        config: ASR配置
        
    Returns:
        ASR引擎实例，失败时返回None
    """
    logger = get_logger(__name__)
    
    try:
        if config.engine_type == "whisper":
            logger.info("创建Whisper ASR引擎")
            from ..whisper.engine import WhisperEngine
            
            # 创建Whisper兼容的配置
            from ..config.models import WhisperConfig
            whisper_config = WhisperConfig(
                model_size=config.model_size,
                language=config.language,
                device=config.device,
                fp16=config.fp16,
                enabled=config.enabled,
                enable_smart_merge=config.enable_smart_merge,
                merge_wait_timeout=config.merge_wait_timeout,
                pause_resume_timeout=config.pause_resume_timeout
            )
            
            return WhisperEngine(whisper_config)
            
        elif config.engine_type == "funasr":
            logger.info("创建FunASR ASR引擎")
            from ..funasr.engine import FunASREngine
            
            return FunASREngine(config)
            
        else:
            logger.error(f"未知的ASR引擎类型: {config.engine_type}")
            return None
            
    except ImportError as e:
        logger.error(f"导入ASR引擎模块失败: {e}")
        logger.error(f"请确保已安装相应的依赖包")
        return None
    except Exception as e:
        logger.error(f"创建ASR引擎失败: {e}")
        return None
