"""
Example usage of the queue system for CLI Voice Client.

This module demonstrates how to use the queue system in a real application
scenario with multiple threads processing different types of data.
"""

import threading
import time
import numpy as np
from typing import Optional

from .system import QueueSystem, QueueType
from .models import AudioData, TextData, PlaybackData


class QueueSystemExample:
    """Example demonstrating queue system usage."""
    
    def __init__(self):
        """Initialize the example with a queue system."""
        self.queue_system = QueueSystem()
        self.running = False
        
        # Register callbacks for monitoring
        self.queue_system.register_callback(
            QueueType.AUDIO_INPUT.value, 
            self._audio_callback
        )
        self.queue_system.register_callback(
            QueueType.TEXT_OUTPUT.value, 
            self._text_callback
        )
    
    def _audio_callback(self, event_type: str, data):
        """Callback for audio queue events."""
        if event_type == "item_added":
            print(f"[AUDIO] New audio data added: {data.data.source}")
        elif event_type == "item_removed":
            print(f"[AUDIO] Audio data processed: {data.data.source}")
    
    def _text_callback(self, event_type: str, data):
        """Callback for text queue events."""
        if event_type == "item_added":
            print(f"[TEXT] New text added: {data.data.text[:30]}...")
        elif event_type == "item_removed":
            print(f"[TEXT] Text processed: {data.data.text[:30]}...")
    
    def audio_producer(self):
        """Simulate audio input producer (like VAD system)."""
        print("Starting audio producer...")
        counter = 0
        
        while self.running:
            # Simulate audio chunk
            audio_data = AudioData(
                audio_chunk=np.random.rand(1024),
                timestamp=time.time(),
                sample_rate=16000,
                channels=1,
                source=f"microphone_{counter}"
            )
            
            success = self.queue_system.put_audio_data(audio_data)
            if not success:
                print("[AUDIO PRODUCER] Failed to queue audio data")
            
            counter += 1
            time.sleep(0.1)  # 100ms intervals
        
        print("Audio producer stopped")
    
    def audio_processor(self):
        """Simulate audio processing (like Whisper recognition)."""
        print("Starting audio processor...")
        
        while self.running:
            # Get audio data from input queue
            item = self.queue_system.get_next_item(
                QueueType.AUDIO_INPUT.value, 
                timeout=1.0
            )
            
            if item:
                # Simulate processing time
                time.sleep(0.2)
                
                # Create recognition result
                text_data = TextData(
                    text=f"Recognized text from {item.data.source}",
                    confidence=0.95,
                    language="en",
                    timestamp=time.time(),
                    source="whisper_engine"
                )
                
                # Put result in text queue
                self.queue_system.put_text_data(text_data)
        
        print("Audio processor stopped")
    
    def text_processor(self):
        """Simulate text processing (like server communication)."""
        print("Starting text processor...")
        
        while self.running:
            # Get text data
            item = self.queue_system.get_next_item(
                QueueType.TEXT_OUTPUT.value,
                timeout=1.0
            )
            
            if item:
                # Simulate server response
                time.sleep(0.3)
                
                # Create playback data for response
                playback_data = PlaybackData(
                    audio_data=b"fake_tts_audio_data",
                    sample_rate=22050,
                    channels=1,
                    format="wav",
                    timestamp=time.time(),
                    priority=5
                )
                
                # Queue for playback
                self.queue_system.put_playback_data(playback_data)
        
        print("Text processor stopped")
    
    def audio_player(self):
        """Simulate audio playback (independent from other processing)."""
        print("Starting audio player...")
        
        while self.running:
            # Get playback data
            item = self.queue_system.get_next_item(
                QueueType.AUDIO_PLAYBACK.value,
                timeout=1.0
            )
            
            if item:
                print(f"[PLAYER] Playing audio: {item.data.format} "
                      f"@ {item.data.sample_rate}Hz")
                # Simulate playback time
                time.sleep(0.5)
        
        print("Audio player stopped")
    
    def monitor_queues(self):
        """Monitor queue statistics."""
        print("Starting queue monitor...")
        
        while self.running:
            stats = self.queue_system.get_all_queue_stats()
            
            print("\n=== Queue Statistics ===")
            for queue_name, queue_stats in stats.items():
                if queue_stats:
                    print(f"{queue_name}: "
                          f"size={queue_stats.size}, "
                          f"processed={queue_stats.total_items_processed}, "
                          f"dropped={queue_stats.total_items_dropped}")
            
            time.sleep(2.0)  # Update every 2 seconds
        
        print("Queue monitor stopped")
    
    def run_example(self, duration: float = 10.0):
        """
        Run the example for a specified duration.
        
        Args:
            duration: How long to run the example (seconds)
        """
        print(f"Starting queue system example for {duration} seconds...")
        
        self.running = True
        
        # Start all threads
        threads = [
            threading.Thread(target=self.audio_producer, name="AudioProducer"),
            threading.Thread(target=self.audio_processor, name="AudioProcessor"),
            threading.Thread(target=self.text_processor, name="TextProcessor"),
            threading.Thread(target=self.audio_player, name="AudioPlayer"),
            threading.Thread(target=self.monitor_queues, name="QueueMonitor")
        ]
        
        for thread in threads:
            thread.start()
        
        # Run for specified duration
        time.sleep(duration)
        
        # Stop all threads
        print("\nStopping example...")
        self.running = False
        
        # Wait for threads to finish
        for thread in threads:
            thread.join(timeout=2.0)
        
        # Final statistics
        print("\n=== Final Statistics ===")
        stats = self.queue_system.get_all_queue_stats()
        for queue_name, queue_stats in stats.items():
            if queue_stats:
                print(f"{queue_name}: "
                      f"processed={queue_stats.total_items_processed}, "
                      f"dropped={queue_stats.total_items_dropped}")
        
        # Shutdown queue system
        self.queue_system.shutdown()
        print("Example completed!")


def main():
    """Run the queue system example."""
    example = QueueSystemExample()
    example.run_example(duration=5.0)


if __name__ == "__main__":
    main()