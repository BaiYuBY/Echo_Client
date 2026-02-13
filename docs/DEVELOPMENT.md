# CLI语音客户端开发指南

## 目录

1. [开发环境设置](#开发环境设置)
2. [项目架构](#项目架构)
3. [代码规范](#代码规范)
4. [测试指南](#测试指南)
5. [调试技巧](#调试技巧)
6. [性能优化](#性能优化)
7. [插件开发](#插件开发)
8. [贡献指南](#贡献指南)
9. [发布流程](#发布流程)

## 开发环境设置

### 1. 克隆项目

```bash
git clone https://github.com/example/cli-voice-client.git
cd cli-voice-client
```

### 2. 创建开发环境

```bash
# 创建虚拟环境
python -m venv venv-dev

# 激活虚拟环境
# Windows
venv-dev\Scripts\activate
# macOS/Linux
source venv-dev/bin/activate

# 安装开发依赖
pip install -r requirements-dev.txt
```

### 3. 开发依赖说明

```txt
# requirements-dev.txt
# 基础依赖
-r requirements.txt

# 开发工具
black==23.3.0              # 代码格式化
isort==5.12.0              # 导入排序
flake8==6.0.0              # 代码检查
mypy==1.3.0                # 类型检查
pre-commit==3.3.2          # Git钩子

# 测试工具
pytest==7.3.1             # 测试框架
pytest-cov==4.1.0         # 覆盖率测试
pytest-asyncio==0.21.0    # 异步测试
hypothesis==6.75.5        # 属性测试
pytest-mock==3.10.0       # Mock测试

# 文档工具
sphinx==7.0.1             # 文档生成
sphinx-rtd-theme==1.2.2   # 文档主题
myst-parser==2.0.0        # Markdown支持

# 性能分析
memory-profiler==0.60.0   # 内存分析
line-profiler==4.0.2      # 行级性能分析
py-spy==0.3.14            # 性能监控

# 构建工具
build==0.10.0             # 构建工具
twine==4.0.2              # 发布工具
```

### 4. 预提交钩子设置

```bash
# 安装预提交钩子
pre-commit install

# 手动运行检查
pre-commit run --all-files
```

预提交配置文件 `.pre-commit-config.yaml`:
```yaml
repos:
  - repo: https://github.com/psf/black
    rev: 23.3.0
    hooks:
      - id: black
        language_version: python3.8

  - repo: https://github.com/pycqa/isort
    rev: 5.12.0
    hooks:
      - id: isort
        args: ["--profile", "black"]

  - repo: https://github.com/pycqa/flake8
    rev: 6.0.0
    hooks:
      - id: flake8
        args: [--max-line-length=88, --extend-ignore=E203]

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.3.0
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
```

### 5. IDE配置

#### VS Code配置 (`.vscode/settings.json`)

```json
{
    "python.defaultInterpreterPath": "./venv-dev/bin/python",
    "python.formatting.provider": "black",
    "python.linting.enabled": true,
    "python.linting.flake8Enabled": true,
    "python.linting.mypyEnabled": true,
    "python.testing.pytestEnabled": true,
    "python.testing.pytestArgs": ["tests"],
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
        "source.organizeImports": true
    }
}
```

#### PyCharm配置

1. 设置Python解释器为 `venv-dev/bin/python`
2. 启用Black格式化器
3. 配置Flake8和MyPy检查器
4. 设置pytest为默认测试运行器

## 项目架构

### 目录结构

```
cli_client/
├── cli_client/                 # 主程序包
│   ├── __init__.py            # 包初始化
│   ├── main.py                # 程序入口
│   ├── audio/                 # 音频处理模块
│   │   ├── __init__.py
│   │   ├── manager.py         # 音频管理器
│   │   └── test_audio_manager.py
│   ├── vad/                   # VAD模块
│   │   ├── __init__.py
│   │   ├── system.py          # VAD系统
│   │   └── test_vad_system.py
│   ├── whisper/               # Whisper模块
│   │   ├── __init__.py
│   │   ├── engine.py          # Whisper引擎
│   │   └── test_whisper_engine.py
│   ├── connection/            # 连接模块
│   │   ├── __init__.py
│   │   ├── manager.py         # 连接管理器
│   │   └── test_connection_manager.py
│   ├── display/               # 显示模块
│   │   ├── __init__.py
│   │   ├── manager.py         # 显示管理器
│   │   └── test_display_manager.py
│   ├── queue/                 # 队列模块
│   │   ├── __init__.py
│   │   ├── system.py          # 队列系统
│   │   └── test_queue_system.py
│   ├── config/                # 配置模块
│   │   ├── __init__.py
│   │   ├── manager.py         # 配置管理器
│   │   ├── models.py          # 配置数据模型
│   │   └── test_config_manager.py
│   └── utils/                 # 工具模块
│       ├── __init__.py
│       ├── error_handler.py   # 错误处理
│       ├── logging.py         # 日志工具
│       └── test_utils.py
├── tests/                     # 测试目录
│   ├── __init__.py
│   ├── conftest.py           # pytest配置
│   ├── unit/                 # 单元测试
│   ├── integration/          # 集成测试
│   └── property/             # 属性测试
├── docs/                     # 文档目录
├── configs/                  # 配置文件
├── logs/                     # 日志文件
├── scripts/                  # 脚本工具
├── requirements.txt          # 生产依赖
├── requirements-dev.txt      # 开发依赖
├── setup.py                  # 安装脚本
├── pyproject.toml           # 项目配置
└── README.md                # 项目说明
```

### 模块依赖关系

```mermaid
graph TB
    Main[main.py] --> Audio[audio/]
    Main --> VAD[vad/]
    Main --> Whisper[whisper/]
    Main --> Connection[connection/]
    Main --> Display[display/]
    Main --> Queue[queue/]
    Main --> Config[config/]
    
    Audio --> Utils[utils/]
    VAD --> Utils
    Whisper --> Utils
    Connection --> Utils
    Display --> Utils
    Queue --> Utils
    Config --> Utils
    
    Audio --> Config
    VAD --> Config
    Whisper --> Config
    Connection --> Config
    Display --> Config
```

### 设计模式

#### 1. 单例模式 (Singleton)

配置管理器使用单例模式确保全局唯一：

```python
class ConfigManager:
    _instance = None
    _initialized = False
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, config_dir: str = "configs"):
        if not self._initialized:
            self.config_dir = config_dir
            self._configs = {}
            self._initialized = True
```

#### 2. 观察者模式 (Observer)

事件通知系统：

```python
class EventManager:
    def __init__(self):
        self._observers = defaultdict(list)
    
    def subscribe(self, event_type: str, callback: Callable):
        self._observers[event_type].append(callback)
    
    def notify(self, event_type: str, data: Any):
        for callback in self._observers[event_type]:
            callback(data)

# 使用示例
event_manager = EventManager()
event_manager.subscribe("audio_level", display_manager.update_audio_level)
event_manager.notify("audio_level", AudioLevel(0.8, 0.9, True, time.time()))
```

#### 3. 策略模式 (Strategy)

VAD算法可插拔：

```python
class VADStrategy(ABC):
    @abstractmethod
    def detect_speech(self, audio_data: bytes) -> bool:
        pass

class SileroVAD(VADStrategy):
    def detect_speech(self, audio_data: bytes) -> bool:
        # Silero VAD实现
        pass

class WebRTCVAD(VADStrategy):
    def detect_speech(self, audio_data: bytes) -> bool:
        # WebRTC VAD实现
        pass

class VADSystem:
    def __init__(self, strategy: VADStrategy):
        self.strategy = strategy
    
    def set_strategy(self, strategy: VADStrategy):
        self.strategy = strategy
```

#### 4. 工厂模式 (Factory)

组件创建工厂：

```python
class ComponentFactory:
    @staticmethod
    def create_vad_system(config: VADConfig) -> VADSystem:
        if config.model_type == "silero":
            return SileroVAD(config)
        elif config.model_type == "webrtc":
            return WebRTCVAD(config)
        else:
            raise ValueError(f"Unknown VAD type: {config.model_type}")
    
    @staticmethod
    def create_whisper_engine(config: WhisperConfig) -> WhisperEngine:
        return WhisperEngine(config)
```

## 代码规范

### 1. 命名规范

- **类名**: PascalCase (如 `AudioManager`)
- **函数名**: snake_case (如 `get_audio_level`)
- **变量名**: snake_case (如 `sample_rate`)
- **常量名**: UPPER_SNAKE_CASE (如 `DEFAULT_SAMPLE_RATE`)
- **私有成员**: 前缀下划线 (如 `_internal_method`)

### 2. 类型注解

所有公共API必须包含类型注解：

```python
from typing import List, Optional, Dict, Any, Callable, Union
from dataclasses import dataclass

@dataclass
class AudioConfig:
    sample_rate: int
    channels: int
    chunk_size: int

class AudioManager:
    def __init__(self, config: AudioConfig) -> None:
        self.config = config
    
    def list_devices(self) -> List[AudioDevice]:
        """列出所有音频设备"""
        pass
    
    def select_device(self, device_id: int) -> bool:
        """选择音频设备"""
        pass
    
    def get_audio_level(self) -> Optional[AudioLevel]:
        """获取当前音频级别"""
        pass
```

### 3. 文档字符串

使用Google风格的文档字符串：

```python
def transcribe_audio(
    self, 
    audio_data: bytes, 
    language: str = "zh"
) -> Optional[TranscriptionResult]:
    """转录音频数据为文本。
    
    Args:
        audio_data: 音频数据字节
        language: 识别语言代码，默认为中文
        
    Returns:
        转录结果，如果失败返回None
        
    Raises:
        WhisperError: 当Whisper引擎出错时
        ValueError: 当音频数据无效时
        
    Example:
        >>> engine = WhisperEngine(config)
        >>> result = engine.transcribe_audio(audio_bytes)
        >>> if result:
        ...     print(result.text)
    """
    pass
```

### 4. 错误处理

使用自定义异常类：

```python
class CLIVoiceClientError(Exception):
    """基础异常类"""
    pass

class AudioError(CLIVoiceClientError):
    """音频相关错误"""
    pass

class ConfigError(CLIVoiceClientError):
    """配置相关错误"""
    pass

# 使用示例
def select_device(self, device_id: int) -> bool:
    try:
        # 设备选择逻辑
        pass
    except Exception as e:
        raise AudioError(f"设备选择失败: {e}") from e
```

### 5. 日志记录

使用结构化日志：

```python
import logging
from cli_client.utils.logging import get_logger

logger = get_logger(__name__)

class AudioManager:
    def select_device(self, device_id: int) -> bool:
        logger.info(
            "选择音频设备",
            extra={
                "device_id": device_id,
                "component": "audio_manager"
            }
        )
        
        try:
            # 设备选择逻辑
            logger.debug(
                "设备选择成功",
                extra={
                    "device_id": device_id,
                    "device_name": device.name
                }
            )
            return True
        except Exception as e:
            logger.error(
                "设备选择失败",
                extra={
                    "device_id": device_id,
                    "error": str(e)
                },
                exc_info=True
            )
            return False
```

## 测试指南

### 1. 测试结构

```
tests/
├── conftest.py              # pytest配置和fixtures
├── unit/                    # 单元测试
│   ├── test_audio_manager.py
│   ├── test_vad_system.py
│   └── test_whisper_engine.py
├── integration/             # 集成测试
│   ├── test_audio_pipeline.py
│   └── test_end_to_end.py
└── property/                # 属性测试
    ├── test_audio_properties.py
    └── test_vad_properties.py
```

### 2. Fixtures配置

```python
# conftest.py
import pytest
from cli_client.config import AudioConfig, VADConfig
from cli_client.audio import AudioManager
from cli_client.vad import VADSystem

@pytest.fixture
def audio_config():
    return AudioConfig(
        input_device="default",
        output_device="default",
        sample_rate=16000,
        channels=1,
        chunk_size=1024,
        output_volume=0.8,
        auto_resample=True,
        supported_sample_rates=[16000]
    )

@pytest.fixture
def vad_config():
    return VADConfig(
        threshold=0.5,
        min_speech_duration=0.3,
        min_silence_duration=0.5,
        model_type="silero",
        enabled=True,
        aggressiveness=2,
        frame_duration=30
    )

@pytest.fixture
def audio_manager(audio_config):
    return AudioManager(audio_config)

@pytest.fixture
def mock_audio_data():
    """生成模拟音频数据"""
    import numpy as np
    duration = 1.0  # 1秒
    sample_rate = 16000
    frequency = 440  # A4音符
    
    t = np.linspace(0, duration, int(sample_rate * duration))
    audio = np.sin(2 * np.pi * frequency * t)
    return (audio * 32767).astype(np.int16).tobytes()
```

### 3. 单元测试示例

```python
# tests/unit/test_audio_manager.py
import pytest
from unittest.mock import Mock, patch
from cli_client.audio import AudioManager
from cli_client.utils.exceptions import AudioError

class TestAudioManager:
    def test_initialization(self, audio_config):
        """测试音频管理器初始化"""
        manager = AudioManager(audio_config)
        assert manager.config == audio_config
        assert not manager.is_recording()
    
    def test_list_devices(self, audio_manager):
        """测试设备列表功能"""
        with patch('pyaudio.PyAudio') as mock_pyaudio:
            mock_instance = Mock()
            mock_pyaudio.return_value = mock_instance
            mock_instance.get_device_count.return_value = 2
            mock_instance.get_device_info_by_index.side_effect = [
                {
                    'name': 'Device 1',
                    'maxInputChannels': 2,
                    'defaultSampleRate': 44100
                },
                {
                    'name': 'Device 2', 
                    'maxInputChannels': 1,
                    'defaultSampleRate': 16000
                }
            ]
            
            devices = audio_manager.list_audio_devices()
            assert len(devices) == 2
            assert devices[0].name == 'Device 1'
            assert devices[1].name == 'Device 2'
    
    def test_select_invalid_device(self, audio_manager):
        """测试选择无效设备"""
        with pytest.raises(AudioError):
            audio_manager.select_device(999)
    
    @pytest.mark.asyncio
    async def test_async_audio_playback(self, audio_manager, mock_audio_data):
        """测试异步音频播放"""
        with patch.object(audio_manager, '_play_audio_thread') as mock_play:
            await audio_manager.play_audio_async(mock_audio_data, 16000)
            mock_play.assert_called_once()
```

### 4. 属性测试示例

```python
# tests/property/test_audio_properties.py
from hypothesis import given, strategies as st
import pytest
from cli_client.audio import AudioManager
from cli_client.config import AudioConfig

class TestAudioProperties:
    @given(
        sample_rate=st.integers(min_value=8000, max_value=48000),
        channels=st.integers(min_value=1, max_value=2),
        chunk_size=st.integers(min_value=256, max_value=4096)
    )
    def test_config_validation_property(self, sample_rate, channels, chunk_size):
        """属性测试: 配置验证一致性
        
        Feature: cli-voice-client, Property 12: 配置文件加载一致性
        """
        config = AudioConfig(
            input_device="default",
            output_device="default",
            sample_rate=sample_rate,
            channels=channels,
            chunk_size=chunk_size,
            output_volume=0.8,
            auto_resample=True,
            supported_sample_rates=[sample_rate]
        )
        
        # 配置应该总是有效的
        manager = AudioManager(config)
        assert manager.config.sample_rate == sample_rate
        assert manager.config.channels == channels
        assert manager.config.chunk_size == chunk_size
    
    @given(
        audio_data=st.binary(min_size=1024, max_size=8192),
        volume=st.floats(min_value=0.0, max_value=1.0)
    )
    def test_audio_level_calculation_property(self, audio_manager, audio_data, volume):
        """属性测试: 音量计算一致性
        
        Feature: cli-voice-client, Property 6: 音量显示一致性
        """
        # 音量计算应该总是返回0-1之间的值
        level = audio_manager._calculate_audio_level(audio_data)
        assert 0.0 <= level.current_level <= 1.0
        assert 0.0 <= level.peak_level <= 1.0
        assert level.peak_level >= level.current_level
```

### 5. 集成测试示例

```python
# tests/integration/test_audio_pipeline.py
import pytest
import asyncio
from cli_client.audio import AudioManager
from cli_client.vad import VADSystem
from cli_client.whisper import WhisperEngine

class TestAudioPipeline:
    @pytest.mark.integration
    async def test_complete_audio_pipeline(
        self, 
        audio_manager, 
        vad_system, 
        whisper_engine,
        mock_audio_data
    ):
        """测试完整的音频处理流水线"""
        
        # 1. 音频输入
        audio_manager.start_recording()
        
        # 2. VAD处理
        speech_segment = vad_system.process_audio_chunk(
            mock_audio_data, 
            time.time()
        )
        
        assert speech_segment is not None
        
        # 3. Whisper识别
        result = whisper_engine.transcribe(speech_segment)
        
        # 4. 验证结果
        assert result is not None
        assert isinstance(result.text, str)
        assert result.confidence > 0.0
        
        # 5. 清理
        audio_manager.stop_recording()
```

### 6. 运行测试

```bash
# 运行所有测试
pytest

# 运行特定测试文件
pytest tests/unit/test_audio_manager.py

# 运行属性测试
pytest tests/property/ -v

# 运行集成测试
pytest tests/integration/ -m integration

# 生成覆盖率报告
pytest --cov=cli_client --cov-report=html

# 运行性能测试
pytest tests/performance/ --benchmark-only
```

## 调试技巧

### 1. 日志调试

```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 或使用配置文件
python -m cli_client.main --log-level DEBUG
```

### 2. 断点调试

```python
# 使用pdb
import pdb; pdb.set_trace()

# 使用ipdb (更好的界面)
import ipdb; ipdb.set_trace()

# 使用IDE断点
# VS Code: F9设置断点，F5开始调试
# PyCharm: 点击行号设置断点，Shift+F9开始调试
```

### 3. 性能分析

```python
# 使用cProfile
python -m cProfile -o profile.stats -m cli_client.main

# 分析结果
python -c "
import pstats
p = pstats.Stats('profile.stats')
p.sort_stats('cumulative').print_stats(20)
"

# 使用line_profiler
@profile
def slow_function():
    # 需要分析的函数
    pass

kernprof -l -v script.py
```

### 4. 内存分析

```python
# 使用memory_profiler
@profile
def memory_intensive_function():
    # 需要分析内存的函数
    pass

python -m memory_profiler script.py

# 使用tracemalloc
import tracemalloc
tracemalloc.start()

# 你的代码

current, peak = tracemalloc.get_traced_memory()
print(f"Current memory usage: {current / 1024 / 1024:.1f} MB")
print(f"Peak memory usage: {peak / 1024 / 1024:.1f} MB")
tracemalloc.stop()
```

### 5. 网络调试

```bash
# 使用tcpdump监控网络流量
sudo tcpdump -i any port 8080

# 使用Wireshark分析WebSocket流量
# 过滤器: websocket

# 测试WebSocket连接
wscat -c ws://localhost:8080
```

## 性能优化

### 1. 音频处理优化

```python
# 使用NumPy加速音频处理
import numpy as np

class OptimizedAudioManager:
    def process_audio_chunk(self, audio_data: bytes) -> np.ndarray:
        # 转换为NumPy数组进行快速处理
        audio_array = np.frombuffer(audio_data, dtype=np.int16)
        
        # 向量化操作比循环快得多
        normalized = audio_array.astype(np.float32) / 32768.0
        
        # 使用NumPy内置函数
        rms = np.sqrt(np.mean(normalized ** 2))
        
        return normalized
```

### 2. 内存优化

```python
# 使用生成器减少内存占用
def audio_stream_generator(self):
    """生成器模式处理音频流"""
    while self.is_recording:
        chunk = self.get_audio_chunk()
        yield chunk
        # 处理完立即释放内存

# 使用对象池
class AudioBufferPool:
    def __init__(self, buffer_size: int, pool_size: int = 10):
        self.buffer_size = buffer_size
        self.pool = [bytearray(buffer_size) for _ in range(pool_size)]
        self.available = list(range(pool_size))
    
    def get_buffer(self) -> bytearray:
        if self.available:
            return self.pool[self.available.pop()]
        return bytearray(self.buffer_size)
    
    def return_buffer(self, buffer: bytearray):
        if len(self.available) < len(self.pool):
            buffer[:] = b'\x00' * len(buffer)  # 清零
            self.available.append(self.pool.index(buffer))
```

### 3. 并发优化

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

class AsyncAudioProcessor:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def process_audio_async(self, audio_data: bytes):
        """异步音频处理"""
        loop = asyncio.get_event_loop()
        
        # CPU密集型任务在线程池中执行
        result = await loop.run_in_executor(
            self.executor,
            self._cpu_intensive_processing,
            audio_data
        )
        
        return result
    
    def _cpu_intensive_processing(self, audio_data: bytes):
        # 实际的CPU密集型处理
        pass
```

### 4. 缓存优化

```python
from functools import lru_cache
import hashlib

class CachedWhisperEngine:
    def __init__(self):
        self.cache = {}
    
    def transcribe_with_cache(self, audio_data: bytes) -> str:
        # 计算音频数据哈希
        audio_hash = hashlib.md5(audio_data).hexdigest()
        
        if audio_hash in self.cache:
            return self.cache[audio_hash]
        
        # 实际转录
        result = self._transcribe(audio_data)
        
        # 缓存结果
        self.cache[audio_hash] = result
        return result
    
    @lru_cache(maxsize=128)
    def get_model_config(self, model_name: str):
        """缓存模型配置"""
        return self._load_model_config(model_name)
```

## 插件开发

### 1. VAD插件示例

```python
# plugins/custom_vad.py
from cli_client.vad import VADPlugin, SpeechSegment
from cli_client.config import VADConfig
import numpy as np

class EnergyBasedVAD(VADPlugin):
    """基于能量的简单VAD实现"""
    
    def __init__(self):
        self.threshold = 0.01
        self.frame_size = 1024
        
    def initialize(self, config: VADConfig) -> bool:
        self.threshold = config.threshold
        return True
    
    def process_audio(self, audio_data: bytes, timestamp: float) -> Optional[SpeechSegment]:
        # 转换为numpy数组
        audio_array = np.frombuffer(audio_data, dtype=np.int16)
        normalized = audio_array.astype(np.float32) / 32768.0
        
        # 计算能量
        energy = np.mean(normalized ** 2)
        
        if energy > self.threshold:
            return SpeechSegment(
                audio_data=normalized,
                start_time=timestamp,
                end_time=timestamp + len(audio_array) / 16000,
                confidence=min(energy / self.threshold, 1.0),
                sample_rate=16000
            )
        
        return None
    
    def cleanup(self) -> None:
        pass

# 注册插件
from cli_client.plugins import register_vad_plugin
register_vad_plugin("energy_based", EnergyBasedVAD)
```

### 2. 连接插件示例

```python
# plugins/mqtt_connection.py
from cli_client.connection import ConnectionPlugin, ServerResponse
from cli_client.config import ConnectionConfig
import paho.mqtt.client as mqtt
import json

class MQTTConnection(ConnectionPlugin):
    """MQTT连接插件"""
    
    def __init__(self):
        self.client = None
        self.connected = False
        self.response_callback = None
    
    async def connect(self, config: ConnectionConfig) -> bool:
        self.client = mqtt.Client()
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        
        try:
            self.client.connect(config.hostname, config.port, 60)
            self.client.loop_start()
            return True
        except Exception as e:
            print(f"MQTT连接失败: {e}")
            return False
    
    async def send_message(self, message: str) -> bool:
        if self.client and self.connected:
            self.client.publish("voice/input", message)
            return True
        return False
    
    async def receive_message(self) -> Optional[ServerResponse]:
        # MQTT是推送模式，通过回调处理
        return None
    
    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            client.subscribe("voice/output")
    
    def _on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload.decode())
            response = ServerResponse(
                text=data.get("text", ""),
                audio_data=None,
                sample_rate=16000,
                has_audio=False,
                tts_source="mqtt",
                timestamp=time.time(),
                metadata=data
            )
            if self.response_callback:
                self.response_callback(response)
        except Exception as e:
            print(f"MQTT消息处理错误: {e}")
    
    async def disconnect(self) -> None:
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self.connected = False

# 注册插件
from cli_client.plugins import register_connection_plugin
register_connection_plugin("mqtt", MQTTConnection)
```

### 3. 插件配置

```json
{
  "plugins": {
    "vad": {
      "type": "energy_based",
      "config": {
        "threshold": 0.02
      }
    },
    "connection": {
      "type": "mqtt",
      "config": {
        "hostname": "mqtt.example.com",
        "port": 1883,
        "username": "user",
        "password": "pass"
      }
    }
  }
}
```

## 贡献指南

### 1. 提交流程

```bash
# 1. Fork项目
# 在GitHub上点击Fork按钮

# 2. 克隆你的Fork
git clone https://github.com/yourusername/cli-voice-client.git
cd cli-voice-client

# 3. 添加上游仓库
git remote add upstream https://github.com/example/cli-voice-client.git

# 4. 创建功能分支
git checkout -b feature/new-feature

# 5. 进行开发
# 编写代码、测试、文档

# 6. 提交更改
git add .
git commit -m "feat: 添加新功能"

# 7. 推送到你的Fork
git push origin feature/new-feature

# 8. 创建Pull Request
# 在GitHub上创建PR
```

### 2. 提交信息规范

使用Conventional Commits规范：

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

类型说明：
- `feat`: 新功能
- `fix`: 错误修复
- `docs`: 文档更新
- `style`: 代码格式化
- `refactor`: 代码重构
- `test`: 测试相关
- `chore`: 构建工具、依赖更新

示例：
```
feat(audio): 添加自适应采样率支持

- 实现自动检测音频采样率
- 支持多种采样率转换
- 添加相关测试用例

Closes #123
```

### 3. 代码审查清单

提交PR前请检查：

- [ ] 代码符合项目规范
- [ ] 所有测试通过
- [ ] 添加了必要的测试
- [ ] 更新了相关文档
- [ ] 提交信息符合规范
- [ ] 没有引入破坏性更改
- [ ] 性能没有明显下降

### 4. 问题报告

报告Bug时请包含：

1. **环境信息**
   - 操作系统和版本
   - Python版本
   - 依赖版本

2. **重现步骤**
   - 详细的操作步骤
   - 预期结果vs实际结果

3. **错误信息**
   - 完整的错误堆栈
   - 相关日志文件

4. **最小重现示例**
   - 能重现问题的最小代码

## 发布流程

### 1. 版本管理

使用语义化版本控制 (SemVer)：

- `MAJOR.MINOR.PATCH`
- `1.0.0` -> `1.0.1` (补丁)
- `1.0.0` -> `1.1.0` (小版本)
- `1.0.0` -> `2.0.0` (大版本)

### 2. 发布准备

```bash
# 1. 更新版本号
# 编辑 setup.py 和 __init__.py

# 2. 更新CHANGELOG
# 记录所有更改

# 3. 运行完整测试
pytest tests/
python -m cli_client.main --test-all

# 4. 构建文档
cd docs
make html

# 5. 构建包
python -m build

# 6. 测试安装
pip install dist/cli_voice_client-*.whl
```

### 3. 发布到PyPI

```bash
# 1. 检查包
twine check dist/*

# 2. 上传到测试PyPI
twine upload --repository testpypi dist/*

# 3. 测试安装
pip install --index-url https://test.pypi.org/simple/ cli-voice-client

# 4. 上传到正式PyPI
twine upload dist/*
```

### 4. 创建GitHub Release

```bash
# 1. 创建标签
git tag -a v1.0.0 -m "Release version 1.0.0"
git push origin v1.0.0

# 2. 在GitHub上创建Release
# 包含更新日志和下载链接
```

### 5. 自动化发布

使用GitHub Actions自动化发布流程：

```yaml
# .github/workflows/release.yml
name: Release

on:
  push:
    tags:
      - 'v*'

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.8'
    
    - name: Install dependencies
      run: |
        pip install build twine
    
    - name: Build package
      run: python -m build
    
    - name: Publish to PyPI
      env:
        TWINE_USERNAME: __token__
        TWINE_PASSWORD: ${{ secrets.PYPI_API_TOKEN }}
      run: twine upload dist/*
    
    - name: Create GitHub Release
      uses: actions/create-release@v1
      env:
        GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
      with:
        tag_name: ${{ github.ref }}
        release_name: Release ${{ github.ref }}
        draft: false
        prerelease: false
```

这个开发指南提供了完整的开发环境设置、代码规范、测试策略和发布流程，帮助开发者高效地参与项目开发和维护。