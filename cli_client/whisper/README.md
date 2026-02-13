# Whisper语音识别引擎

这个模块提供了基于OpenAI Whisper的语音识别功能，支持同步和异步识别，并与CLI语音客户端的其他组件无缝集成。

## 功能特性

- **多模型支持**: 支持Whisper的所有模型大小（tiny, base, small, medium, large）
- **异步处理**: 支持异步语音识别，不阻塞主线程
- **多语言识别**: 支持自动语言检测和指定语言识别
- **音频预处理**: 自动处理不同格式和采样率的音频数据
- **错误处理**: 完善的错误处理和恢复机制
- **统计信息**: 提供详细的识别统计和性能监控
- **回调支持**: 支持结果和错误回调函数

## 核心组件

### WhisperEngine

主要的语音识别引擎类，提供以下功能：

```python
from cli_client.whisper import WhisperEngine, SpeechSegment
from cli_client.config.models import WhisperConfig

# 创建配置
config = WhisperConfig(
    model_size="base",
    language="zh",
    device="cpu",
    enabled=True
)

# 创建引擎
engine = WhisperEngine(config)

# 加载模型
engine.load_model()

# 同步识别
speech_segment = SpeechSegment(
    audio_data=audio_array,
    start_time=0.0,
    end_time=2.0
)
result = engine.transcribe(speech_segment)

# 异步识别
engine.start_async_processing()
engine.set_result_callback(lambda result: print(result.text))
engine.transcribe_async(speech_segment)
```

### 数据模型

#### SpeechSegment
语音片段数据模型：
```python
@dataclass
class SpeechSegment:
    audio_data: np.ndarray    # 音频数据
    start_time: float         # 开始时间
    end_time: float          # 结束时间
    confidence: float = 0.0   # 置信度
    sample_rate: int = 16000  # 采样率
```

#### TranscriptionResult
转录结果数据模型：
```python
@dataclass
class TranscriptionResult:
    text: str                # 识别文本
    language: str            # 检测语言
    confidence: float        # 置信度
    processing_time: float   # 处理时间
    timestamp: float         # 时间戳
```

## 使用示例

### 基本使用

```python
from cli_client.whisper import WhisperEngine
from cli_client.config.models import WhisperConfig
import numpy as np

# 创建配置
config = WhisperConfig(model_size="tiny", language="zh")

# 创建引擎
engine = WhisperEngine(config)

# 加载模型
if engine.load_model():
    print("模型加载成功")
    
    # 创建测试音频（实际使用中从麦克风获取）
    audio_data = np.random.random(16000).astype(np.float32)
    
    # 创建语音片段
    segment = SpeechSegment(
        audio_data=audio_data,
        start_time=0.0,
        end_time=1.0
    )
    
    # 执行识别
    result = engine.transcribe(segment)
    if result:
        print(f"识别结果: {result.text}")
```

### 异步识别

```python
import time
from cli_client.whisper import WhisperEngine

def on_result(result):
    print(f"识别结果: {result.text}")

def on_error(error):
    print(f"识别错误: {error}")

# 创建引擎
engine = WhisperEngine(config)
engine.load_model()

# 设置回调
engine.set_result_callback(on_result)
engine.set_error_callback(on_error)

# 启动异步处理
engine.start_async_processing()

# 提交识别任务
for segment in speech_segments:
    engine.transcribe_async(segment)

# 等待处理完成
time.sleep(5)

# 停止异步处理
engine.stop_async_processing()
```

### 与VAD系统集成

```python
from cli_client.whisper import WhisperEngine
from cli_client.vad import VADSystem
from cli_client.audio import AudioManager

# 初始化各个组件
audio_manager = AudioManager(audio_config)
vad_system = VADSystem(vad_config)
whisper_engine = WhisperEngine(whisper_config)

# 加载模型
whisper_engine.load_model()
whisper_engine.start_async_processing()

# 设置识别回调
def on_recognition(result):
    print(f"识别到: {result.text}")
    # 发送到服务器或其他处理

whisper_engine.set_result_callback(on_recognition)

# 音频处理循环
while running:
    # 获取音频数据
    audio_chunk = audio_manager.get_audio_chunk()
    
    # VAD处理
    speech_segment = vad_system.process_audio_chunk(audio_chunk)
    
    # 如果检测到语音，发送给Whisper
    if speech_segment:
        whisper_segment = SpeechSegment(
            audio_data=speech_segment.audio_data,
            start_time=speech_segment.start_time,
            end_time=speech_segment.end_time
        )
        whisper_engine.transcribe_async(whisper_segment)
```

## 配置选项

### WhisperConfig

```python
@dataclass
class WhisperConfig:
    model_size: str = "base"     # 模型大小: tiny, base, small, medium, large
    language: str = "zh"         # 语言代码，"auto"为自动检测
    device: str = "cpu"          # 设备: cpu, cuda
    fp16: bool = False           # 是否使用半精度（仅GPU）
    enabled: bool = True         # 是否启用Whisper
```

### 模型选择建议

- **tiny**: 最快，准确率较低，适合实时应用
- **base**: 平衡速度和准确率，推荐用于大多数应用
- **small**: 更好的准确率，稍慢
- **medium**: 高准确率，需要更多资源
- **large**: 最高准确率，需要大量资源

## 性能优化

### 设备选择
- **CPU**: 兼容性好，但速度较慢
- **CUDA**: 需要NVIDIA GPU，速度快

### 模型缓存
模型会自动缓存到本地，首次加载较慢，后续加载快速。

### 内存管理
- 使用较小的模型可以减少内存占用
- 异步处理队列大小可配置，避免内存溢出

## 错误处理

### 常见错误

1. **模型加载失败**
   - 检查网络连接（首次下载）
   - 检查磁盘空间
   - 尝试使用更小的模型

2. **CUDA错误**
   - 检查CUDA安装
   - 降级到CPU模式

3. **音频格式错误**
   - 引擎会自动处理大多数格式
   - 确保音频数据为numpy数组

### 错误恢复
引擎包含自动错误恢复机制：
- 模型加载失败时自动尝试备用模型
- 识别失败时记录错误但不中断服务
- 提供详细的错误日志

## 测试

### 运行单元测试
```bash
python -m pytest cli_client/whisper/test_whisper_engine.py -v
```

### 运行集成测试
```bash
python -m pytest cli_client/whisper/test_integration.py -v
```

### 运行演示
```bash
python -m cli_client.whisper.demo
```

## 监控和调试

### 获取状态信息
```python
status = engine.get_status()
print(f"模型已加载: {status['model_loaded']}")
print(f"队列大小: {status['queue_size']}")
print(f"统计信息: {status['stats']}")
```

### 日志配置
引擎使用统一的日志系统，可以通过日志级别控制输出详细程度：

```python
from cli_client.utils.logging import setup_logging

# 设置详细日志
setup_logging(log_level="DEBUG")

# 设置简洁日志
setup_logging(log_level="INFO")
```

## 与其他组件的集成

### 音频管理器
- 接收AudioManager提供的音频数据
- 自动处理不同采样率和格式

### VAD系统
- 接收VAD检测的语音片段
- 支持VAD的SpeechSegment格式

### 连接管理器
- 识别结果可直接发送给ConnectionManager
- 支持异步发送，不阻塞识别流程

### 队列系统
- 内置队列管理，支持高并发
- 与系统级队列系统兼容

## 最佳实践

1. **选择合适的模型**: 根据应用需求平衡速度和准确率
2. **使用异步处理**: 避免阻塞主线程
3. **设置合理的队列大小**: 防止内存溢出
4. **监控性能指标**: 定期检查识别统计
5. **处理错误回调**: 实现健壮的错误处理
6. **合理配置日志**: 生产环境使用INFO级别，调试时使用DEBUG

## 故障排除

### 常见问题

**Q: 模型下载很慢或失败**
A: 检查网络连接，或手动下载模型文件到缓存目录

**Q: 识别准确率低**
A: 尝试使用更大的模型，或检查音频质量

**Q: 内存占用过高**
A: 使用更小的模型，或减少队列大小

**Q: 识别延迟高**
A: 使用GPU加速，或使用更小的模型

**Q: 异步处理不工作**
A: 检查是否调用了start_async_processing()，确保设置了回调函数

### 调试技巧

1. 启用DEBUG日志查看详细信息
2. 使用demo脚本测试基本功能
3. 检查音频数据格式和长度
4. 监控队列状态和统计信息
5. 使用集成测试验证组件交互