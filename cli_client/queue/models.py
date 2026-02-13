"""
Queue system data models for CLI Voice Client.

This module defines the data structures used in the queue system for
audio processing, text processing, and playback operations.
"""

from dataclasses import dataclass
from typing import Optional, Any
import numpy as np
from datetime import datetime


@dataclass
class AudioData:
    """Audio data for VAD processing queue."""
    audio_chunk: np.ndarray
    timestamp: float
    sample_rate: int
    channels: int
    source: str  # "microphone", "file", etc.


@dataclass
class TextData:
    """Text data for recognition results and server communication."""
    text: str
    confidence: float
    language: str
    timestamp: float
    source: str  # "whisper", "user_input", etc.
    metadata: Optional[dict] = None


@dataclass
class PlaybackData:
    """Audio playback data for independent audio playback queue."""
    audio_data: bytes
    sample_rate: int
    channels: int
    format: str  # "wav", "mp3", "raw", etc.
    timestamp: float
    priority: int = 0  # Higher number = higher priority
    metadata: Optional[dict] = None


@dataclass
class QueueItem:
    """Generic queue item wrapper."""
    data: Any
    item_type: str
    timestamp: float
    priority: int = 0
    retry_count: int = 0
    max_retries: int = 3
    
    def __post_init__(self):
        if self.timestamp == 0:
            self.timestamp = datetime.now().timestamp()


@dataclass
class QueueStats:
    """Queue statistics for monitoring."""
    name: str
    size: int
    max_size: int
    total_items_processed: int
    total_items_dropped: int
    average_processing_time: float
    last_activity: float