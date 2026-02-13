# Queue System for CLI Voice Client

## Overview

The queue system provides a thread-safe multi-queue management system for handling different types of data in the CLI Voice Client. It supports independent queues for audio processing, text processing, and playback operations.

## Features

- **Thread-safe operations**: All queue operations are thread-safe using locks
- **Multiple queue types**: Predefined queues for different data types
- **Configurable overflow strategies**: Handle queue overflow with different strategies
- **Priority queuing**: Support for priority-based item ordering
- **Statistics monitoring**: Track queue performance and usage
- **Event callbacks**: Register callbacks for queue events
- **Pluggable design**: Easy to extend with new queue types and strategies

## Predefined Queues

The system automatically creates the following queues:

1. **audio_input_queue**: For VAD-processed audio input (max: 500 items)
2. **recognition_queue**: For Whisper speech recognition processing (max: 100 items, priority-enabled)
3. **text_output_queue**: For recognition results and text data (max: 200 items)
4. **server_response_queue**: For server response data (max: 100 items, priority-enabled)
5. **audio_playback_queue**: For independent audio playback (max: 50 items, priority-enabled)

## Basic Usage

### Initialize the Queue System

```python
from cli_client.queue import QueueSystem, AudioData, TextData, PlaybackData
import numpy as np
import time

# Create queue system
queue_system = QueueSystem()
```

### Working with Audio Data

```python
# Create audio data
audio_data = AudioData(
    audio_chunk=np.array([1, 2, 3, 4, 5]),
    timestamp=time.time(),
    sample_rate=16000,
    channels=1,
    source="microphone"
)

# Put audio data in queue
success = queue_system.put_audio_data(audio_data)

# Get audio data from queue
item = queue_system.get_next_item("audio_input_queue", timeout=1.0)
if item:
    print(f"Processed audio from: {item.data.source}")
```

### Working with Text Data

```python
# Create text data
text_data = TextData(
    text="Hello, world!",
    confidence=0.95,
    language="en",
    timestamp=time.time(),
    source="whisper"
)

# Put text data in queue
success = queue_system.put_text_data(text_data)

# Get text data from queue
item = queue_system.get_next_item("text_output_queue", timeout=1.0)
if item:
    print(f"Text: {item.data.text}")
```

### Working with Playback Data

```python
# Create playback data
playback_data = PlaybackData(
    audio_data=b"audio_bytes_here",
    sample_rate=22050,
    channels=2,
    format="wav",
    timestamp=time.time(),
    priority=5  # Higher priority
)

# Put playback data in queue
success = queue_system.put_playback_data(playback_data)

# Get playback data from queue
item = queue_system.get_next_item("audio_playback_queue", timeout=1.0)
if item:
    print(f"Playing: {item.data.format} @ {item.data.sample_rate}Hz")
```

## Advanced Features

### Creating Custom Queues

```python
from cli_client.queue import OverflowStrategy

# Create a custom queue
custom_queue = queue_system.create_queue(
    name="custom_queue",
    max_size=100,
    overflow_strategy=OverflowStrategy.DROP_OLDEST,
    priority_enabled=True
)
```

### Monitoring Queue Statistics

```python
# Get statistics for a specific queue
stats = queue_system.get_queue_stats("audio_input_queue")
print(f"Queue size: {stats.size}")
print(f"Items processed: {stats.total_items_processed}")
print(f"Items dropped: {stats.total_items_dropped}")

# Get statistics for all queues
all_stats = queue_system.get_all_queue_stats()
for queue_name, stats in all_stats.items():
    print(f"{queue_name}: {stats.size} items")
```

### Registering Event Callbacks

```python
def audio_callback(event_type, data):
    if event_type == "item_added":
        print(f"New audio data: {data.data.source}")
    elif event_type == "item_removed":
        print(f"Audio processed: {data.data.source}")

# Register callback
queue_system.register_callback("audio_input_queue", audio_callback)
```

## Overflow Strategies

The queue system supports different strategies for handling queue overflow:

- **DROP_OLDEST**: Remove the oldest item when queue is full
- **DROP_NEWEST**: Drop the new item when queue is full
- **BLOCK**: Block until space is available (with timeout)
- **RAISE_EXCEPTION**: Raise an exception when queue is full

## Thread Safety

All queue operations are thread-safe and can be used safely from multiple threads:

```python
import threading

def producer():
    for i in range(10):
        audio_data = AudioData(...)
        queue_system.put_audio_data(audio_data)

def consumer():
    while True:
        item = queue_system.get_next_item("audio_input_queue", timeout=1.0)
        if item:
            # Process item
            pass

# Start threads
producer_thread = threading.Thread(target=producer)
consumer_thread = threading.Thread(target=consumer)

producer_thread.start()
consumer_thread.start()
```

## Cleanup

Always shutdown the queue system when done:

```python
queue_system.shutdown()
```

## Example Application

See `example_usage.py` for a complete example demonstrating how to use the queue system in a multi-threaded application similar to the CLI Voice Client.