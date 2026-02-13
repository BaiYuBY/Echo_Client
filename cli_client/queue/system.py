"""
Multi-queue management system for CLI Voice Client.

This module implements a thread-safe queue system that manages multiple
independent queues for audio processing, text processing, and playback operations.
"""

import threading
import queue
import time
import logging
from typing import Dict, Optional, Any, Callable, List
from enum import Enum
from datetime import datetime

from .models import AudioData, TextData, PlaybackData, QueueItem, QueueStats


class QueueType(Enum):
    """Predefined queue types for the system."""
    AUDIO_INPUT = "audio_input_queue"
    RECOGNITION = "recognition_queue"
    TEXT_OUTPUT = "text_output_queue"
    SERVER_RESPONSE = "server_response_queue"
    AUDIO_PLAYBACK = "audio_playback_queue"


class OverflowStrategy(Enum):
    """Queue overflow handling strategies."""
    DROP_OLDEST = "drop_oldest"
    DROP_NEWEST = "drop_newest"
    BLOCK = "block"
    RAISE_EXCEPTION = "raise_exception"


class QueueSystem:
    """
    Multi-queue management system with thread-safe operations.
    
    Manages multiple independent queues for different data types and processing stages.
    Supports configurable queue sizes, overflow strategies, and monitoring.
    """
    
    def __init__(self, default_max_size: int = 1000):
        """
        Initialize the queue system.
        
        Args:
            default_max_size: Default maximum size for new queues
        """
        self.default_max_size = default_max_size
        self._queues: Dict[str, queue.Queue] = {}
        self._queue_configs: Dict[str, dict] = {}
        self._queue_stats: Dict[str, QueueStats] = {}
        self._callbacks: Dict[str, List[Callable]] = {}
        self._lock = threading.RLock()
        self._logger = logging.getLogger(__name__)
        
        # Initialize predefined queues
        self._initialize_default_queues()
    
    def _initialize_default_queues(self):
        """Initialize the predefined queues with default configurations."""
        queue_configs = {
            QueueType.AUDIO_INPUT.value: {
                "max_size": 500,
                "overflow_strategy": OverflowStrategy.DROP_OLDEST,
                "priority_enabled": False
            },
            QueueType.RECOGNITION.value: {
                "max_size": 100,
                "overflow_strategy": OverflowStrategy.DROP_OLDEST,
                "priority_enabled": True
            },
            QueueType.TEXT_OUTPUT.value: {
                "max_size": 200,
                "overflow_strategy": OverflowStrategy.BLOCK,
                "priority_enabled": False
            },
            QueueType.SERVER_RESPONSE.value: {
                "max_size": 100,
                "overflow_strategy": OverflowStrategy.DROP_OLDEST,
                "priority_enabled": True
            },
            QueueType.AUDIO_PLAYBACK.value: {
                "max_size": 50,
                "overflow_strategy": OverflowStrategy.DROP_OLDEST,
                "priority_enabled": True
            }
        }
        
        for queue_name, config in queue_configs.items():
            self.create_queue(queue_name, **config)
    
    def create_queue(self, name: str, max_size: Optional[int] = None, 
                    overflow_strategy: OverflowStrategy = OverflowStrategy.DROP_OLDEST,
                    priority_enabled: bool = False) -> queue.Queue:
        """
        Create a new queue with specified configuration.
        
        Args:
            name: Queue name
            max_size: Maximum queue size (None for unlimited)
            overflow_strategy: How to handle queue overflow
            priority_enabled: Whether to enable priority queuing
            
        Returns:
            The created queue object
        """
        with self._lock:
            if name in self._queues:
                self._logger.warning(f"Queue '{name}' already exists, returning existing queue")
                return self._queues[name]
            
            max_size = max_size or self.default_max_size
            
            if priority_enabled:
                # Use PriorityQueue for priority-enabled queues
                new_queue = queue.PriorityQueue(maxsize=max_size)
            else:
                new_queue = queue.Queue(maxsize=max_size)
            
            self._queues[name] = new_queue
            self._queue_configs[name] = {
                "max_size": max_size,
                "overflow_strategy": overflow_strategy,
                "priority_enabled": priority_enabled
            }
            self._queue_stats[name] = QueueStats(
                name=name,
                size=0,
                max_size=max_size,
                total_items_processed=0,
                total_items_dropped=0,
                average_processing_time=0.0,
                last_activity=time.time()
            )
            self._callbacks[name] = []
            
            self._logger.info(f"Created queue '{name}' with max_size={max_size}, "
                            f"overflow_strategy={overflow_strategy.value}, "
                            f"priority_enabled={priority_enabled}")
            
            return new_queue
    
    def put_audio_data(self, data: AudioData, queue_name: str = None, 
                      priority: int = 0, timeout: Optional[float] = None) -> bool:
        """
        Put audio data into the specified queue.
        
        Args:
            data: AudioData object to queue
            queue_name: Target queue name (defaults to AUDIO_INPUT)
            priority: Item priority (higher = more important)
            timeout: Timeout for blocking operations
            
        Returns:
            True if item was successfully queued, False otherwise
        """
        queue_name = queue_name or QueueType.AUDIO_INPUT.value
        item = QueueItem(data=data, item_type="audio", timestamp=time.time(), priority=priority)
        return self._put_item(queue_name, item, timeout)
    
    def put_text_data(self, data: TextData, queue_name: str = None, 
                     priority: int = 0, timeout: Optional[float] = None) -> bool:
        """
        Put text data into the specified queue.
        
        Args:
            data: TextData object to queue
            queue_name: Target queue name (defaults to TEXT_OUTPUT)
            priority: Item priority (higher = more important)
            timeout: Timeout for blocking operations
            
        Returns:
            True if item was successfully queued, False otherwise
        """
        queue_name = queue_name or QueueType.TEXT_OUTPUT.value
        item = QueueItem(data=data, item_type="text", timestamp=time.time(), priority=priority)
        return self._put_item(queue_name, item, timeout)
    
    def put_playback_data(self, data: PlaybackData, priority: int = None, 
                         timeout: Optional[float] = None) -> bool:
        """
        Put playback data into the audio playback queue.
        
        Args:
            data: PlaybackData object to queue
            priority: Item priority (uses data.priority if not specified)
            timeout: Timeout for blocking operations
            
        Returns:
            True if item was successfully queued, False otherwise
        """
        priority = priority if priority is not None else data.priority
        item = QueueItem(data=data, item_type="playback", timestamp=time.time(), priority=priority)
        return self._put_item(QueueType.AUDIO_PLAYBACK.value, item, timeout)
    
    def put_item(self, queue_name: str, item: Any, timeout: Optional[float] = None) -> bool:
        """
        Put a generic item into the specified queue.
        
        Args:
            queue_name: Target queue name
            item: Item to queue
            timeout: Timeout for blocking operations
            
        Returns:
            True if item was successfully queued, False otherwise
        """
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return False
            
            target_queue = self._queues[queue_name]
            config = self._queue_configs[queue_name]
            
            try:
                target_queue.put(item, 
                               block=(config["overflow_strategy"] == OverflowStrategy.BLOCK),
                               timeout=timeout)
                return True
                
            except queue.Full:
                # Handle overflow by dropping oldest if configured
                if config["overflow_strategy"] == OverflowStrategy.DROP_OLDEST:
                    try:
                        target_queue.get_nowait()  # Remove oldest
                        target_queue.put_nowait(item)  # Add new
                        return True
                    except queue.Empty:
                        pass
                return False
    
    def get_item(self, queue_name: str, timeout: Optional[float] = None) -> Optional[Any]:
        """
        Get the next item from the specified queue.
        
        Args:
            queue_name: Source queue name
            timeout: Timeout for blocking operations
            
        Returns:
            Next item or None if queue is empty/timeout
        """
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return None
            
            target_queue = self._queues[queue_name]
            
            try:
                return target_queue.get(block=True, timeout=timeout)
            except queue.Empty:
                return None
    def _put_item(self, queue_name: str, item: QueueItem, timeout: Optional[float] = None) -> bool:
        """
        Internal method to put an item into a queue with overflow handling.
        
        Args:
            queue_name: Target queue name
            item: QueueItem to put
            timeout: Timeout for blocking operations
            
        Returns:
            True if item was successfully queued, False otherwise
        """
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return False
            
            target_queue = self._queues[queue_name]
            config = self._queue_configs[queue_name]
            stats = self._queue_stats[queue_name]
            
            try:
                if config["priority_enabled"]:
                    # For priority queues, use negative priority for correct ordering
                    # (PriorityQueue returns smallest item first)
                    target_queue.put((-item.priority, item.timestamp, item), 
                                   block=(config["overflow_strategy"] == OverflowStrategy.BLOCK),
                                   timeout=timeout)
                else:
                    target_queue.put(item, 
                                   block=(config["overflow_strategy"] == OverflowStrategy.BLOCK),
                                   timeout=timeout)
                
                # Update statistics
                stats.size = target_queue.qsize()
                stats.last_activity = time.time()
                
                # Trigger callbacks
                self._trigger_callbacks(queue_name, "item_added", item)
                
                return True
                
            except queue.Full:
                return self._handle_queue_overflow(queue_name, item, timeout)
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return False
            
            target_queue = self._queues[queue_name]
            config = self._queue_configs[queue_name]
            stats = self._queue_stats[queue_name]
            
            try:
                if config["priority_enabled"]:
                    # For priority queues, use negative priority for correct ordering
                    # (PriorityQueue returns smallest item first)
                    target_queue.put((-item.priority, item.timestamp, item), 
                                   block=(config["overflow_strategy"] == OverflowStrategy.BLOCK),
                                   timeout=timeout)
                else:
                    target_queue.put(item, 
                                   block=(config["overflow_strategy"] == OverflowStrategy.BLOCK),
                                   timeout=timeout)
                
                # Update statistics
                stats.size = target_queue.qsize()
                stats.last_activity = time.time()
                
                # Trigger callbacks
                self._trigger_callbacks(queue_name, "item_added", item)
                
                return True
                
            except queue.Full:
                return self._handle_queue_overflow(queue_name, item, timeout)
    
    def _handle_queue_overflow(self, queue_name: str, item: QueueItem, 
                              timeout: Optional[float] = None) -> bool:
        """
        Handle queue overflow based on the configured strategy.
        
        Args:
            queue_name: Name of the full queue
            item: Item that couldn't be added
            timeout: Timeout for operations
            
        Returns:
            True if item was eventually queued, False otherwise
        """
        config = self._queue_configs[queue_name]
        stats = self._queue_stats[queue_name]
        strategy = config["overflow_strategy"]
        
        if strategy == OverflowStrategy.DROP_OLDEST:
            # Remove oldest item and add new one
            try:
                self.get_next_item(queue_name, timeout=0.1)  # Remove oldest
                return self._put_item(queue_name, item, timeout)
            except queue.Empty:
                pass
        
        elif strategy == OverflowStrategy.DROP_NEWEST:
            # Simply drop the new item
            stats.total_items_dropped += 1
            self._logger.warning(f"Dropped newest item from queue '{queue_name}' due to overflow")
            return False
        
        elif strategy == OverflowStrategy.RAISE_EXCEPTION:
            raise queue.Full(f"Queue '{queue_name}' is full")
        
        # For BLOCK strategy, the exception was already raised by queue.put()
        stats.total_items_dropped += 1
        return False
    
    def get_next_item(self, queue_name: str, timeout: Optional[float] = None) -> Optional[QueueItem]:
        """
        Get the next item from the specified queue.
        
        Args:
            queue_name: Source queue name
            timeout: Timeout for blocking operations
            
        Returns:
            Next QueueItem or None if queue is empty/timeout
        """
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return None
            
            target_queue = self._queues[queue_name]
            config = self._queue_configs[queue_name]
            stats = self._queue_stats[queue_name]
            
            try:
                if config["priority_enabled"]:
                    # For priority queues, unpack the tuple
                    _, _, item = target_queue.get(block=True, timeout=timeout)
                else:
                    item = target_queue.get(block=True, timeout=timeout)
                
                # Update statistics
                stats.size = target_queue.qsize()
                stats.total_items_processed += 1
                stats.last_activity = time.time()
                
                # Trigger callbacks
                self._trigger_callbacks(queue_name, "item_removed", item)
                
                return item
                
            except queue.Empty:
                return None
    
    def clear_queue(self, queue_name: str) -> int:
        """
        Clear all items from the specified queue.
        
        Args:
            queue_name: Queue to clear
            
        Returns:
            Number of items removed
        """
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return 0
            
            target_queue = self._queues[queue_name]
            stats = self._queue_stats[queue_name]
            
            items_removed = 0
            while not target_queue.empty():
                try:
                    target_queue.get_nowait()
                    items_removed += 1
                except queue.Empty:
                    break
            
            stats.size = 0
            stats.last_activity = time.time()
            
            self._logger.info(f"Cleared {items_removed} items from queue '{queue_name}'")
            self._trigger_callbacks(queue_name, "queue_cleared", items_removed)
            
            return items_removed
    
    def get_queue_stats(self, queue_name: str) -> Optional[QueueStats]:
        """
        Get statistics for the specified queue.
        
        Args:
            queue_name: Queue name
            
        Returns:
            QueueStats object or None if queue doesn't exist
        """
        with self._lock:
            if queue_name not in self._queue_stats:
                return None
            
            stats = self._queue_stats[queue_name]
            # Update current size
            if queue_name in self._queues:
                stats.size = self._queues[queue_name].qsize()
            
            return stats
    
    def get_all_queue_stats(self) -> Dict[str, QueueStats]:
        """
        Get statistics for all queues.
        
        Returns:
            Dictionary mapping queue names to their statistics
        """
        with self._lock:
            all_stats = {}
            for queue_name in self._queues:
                all_stats[queue_name] = self.get_queue_stats(queue_name)
            return all_stats
    
    def register_callback(self, queue_name: str, callback: Callable) -> bool:
        """
        Register a callback for queue events.
        
        Args:
            queue_name: Queue to monitor
            callback: Function to call on events (event_type, data)
            
        Returns:
            True if callback was registered successfully
        """
        with self._lock:
            if queue_name not in self._queues:
                self._logger.error(f"Queue '{queue_name}' does not exist")
                return False
            
            self._callbacks[queue_name].append(callback)
            return True
    
    def _trigger_callbacks(self, queue_name: str, event_type: str, data: Any):
        """
        Trigger all registered callbacks for a queue event.
        
        Args:
            queue_name: Queue that generated the event
            event_type: Type of event ("item_added", "item_removed", "queue_cleared")
            data: Event data
        """
        callbacks = self._callbacks.get(queue_name, [])
        for callback in callbacks:
            try:
                callback(event_type, data)
            except Exception as e:
                self._logger.error(f"Error in callback for queue '{queue_name}': {e}")
    
    def queue_exists(self, queue_name: str) -> bool:
        """
        Check if a queue exists.
        
        Args:
            queue_name: Queue name to check
            
        Returns:
            True if queue exists, False otherwise
        """
        with self._lock:
            return queue_name in self._queues
    
    def get_queue_size(self, queue_name: str) -> int:
        """
        Get current size of the specified queue.
        
        Args:
            queue_name: Queue name
            
        Returns:
            Current queue size, -1 if queue doesn't exist
        """
        with self._lock:
            if queue_name not in self._queues:
                return -1
            return self._queues[queue_name].qsize()
    
    def is_queue_empty(self, queue_name: str) -> bool:
        """
        Check if the specified queue is empty.
        
        Args:
            queue_name: Queue name
            
        Returns:
            True if queue is empty, False otherwise (or if queue doesn't exist)
        """
        with self._lock:
            if queue_name not in self._queues:
                return False
            return self._queues[queue_name].empty()
    
    def shutdown(self):
        """
        Shutdown the queue system and clear all queues.
        """
        with self._lock:
            self._logger.info("Shutting down queue system")
            
            # Clear all queues
            for queue_name in list(self._queues.keys()):
                self.clear_queue(queue_name)
            
            # Clear all data structures
            self._queues.clear()
            self._queue_configs.clear()
            self._queue_stats.clear()
            self._callbacks.clear()
            
            self._logger.info("Queue system shutdown complete")