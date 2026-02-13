"""
Whisper语音识别模块

负责语音转文本处理和多语言识别。
"""

from .engine import WhisperEngine, SpeechSegment, TranscriptionResult

__all__ = ["WhisperEngine", "SpeechSegment", "TranscriptionResult"]