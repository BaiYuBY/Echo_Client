# VAD语音活动检测系统

## 概述

VAD（Voice Activity Detection）语音活动检测系统已成功集成到CLI语音客户端中。该系统提供了可插拔的VAD接口，支持多种VAD实现，并实现了语音片段检测和分割功能。

## 主要功能

### 1. 可插拔VAD接口
- **SileroVAD**: 基于Silero模型的高精度VAD实现
- **EnergyVAD**: 基于能量检测的轻量级VAD实现
- **VADInterface**: 标准VAD接口协议，支持自定义实现

### 2. 语音片段检测
- 实时语音活动监测
- 语音开始/结束检测
- 完整语音片段分割
- 可配置的检测参数

### 3. 线程安全设计
- 多线程安全的音频处理
- 线程锁保护关键状态
- 并发访问安全

### 4. 回调机制
- 语音开始回调
- 语音结束回调
- 自定义事件处理

## 核心类和接口

### VADSystem
主要的VAD系统类，提供完整的语音检测功能。

```python
from cli_client.vad import VADSystem, VADConfig

config = VADConfig(
    threshold=0.5,
    min_speech_duration=0.3,
    min_silence_duration=0.5,
    model_type="silero"
)

vad_system = VADSystem(config)
```

### SpeechSegment
语音片段数据模型，包含检测到的语音数据和元信息。

```python
@dataclass
class SpeechSegment:
    audio_data: np.ndarray
    start_time: float
    end_time: float
    confidence: float
    sample_rate: int = 16000
```

### VADInterface
VAD实现的标准接口协议。

```python
class VADInterface(Protocol):
    def detect_speech(self, audio_chunk: np.ndarray) -> bool: ...
    def set_threshold(self, threshold: float) -> None: ...
```

## 使用示例

### 基本使用
```python
from cli_client.vad import create_vad_system
from cli_client.config.models import VADConfig

# 创建配置
config = VADConfig(model_type="energy")

# 创建VAD系统
vad_system = create_vad_system(config)

# 设置回调
def on_speech_start():
    print("语音开始")

def on_speech_end(segment):
    print(f"语音结束，时长: {segment.end_time - segment.start_time:.2f}秒")

vad_system.set_speech_callbacks(on_speech_start, on_speech_end)

# 处理音频数据
audio_data = get_audio_chunk()  # 获取音频数据
speech_segment = vad_system.process_audio_chunk(audio_data, timestamp)
```

### 与音频管理器集成
```python
from cli_client.audio import AudioManager
from cli_client.vad import VADSystem

# 初始化组件
audio_manager = AudioManager(audio_config)
vad_system = VADSystem(vad_config)

# 音频处理循环
while running:
    audio_data = audio_manager.get_audio_chunk()
    speech_segment = vad_system.process_audio_chunk(audio_data, time.time())
    
    if speech_segment:
        # 处理完整的语音片段
        process_speech_segment(speech_segment)
```

## 配置选项

VAD系统通过 `VADConfig` 进行配置：

- `threshold`: 检测阈值 (0.0-1.0)
- `min_speech_duration`: 最小语音持续时间（秒）
- `min_silence_duration`: 最小静音持续时间（秒）
- `model_type`: VAD模型类型 ("silero" 或 "energy")
- `enabled`: 是否启用VAD

## 测试

系统包含完整的测试套件：

```bash
# 运行单元测试
python -m pytest cli_client/vad/test_vad_system.py

# 运行集成测试
python -m pytest cli_client/vad/test_integration.py
```

## 文件结构

```
cli_client/vad/
├── __init__.py              # 模块导出
├── system.py                # 核心VAD系统实现
├── test_vad_system.py       # 单元测试
├── test_integration.py      # 集成测试
├── integration_example.py   # 集成示例
├── demo.py                  # 功能演示
├── simple_demo.py          # 简单演示
└── README.md               # 本文档
```

## 集成状态

✅ **已完成的功能**:
- 可插拔VAD接口设计
- Silero和Energy VAD实现
- 语音片段检测和分割
- 线程安全设计
- 配置系统集成
- 完整的测试套件
- 文档和示例

✅ **满足的需求**:
- Requirements 3.1: VAD持续监测语音活动
- Requirements 3.2: 语音开始时开始录制
- Requirements 3.3: 语音结束时传递完整片段
- Requirements 11.1: 可插拔模块设计

VAD系统已成功集成到CLI语音客户端架构中，可以与其他模块（音频管理器、Whisper引擎等）协同工作。