# CLI语音客户端 API文档

## 目录

1. [API概述](#api概述)
2. [核心模块API](#核心模块api)
3. [配置管理API](#配置管理api)
4. [音频处理API](#音频处理api)
5. [语音识别API](#语音识别api)
6. [连接管理API](#连接管理api)
7. [队列系统API](#队列系统api)
8. [错误处理API](#错误处理api)
9. [扩展接口](#扩展接口)
10. [使用示例](#使用示例)

## API概述

CLI语音客户端提供了完整的Python API，支持程序化集成和自定义扩展。所有API都遵循一致的设计原则：

- **类型安全**: 使用类型注解和数据类
- **异步支持**: 支持同步和异步操作
- **错误处理**: 统一的异常处理机制
- **可扩展性**: 插件化架构支持自定义实现

### 导入模块

```python
from cli_client import CLIVoiceClient
from cli_client.audio import AudioManager
from cli_client.vad import VADSystem
from cli_client.whisper import WhisperEngine
from cli_client.connection import ConnectionManager
from cli_client.display import DisplayManager
from cli_client.queue import QueueSystem
from cli_client.config import ConfigManager
from cli_client.utils import ErrorHandler
```

## 核心模块API

### CLIVoiceClient

主应用程序类，协调所有模块的工作。

```python
class CLIVoiceClient:
    def __init__(self, config_dir: str = "configs") -> None
    def initialize_components(self) -> bool
    async def start_application(self) -> None
    def shutdown(self) -> None
    def get_status(self) -> Dict[str, Any]
```

#### 方法详解

##### `__init__(config_dir: str = "configs")`

初始化CLI语音客户端。

**参数**:
- `config_dir`: 配置文件目录路径

**示例**:
```python
client = CLIVoiceClient(config_dir="./my_configs")
```

##### `initialize_components() -> bool`

初始化所有组件。

**返回值**:
- `bool`: 初始化是否成功

**异常**:
- `ComponentInitError`: 组件初始化失败
- `ConfigError`: 配置文件错误

**示例**:
```python
if client.initialize_components():
    print("组件初始化成功")
else:
    print("组件初始化失败")
```

##### `async start_application() -> None`

启动应用程序主循环。

**异常**:
- `RuntimeError`: 应用程序运行时错误

**示例**:
```python
import asyncio

async def main():
    client = CLIVoiceClient()
    if client.initialize_components():
        await client.start_application()

asyncio.run(main())
```

##### `shutdown() -> None`

优雅关闭应用程序。

**示例**:
```python
try:
    client.shutdown()
    print("应用程序已关闭")
except Exception as e:
    print(f"关闭时发生错误: {e}")
```

##### `get_status() -> Dict[str, Any]`

获取应用程序状态信息。

**返回值**:
```python
{
    "running": bool,
    "connected": bool,
    "audio_active": bool,
    "vad_active": bool,
    "whisper_active": bool,
    "uptime": float,
    "components": {
        "audio_manager": str,
        "vad_system": str,
        "whisper_engine": str,
        "connection_manager": str
    }
}
```

## 配置管理API

### ConfigManager

配置文件管理器，处理所有配置的加载、保存和验证。

```python
class ConfigManager:
    def __init__(self, config_dir: str) -> None
    def load_config(self, config_type: str) -> Dict[str, Any]
    def save_config(self, config_type: str, config_data: Dict[str, Any]) -> bool
    def validate_config(self, config_type: str, config_data: Dict[str, Any]) -> bool
    def get_audio_config(self) -> AudioConfig
    def get_vad_config(self) -> VADConfig
    def get_whisper_config(self) -> WhisperConfig
    def get_connection_config(self) -> ConnectionConfig
    def get_display_config(self) -> DisplayConfig
```

#### 配置数据类

```python
@dataclass
class AudioConfig:
    input_device: str
    output_device: str
    sample_rate: int
    channels: int
    chunk_size: int
    output_volume: float
    auto_resample: bool
    supported_sample_rates: List[int]

@dataclass
class VADConfig:
    threshold: float
    min_speech_duration: float
    min_silence_duration: float
    model_type: str
    enabled: bool
    aggressiveness: int
    frame_duration: int

@dataclass
class WhisperConfig:
    model_size: str
    language: str
    device: str
    fp16: bool
    enabled: bool
    beam_size: int
    temperature: float
    compression_ratio_threshold: float
    logprob_threshold: float
    no_speech_threshold: float

@dataclass
class ConnectionConfig:
    hostname: str
    port: int
    connection_mode: str
    timeout: int
    retry_attempts: int
    retry_delay: int
    ssl_enabled: bool
    ssl_verify: bool
    headers: Dict[str, str]
    auth_token: str

@dataclass
class DisplayConfig:
    show_audio_level: bool
    update_interval: float
    log_level: str
    color_enabled: bool
    max_display_lines: int
    timestamp_format: str
    theme: str
```

#### 使用示例

```python
# 加载配置
config_manager = ConfigManager("configs")
audio_config = config_manager.get_audio_config()

# 修改配置
audio_config.sample_rate = 44100
config_manager.save_config("audio", asdict(audio_config))

# 验证配置
is_valid = config_manager.validate_config("audio", asdict(audio_config))
```

## 音频处理API

### AudioManager

音频设备管理和音频流处理。

```python
class AudioManager:
    def __init__(self, config: AudioConfig) -> None
    def list_audio_devices(self) -> List[AudioDevice]
    def select_device(self, device_id: int) -> bool
    def start_recording(self) -> bool
    def stop_recording(self) -> bytes
    def play_audio_async(self, audio_data: bytes, sample_rate: int) -> None
    def get_audio_level(self) -> AudioLevel
    def set_level_callback(self, callback: Callable[[AudioLevel], None]) -> None
    def is_recording(self) -> bool
    def get_device_info(self, device_id: int) -> AudioDevice
```

#### 数据类

```python
@dataclass
class AudioDevice:
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    default_sample_rate: int
    is_default_input: bool
    is_default_output: bool

@dataclass
class AudioLevel:
    current_level: float  # 当前音量 (0.0-1.0)
    peak_level: float     # 峰值音量 (0.0-1.0)
    is_speaking: bool     # 是否在说话
    timestamp: float      # 时间戳
```

#### 使用示例

```python
# 初始化音频管理器
audio_config = AudioConfig(
    input_device="default",
    output_device="default",
    sample_rate=16000,
    channels=1,
    chunk_size=1024,
    output_volume=0.8,
    auto_resample=True,
    supported_sample_rates=[16000, 44100, 48000]
)

audio_manager = AudioManager(audio_config)

# 列出音频设备
devices = audio_manager.list_audio_devices()
for device in devices:
    print(f"{device.index}: {device.name}")

# 选择设备并开始录音
if audio_manager.select_device(1):
    audio_manager.start_recording()
    
    # 设置音量回调
    def on_audio_level(level: AudioLevel):
        print(f"音量: {level.current_level:.2f}")
    
    audio_manager.set_level_callback(on_audio_level)

# 播放音频
audio_data = b"..."  # 音频数据
audio_manager.play_audio_async(audio_data, 16000)
```

## 语音识别API

### VADSystem

语音活动检测系统。

```python
class VADSystem:
    def __init__(self, config: VADConfig) -> None
    def process_audio_chunk(self, audio_data: bytes, timestamp: float) -> Optional[SpeechSegment]
    def set_threshold(self, threshold: float) -> None
    def reset_state(self) -> None
    def is_speech_active(self) -> bool
    def get_statistics(self) -> VADStatistics
```

### WhisperEngine

Whisper语音识别引擎。

```python
class WhisperEngine:
    def __init__(self, config: WhisperConfig) -> None
    def transcribe(self, speech_segment: SpeechSegment) -> Optional[TranscriptionResult]
    def transcribe_async(self, speech_segment: SpeechSegment) -> Awaitable[Optional[TranscriptionResult]]
    def set_language(self, language: str) -> None
    def load_model(self, model_name: str) -> bool
    def get_model_info(self) -> ModelInfo
```

#### 数据类

```python
@dataclass
class SpeechSegment:
    audio_data: np.ndarray
    start_time: float
    end_time: float
    confidence: float
    sample_rate: int

@dataclass
class TranscriptionResult:
    text: str
    language: str
    confidence: float
    processing_time: float
    timestamp: float
    segments: List[Dict[str, Any]]

@dataclass
class VADStatistics:
    total_frames: int
    speech_frames: int
    silence_frames: int
    speech_ratio: float
    average_confidence: float

@dataclass
class ModelInfo:
    name: str
    size: str
    languages: List[str]
    sample_rate: int
    device: str
```

#### 使用示例

```python
# VAD处理
vad_config = VADConfig(
    threshold=0.5,
    min_speech_duration=0.3,
    min_silence_duration=0.5,
    model_type="silero",
    enabled=True,
    aggressiveness=2,
    frame_duration=30
)

vad_system = VADSystem(vad_config)

# 处理音频块
audio_chunk = b"..."  # 音频数据
speech_segment = vad_system.process_audio_chunk(audio_chunk, time.time())

if speech_segment:
    # Whisper识别
    whisper_config = WhisperConfig(
        model_size="base",
        language="zh",
        device="cpu",
        fp16=False,
        enabled=True,
        beam_size=5,
        temperature=0.0,
        compression_ratio_threshold=2.4,
        logprob_threshold=-1.0,
        no_speech_threshold=0.6
    )
    
    whisper_engine = WhisperEngine(whisper_config)
    result = whisper_engine.transcribe(speech_segment)
    
    if result:
        print(f"识别结果: {result.text}")
        print(f"置信度: {result.confidence}")
```

## 连接管理API

### ConnectionManager

服务器连接管理。

```python
class ConnectionManager:
    def __init__(self, config: ConnectionConfig) -> None
    async def connect(self) -> bool
    async def disconnect(self) -> None
    async def send_text(self, text: str) -> bool
    async def send_audio(self, audio_data: bytes) -> bool
    async def receive_response(self) -> Optional[ServerResponse]
    def get_connection_status(self) -> ConnectionStatus
    def set_response_callback(self, callback: Callable[[ServerResponse], None]) -> None
    def set_status_callback(self, callback: Callable[[ConnectionStatus], None]) -> None
```

#### 数据类

```python
@dataclass
class ServerResponse:
    text: str
    audio_data: Optional[bytes]
    sample_rate: int
    has_audio: bool
    tts_source: str
    timestamp: float
    metadata: Dict[str, Any]

@dataclass
class ConnectionStatus:
    status: str  # "disconnected", "connecting", "connected", "error"
    message: str
    timestamp: float
    server_info: Optional[Dict[str, Any]]
```

#### 使用示例

```python
# 连接管理
connection_config = ConnectionConfig(
    hostname="localhost",
    port=8080,
    connection_mode="websocket",
    timeout=30,
    retry_attempts=3,
    retry_delay=5,
    ssl_enabled=False,
    ssl_verify=True,
    headers={},
    auth_token=""
)

connection_manager = ConnectionManager(connection_config)

# 设置回调
def on_response(response: ServerResponse):
    print(f"收到回复: {response.text}")
    if response.has_audio:
        # 播放音频
        audio_manager.play_audio_async(response.audio_data, response.sample_rate)

connection_manager.set_response_callback(on_response)

# 连接和发送
async def main():
    if await connection_manager.connect():
        await connection_manager.send_text("你好")
        
        # 接收响应
        response = await connection_manager.receive_response()
        if response:
            print(f"响应: {response.text}")

asyncio.run(main())
```

## 队列系统API

### QueueSystem

多队列管理系统。

```python
class QueueSystem:
    def __init__(self) -> None
    def create_queue(self, name: str, max_size: int = 0) -> Queue
    def put_audio_data(self, data: AudioData) -> bool
    def put_text_data(self, data: TextData) -> bool
    def put_playback_data(self, data: PlaybackData) -> bool
    def get_next_item(self, queue_name: str, timeout: float = None) -> Optional[Any]
    def clear_queue(self, queue_name: str) -> None
    def get_queue_size(self, queue_name: str) -> int
    def get_queue_stats(self) -> Dict[str, QueueStats]
```

#### 数据类

```python
@dataclass
class AudioData:
    data: bytes
    timestamp: float
    sample_rate: int
    channels: int
    source: str

@dataclass
class TextData:
    text: str
    timestamp: float
    source: str
    metadata: Dict[str, Any]

@dataclass
class PlaybackData:
    audio_data: bytes
    sample_rate: int
    timestamp: float
    priority: int

@dataclass
class QueueStats:
    name: str
    size: int
    max_size: int
    total_items: int
    dropped_items: int
    average_wait_time: float
```

#### 使用示例

```python
# 队列系统
queue_system = QueueSystem()

# 创建队列
audio_queue = queue_system.create_queue("audio_input", max_size=100)
text_queue = queue_system.create_queue("text_output", max_size=50)

# 添加数据
audio_data = AudioData(
    data=b"...",
    timestamp=time.time(),
    sample_rate=16000,
    channels=1,
    source="microphone"
)
queue_system.put_audio_data(audio_data)

# 获取数据
next_item = queue_system.get_next_item("audio_input", timeout=1.0)
if next_item:
    print(f"处理音频数据: {len(next_item.data)} bytes")

# 查看队列统计
stats = queue_system.get_queue_stats()
for queue_name, stat in stats.items():
    print(f"{queue_name}: {stat.size}/{stat.max_size}")
```

## 错误处理API

### ErrorHandler

统一错误处理和恢复机制。

```python
class ErrorHandler:
    def __init__(self) -> None
    def handle_device_error(self, error: DeviceError) -> RecoveryAction
    def handle_connection_error(self, error: ConnectionError) -> RecoveryAction
    def handle_processing_error(self, error: ProcessingError) -> RecoveryAction
    def handle_config_error(self, error: ConfigError) -> RecoveryAction
    def register_error_callback(self, error_type: Type[Exception], callback: Callable) -> None
    def get_error_statistics(self) -> ErrorStatistics
```

#### 异常类

```python
class CLIVoiceClientError(Exception):
    """基础异常类"""
    pass

class DeviceError(CLIVoiceClientError):
    """音频设备相关错误"""
    pass

class ConnectionError(CLIVoiceClientError):
    """网络连接相关错误"""
    pass

class ProcessingError(CLIVoiceClientError):
    """处理过程相关错误"""
    pass

class ConfigError(CLIVoiceClientError):
    """配置相关错误"""
    pass

class VADError(ProcessingError):
    """VAD处理错误"""
    pass

class WhisperError(ProcessingError):
    """Whisper识别错误"""
    pass
```

#### 数据类

```python
@dataclass
class RecoveryAction:
    action_type: str  # "retry", "skip", "abort", "user_input"
    message: str
    retry_count: int
    delay: float
    parameters: Dict[str, Any]

@dataclass
class ErrorStatistics:
    total_errors: int
    error_types: Dict[str, int]
    recovery_success_rate: float
    average_recovery_time: float
```

#### 使用示例

```python
# 错误处理
error_handler = ErrorHandler()

# 注册错误回调
def on_device_error(error: DeviceError):
    print(f"设备错误: {error}")
    return RecoveryAction(
        action_type="retry",
        message="尝试重新初始化设备",
        retry_count=3,
        delay=1.0,
        parameters={}
    )

error_handler.register_error_callback(DeviceError, on_device_error)

# 处理错误
try:
    audio_manager.select_device(999)  # 无效设备
except DeviceError as e:
    recovery = error_handler.handle_device_error(e)
    if recovery.action_type == "retry":
        # 执行恢复操作
        pass
```

## 扩展接口

### 插件系统

CLI语音客户端支持插件扩展，可以自定义VAD、Whisper和连接实现。

#### VAD插件接口

```python
from abc import ABC, abstractmethod

class VADPlugin(ABC):
    @abstractmethod
    def initialize(self, config: VADConfig) -> bool:
        """初始化VAD插件"""
        pass
    
    @abstractmethod
    def process_audio(self, audio_data: bytes, timestamp: float) -> Optional[SpeechSegment]:
        """处理音频数据"""
        pass
    
    @abstractmethod
    def cleanup(self) -> None:
        """清理资源"""
        pass

# 自定义VAD实现
class CustomVAD(VADPlugin):
    def initialize(self, config: VADConfig) -> bool:
        # 自定义初始化逻辑
        return True
    
    def process_audio(self, audio_data: bytes, timestamp: float) -> Optional[SpeechSegment]:
        # 自定义VAD逻辑
        pass
    
    def cleanup(self) -> None:
        # 清理资源
        pass
```

#### Whisper插件接口

```python
class WhisperPlugin(ABC):
    @abstractmethod
    def initialize(self, config: WhisperConfig) -> bool:
        """初始化Whisper插件"""
        pass
    
    @abstractmethod
    def transcribe(self, speech_segment: SpeechSegment) -> Optional[TranscriptionResult]:
        """语音识别"""
        pass
    
    @abstractmethod
    def cleanup(self) -> None:
        """清理资源"""
        pass
```

#### 连接插件接口

```python
class ConnectionPlugin(ABC):
    @abstractmethod
    async def connect(self, config: ConnectionConfig) -> bool:
        """建立连接"""
        pass
    
    @abstractmethod
    async def send_message(self, message: str) -> bool:
        """发送消息"""
        pass
    
    @abstractmethod
    async def receive_message(self) -> Optional[ServerResponse]:
        """接收消息"""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """断开连接"""
        pass
```

### 插件注册

```python
from cli_client.plugins import PluginManager

# 注册插件
plugin_manager = PluginManager()
plugin_manager.register_vad_plugin("custom", CustomVAD)
plugin_manager.register_whisper_plugin("custom", CustomWhisper)
plugin_manager.register_connection_plugin("custom", CustomConnection)

# 使用插件
client = CLIVoiceClient()
client.set_plugin_manager(plugin_manager)
```

## 使用示例

### 完整应用示例

```python
import asyncio
from cli_client import CLIVoiceClient
from cli_client.config import ConfigManager
from cli_client.utils import setup_logging

async def main():
    # 设置日志
    setup_logging(level="INFO", log_dir="logs")
    
    # 初始化配置
    config_manager = ConfigManager("configs")
    
    # 创建客户端
    client = CLIVoiceClient()
    
    try:
        # 初始化组件
        if not client.initialize_components():
            print("组件初始化失败")
            return
        
        print("CLI语音客户端启动成功")
        
        # 启动应用
        await client.start_application()
        
    except KeyboardInterrupt:
        print("\n正在关闭应用...")
    except Exception as e:
        print(f"应用运行错误: {e}")
    finally:
        client.shutdown()
        print("应用已关闭")

if __name__ == "__main__":
    asyncio.run(main())
```

### 自定义集成示例

```python
from cli_client.audio import AudioManager
from cli_client.vad import VADSystem
from cli_client.whisper import WhisperEngine
from cli_client.config import AudioConfig, VADConfig, WhisperConfig

class CustomVoiceProcessor:
    def __init__(self):
        # 配置
        self.audio_config = AudioConfig(
            input_device="default",
            output_device="default",
            sample_rate=16000,
            channels=1,
            chunk_size=1024,
            output_volume=0.8,
            auto_resample=True,
            supported_sample_rates=[16000]
        )
        
        self.vad_config = VADConfig(
            threshold=0.5,
            min_speech_duration=0.3,
            min_silence_duration=0.5,
            model_type="silero",
            enabled=True,
            aggressiveness=2,
            frame_duration=30
        )
        
        self.whisper_config = WhisperConfig(
            model_size="base",
            language="zh",
            device="cpu",
            fp16=False,
            enabled=True,
            beam_size=5,
            temperature=0.0,
            compression_ratio_threshold=2.4,
            logprob_threshold=-1.0,
            no_speech_threshold=0.6
        )
        
        # 初始化组件
        self.audio_manager = AudioManager(self.audio_config)
        self.vad_system = VADSystem(self.vad_config)
        self.whisper_engine = WhisperEngine(self.whisper_config)
    
    def process_audio_stream(self):
        """处理音频流"""
        # 选择音频设备
        devices = self.audio_manager.list_audio_devices()
        if devices:
            self.audio_manager.select_device(devices[0].index)
        
        # 开始录音
        self.audio_manager.start_recording()
        
        try:
            while True:
                # 获取音频数据
                audio_data = self.audio_manager.get_audio_chunk()
                
                # VAD处理
                speech_segment = self.vad_system.process_audio_chunk(
                    audio_data, time.time()
                )
                
                if speech_segment:
                    # Whisper识别
                    result = self.whisper_engine.transcribe(speech_segment)
                    if result:
                        print(f"识别结果: {result.text}")
                        yield result.text
                
        except KeyboardInterrupt:
            pass
        finally:
            self.audio_manager.stop_recording()

# 使用自定义处理器
processor = CustomVoiceProcessor()
for text in processor.process_audio_stream():
    print(f"处理文本: {text}")
```

### 批处理示例

```python
from cli_client.whisper import WhisperEngine
from cli_client.config import WhisperConfig
import wave
import numpy as np

def batch_transcribe_files(file_paths: List[str]) -> List[str]:
    """批量转录音频文件"""
    
    # 配置Whisper
    config = WhisperConfig(
        model_size="medium",
        language="zh",
        device="cuda" if torch.cuda.is_available() else "cpu",
        fp16=True,
        enabled=True,
        beam_size=5,
        temperature=0.0,
        compression_ratio_threshold=2.4,
        logprob_threshold=-1.0,
        no_speech_threshold=0.6
    )
    
    whisper_engine = WhisperEngine(config)
    results = []
    
    for file_path in file_paths:
        try:
            # 读取音频文件
            with wave.open(file_path, 'rb') as wav_file:
                frames = wav_file.readframes(-1)
                sample_rate = wav_file.getframerate()
                audio_data = np.frombuffer(frames, dtype=np.int16)
            
            # 创建语音片段
            speech_segment = SpeechSegment(
                audio_data=audio_data,
                start_time=0.0,
                end_time=len(audio_data) / sample_rate,
                confidence=1.0,
                sample_rate=sample_rate
            )
            
            # 转录
            result = whisper_engine.transcribe(speech_segment)
            if result:
                results.append(result.text)
                print(f"{file_path}: {result.text}")
            else:
                results.append("")
                print(f"{file_path}: 转录失败")
                
        except Exception as e:
            print(f"{file_path}: 错误 - {e}")
            results.append("")
    
    return results

# 使用批处理
file_list = ["audio1.wav", "audio2.wav", "audio3.wav"]
transcriptions = batch_transcribe_files(file_list)
```

这个API文档提供了CLI语音客户端的完整编程接口，支持各种自定义集成和扩展需求。通过这些API，开发者可以构建自己的语音应用或集成到现有系统中。