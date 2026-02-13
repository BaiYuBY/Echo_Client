# ASR引擎使用指南

本项目支持多种ASR（自动语音识别）引擎，可以通过配置文件灵活切换。

## 支持的ASR引擎

### 1. Whisper（默认）
- **优点**：高精度、多语言支持、开源
- **缺点**：速度较慢、不支持热词
- **适用场景**：对准确性要求高的场景

### 2. FunASR
- **优点**：速度快、支持热词、中文优化
- **缺点**：需要额外安装、模型较大
- **适用场景**：实时性要求高、需要热词功能的场景

## 配置方法

### 使用Whisper引擎

编辑 `configs/asr_config.json`：

```json
{
  "engine_type": "whisper",
  "language": "auto",
  "device": "cuda",
  "enabled": true,
  "enable_smart_merge": true,
  "merge_wait_timeout": 2.0,
  "pause_resume_timeout": 0.3,
  "model_size": "base",
  "fp16": false,
  "model_path": "",
  "hotwords": null
}
```

**Whisper配置说明：**
- `engine_type`: 设置为 `"whisper"`
- `model_size`: 模型大小，可选 `tiny`, `base`, `small`, `medium`, `large`
- `fp16`: 是否使用FP16精度（需要GPU支持）
- `language`: 语言代码或 `"auto"` 自动检测
- `device`: `"cuda"` 或 `"cpu"`

### 使用FunASR引擎

编辑 `configs/asr_config.json`：

```json
{
  "engine_type": "funasr",
  "language": "auto",
  "device": "cuda",
  "enabled": true,
  "enable_smart_merge": true,
  "merge_wait_timeout": 2.0,
  "pause_resume_timeout": 0.3,
  "model_size": "base",
  "fp16": false,
  "model_path": "C:\\Users\\YourName\\.cache\\modelscope\\hub\\models\\FunAudioLLM\\Fun-ASR-Nano-2512",
  "hotwords": ["你好", "谢谢", "再见"]
}
```

**FunASR配置说明：**
- `engine_type`: 设置为 `"funasr"`
- `model_path`: FunASR模型的本地路径（必填）
- `hotwords`: 热词列表，可以提高特定词汇的识别准确率
- `language`: 语言代码或 `"auto"`
- `device`: `"cuda"` 或 `"cpu"`

## 安装依赖

### Whisper
```bash
pip install openai-whisper
```

### FunASR
```bash
pip install funasr
pip install modelscope  # 用于下载模型
```

## VAD（语音活动检测）配置

项目支持多种VAD实现，可以独立于ASR引擎进行配置。

编辑 `configs/vad_config.json`：

```json
{
  "threshold": 0.5,
  "min_speech_duration": 0.3,
  "min_silence_duration": 0.5,
  "model_type": "silero",
  "enabled": true,
  "aggressiveness": 2,
  "frame_duration": 30,
  "speech_padding_start": 0.5,
  "speech_padding_end": 0.5
}
```

**支持的VAD类型：**
- `silero`: Silero VAD（推荐，高精度）
- `energy`: 基于能量的简单VAD（备用方案）
- `webrtc`: WebRTC VAD（待实现）
- `funasr_vad`: FunASR VAD（待实现）

## 架构说明

```
音频输入 → VAD检测 → 语音片段分割 → ASR引擎 → 文本输出
                                    ↓
                            Whisper / FunASR
```

### 可插拔设计

1. **VAD层**：独立的语音活动检测，支持多种实现
2. **ASR层**：可切换的语音识别引擎
3. **统一接口**：所有引擎实现相同的接口，无缝切换

## 性能对比

| 引擎 | 速度 | 准确率 | 热词支持 | GPU加速 |
|------|------|--------|----------|---------|
| Whisper (tiny) | ⭐⭐⭐ | ⭐⭐⭐ | ❌ | ✅ |
| Whisper (base) | ⭐⭐ | ⭐⭐⭐⭐ | ❌ | ✅ |
| Whisper (small) | ⭐ | ⭐⭐⭐⭐⭐ | ❌ | ✅ |
| FunASR | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ✅ | ✅ |

## 故障排除

### Whisper模型加载失败
- 检查网络连接（首次使用需要下载模型）
- 尝试使用更小的模型（如 `tiny`）
- 检查CUDA是否可用（如果使用GPU）

### FunASR模型加载失败
- 确认 `model_path` 路径正确
- 检查模型文件是否完整
- 确认已安装 `funasr` 包

### VAD检测不准确
- 调整 `threshold` 值（0-1之间）
- 增加 `min_speech_duration` 过滤短噪音
- 尝试不同的 `model_type`

## 扩展新的ASR引擎

如果需要添加新的ASR引擎：

1. 在 `cli_client/` 下创建新的引擎模块
2. 实现 `ASREngineInterface` 接口
3. 在 `cli_client/asr/factory.py` 中注册新引擎
4. 更新配置模型和文档

详见开发文档。
