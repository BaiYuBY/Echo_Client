"""
ASR（自动语音识别）引擎模块

提供统一的ASR引擎接口和工厂方法。
"""

from .factory import create_asr_engine, ASREngineInterface
from ..whisper.engine import TranscriptionResult, SpeechSegment

__all__ = ['create_asr_engine', 'ASREngineInterface', 'TranscriptionResult', 'SpeechSegment']
