"""
语音活动检测模块

负责实时语音活动检测和语音片段分割。
"""

from .system import (
    VADSystem, 
    SpeechSegment, 
    VADInterface, 
    SileroVAD, 
    EnergyVAD,
    create_vad_system,
    create_custom_vad
)

__all__ = [
    "VADSystem", 
    "SpeechSegment", 
    "VADInterface", 
    "SileroVAD", 
    "EnergyVAD",
    "create_vad_system",
    "create_custom_vad"
]