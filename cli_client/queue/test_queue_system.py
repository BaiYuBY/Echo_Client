"""
Tests for the queue system implementation.

This module contains unit tests and basic functionality tests for the
multi-queue management system.
"""

import unittest
import time
import threading
import numpy as np
from queue import Empty

from .system import QueueSystem, QueueType, OverflowStrategy
from .models import AudioData, TextData, PlaybackData


class TestQueueSystem(unittest.TestCase):
    """Test cases for QueueSystem functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.queue_system = QueueSystem(default_max_size=10)
    
    def tearDown(self):
        """Clean up after tests."""
        self.queue_system.shutdown()
    
    def test_queue_creation(self):
        """Test basic queue creation."""
        # Test creating a new queue
        queue_name = "test_queue"
        queue_obj = self.queue_system.create_queue(queue_name, max_size=5)
        
        self.assertIsNotNone(queue_obj)
        self.assertTrue(self.queue_system.queue_exists(queue_name))
        self.assertEqual(self.queue_system.get_queue_size(queue_name), 0)
        self.assertTrue(self.queue_system.is_queue_empty(queue_name))
    
    def test_default_queues_initialization(self):
        """Test that default queues are created on initialization."""
        expected_queues = [
            QueueType.AUDIO_INPUT.value,
            QueueType.RECOGNITION.value,
            QueueType.TEXT_OUTPUT.value,
            QueueType.SERVER_RESPONSE.value,
            QueueType.AUDIO_PLAYBACK.value
        ]
        
        for queue_name in expected_queues:
            self.assertTrue(self.queue_system.queue_exists(queue_name))
    
    def test_audio_data_operations(self):
        """Test putting and getting audio data."""
        # Create test audio data
        audio_data = AudioData(
            audio_chunk=np.array([1, 2, 3, 4, 5]),
            timestamp=time.time(),
            sample_rate=16000,
            channels=1,
            source="test"
        )
        
        # Put audio data
        success = self.queue_system.put_audio_data(audio_data)
        self.assertTrue(success)
        
        # Check queue size
        self.assertEqual(self.queue_system.get_queue_size(QueueType.AUDIO_INPUT.value), 1)
        
        # Get audio data
        item = self.queue_system.get_next_item(QueueType.AUDIO_INPUT.value, timeout=1.0)
        self.assertIsNotNone(item)
        self.assertEqual(item.item_type, "audio")
        self.assertEqual(item.data.source, "test")
        self.assertEqual(item.data.sample_rate, 16000)
    
    def test_text_data_operations(self):
        """Test putting and getting text data."""
        # Create test text data
        text_data = TextData(
            text="Hello, world!",
            confidence=0.95,
            language="en",
            timestamp=time.time(),
            source="test"
        )
        
        # Put text data
        success = self.queue_system.put_text_data(text_data)
        self.assertTrue(success)
        
        # Get text data
        item = self.queue_system.get_next_item(QueueType.TEXT_OUTPUT.value, timeout=1.0)
        self.assertIsNotNone(item)
        self.assertEqual(item.item_type, "text")
        self.assertEqual(item.data.text, "Hello, world!")
        self.assertEqual(item.data.confidence, 0.95)
    
    def test_playback_data_operations(self):
        """Test putting and getting playback data."""
        # Create test playback data
        playback_data = PlaybackData(
            audio_data=b"fake_audio_data",
            sample_rate=22050,
            channels=2,
            format="wav",
            timestamp=time.time(),
            priority=5
        )
        
        # Put playback data
        success = self.queue_system.put_playback_data(playback_data)
        self.assertTrue(success)
        
        # Get playback data
        item = self.queue_system.get_next_item(QueueType.AUDIO_PLAYBACK.value, timeout=1.0)
        self.assertIsNotNone(item)
        self.assertEqual(item.item_type, "playback")
        self.assertEqual(item.data.format, "wav")
        self.assertEqual(item.data.sample_rate, 22050)
    
    def test_priority_queue_ordering(self):
        """Test that priority queues work correctly."""
        queue_name = "priority_test"
        self.queue_system.create_queue(queue_name, max_size=10, priority_enabled=True)
        
        # Add items with different priorities
        text_data_low = TextData("Low priority", 0.8, "en", time.time(), "test")
        text_data_high = TextData("High priority", 0.9, "en", time.time(), "test")
        text_data_medium = TextData("Medium priority", 0.85, "en", time.time(), "test")
        
        # Put in random order
        self.queue_system.put_text_data(text_data_low, queue_name, priority=1)
        self.queue_system.put_text_data(text_data_high, queue_name, priority=10)
        self.queue_system.put_text_data(text_data_medium, queue_name, priority=5)
        
        # Should get high priority first
        item1 = self.queue_system.get_next_item(queue_name, timeout=1.0)
        self.assertEqual(item1.data.text, "High priority")
        
        # Then medium priority
        item2 = self.queue_system.get_next_item(queue_name, timeout=1.0)
        self.assertEqual(item2.data.text, "Medium priority")
        
        # Finally low priority
        item3 = self.queue_system.get_next_item(queue_name, timeout=1.0)
        self.assertEqual(item3.data.text, "Low priority")
    
    def test_queue_overflow_drop_oldest(self):
        """Test queue overflow with drop oldest strategy."""
        queue_name = "overflow_test"
        self.queue_system.create_queue(
            queue_name, 
            max_size=2, 
            overflow_strategy=OverflowStrategy.DROP_OLDEST
        )
        
        # Fill the queue
        text1 = TextData("First", 0.8, "en", time.time(), "test")
        text2 = TextData("Second", 0.8, "en", time.time(), "test")
        text3 = TextData("Third", 0.8, "en", time.time(), "test")
        
        self.assertTrue(self.queue_system.put_text_data(text1, queue_name))
        self.assertTrue(self.queue_system.put_text_data(text2, queue_name))
        self.assertTrue(self.queue_system.put_text_data(text3, queue_name))  # Should drop first
        
        # Should have second and third
        item1 = self.queue_system.get_next_item(queue_name, timeout=1.0)
        item2 = self.queue_system.get_next_item(queue_name, timeout=1.0)
        
        # Order depends on whether it's a priority queue or not
        texts = {item1.data.text, item2.data.text}
        self.assertIn("Second", texts)
        self.assertIn("Third", texts)
        self.assertNotIn("First", texts)
    
    def test_queue_clear(self):
        """Test clearing a queue."""
        # Add some items
        for i in range(5):
            text_data = TextData(f"Text {i}", 0.8, "en", time.time(), "test")
            self.queue_system.put_text_data(text_data)
        
        # Check queue has items
        self.assertEqual(self.queue_system.get_queue_size(QueueType.TEXT_OUTPUT.value), 5)
        
        # Clear the queue
        cleared_count = self.queue_system.clear_queue(QueueType.TEXT_OUTPUT.value)
        self.assertEqual(cleared_count, 5)
        self.assertEqual(self.queue_system.get_queue_size(QueueType.TEXT_OUTPUT.value), 0)
        self.assertTrue(self.queue_system.is_queue_empty(QueueType.TEXT_OUTPUT.value))
    
    def test_queue_stats(self):
        """Test queue statistics tracking."""
        queue_name = QueueType.AUDIO_INPUT.value
        
        # Get initial stats
        stats = self.queue_system.get_queue_stats(queue_name)
        self.assertIsNotNone(stats)
        self.assertEqual(stats.name, queue_name)
        self.assertEqual(stats.size, 0)
        self.assertEqual(stats.total_items_processed, 0)
        
        # Add and remove an item
        audio_data = AudioData(
            audio_chunk=np.array([1, 2, 3]),
            timestamp=time.time(),
            sample_rate=16000,
            channels=1,
            source="test"
        )
        
        self.queue_system.put_audio_data(audio_data)
        item = self.queue_system.get_next_item(queue_name, timeout=1.0)
        
        # Check updated stats
        stats = self.queue_system.get_queue_stats(queue_name)
        self.assertEqual(stats.total_items_processed, 1)
    
    def test_thread_safety(self):
        """Test thread safety of queue operations."""
        queue_name = "thread_test"
        self.queue_system.create_queue(queue_name, max_size=100)
        
        results = []
        errors = []
        items_produced = 0
        
        def producer():
            """Producer thread function."""
            nonlocal items_produced
            try:
                for i in range(10):
                    text_data = TextData(f"Text {i}", 0.8, "en", time.time(), "producer")
                    success = self.queue_system.put_text_data(text_data, queue_name)
                    if success:
                        items_produced += 1
                    time.sleep(0.01)  # Small delay
            except Exception as e:
                errors.append(e)
        
        def consumer():
            """Consumer thread function."""
            try:
                consumed = 0
                while consumed < 10:
                    item = self.queue_system.get_next_item(queue_name, timeout=3.0)
                    if item:
                        results.append(item.data.text)
                        consumed += 1
                    else:
                        # If no item received, check if producer is done
                        if not producer_thread.is_alive() and self.queue_system.is_queue_empty(queue_name):
                            break
            except Exception as e:
                errors.append(e)
        
        # Start threads
        producer_thread = threading.Thread(target=producer)
        consumer_thread = threading.Thread(target=consumer)
        
        producer_thread.start()
        consumer_thread.start()
        
        # Wait for completion
        producer_thread.join(timeout=5.0)
        consumer_thread.join(timeout=5.0)
        
        # Check results
        self.assertEqual(len(errors), 0, f"Errors occurred: {errors}")
        self.assertEqual(items_produced, 10, f"Expected 10 items produced, got {items_produced}")
        self.assertEqual(len(results), items_produced, f"Expected {items_produced} items consumed, got {len(results)}")
        
        # All items should be present
        for i in range(items_produced):
            self.assertIn(f"Text {i}", results)


if __name__ == '__main__':
    unittest.main()