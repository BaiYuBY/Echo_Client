# CLI语音客户端

一个基于Python的智能语音交互客户端，集成了语音活动检测(VAD)、语音识别(Whisper)和实时音频处理功能。

## 🚀 快速启动

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

下载VAD、Whisper和FunASR模型（Whisper和FunASR可以只下载一个，之后通过 `configs/asr_config.json` 配置使用哪一个ASR方法）
```bash
cd scripts
python download_all_models.py
```

**模型下载说明：**
- **VAD模型**：Silero VAD（语音活动检测），约10MB，必下载
- **Whisper模型**：可选择下载（tiny/base/small/medium/large），如果使用Whisper引擎需要下载
- **FunASR模型**：如果使用FunASR引擎需要下载，约500MB-1GB

**模型存储位置：**
- Windows: `C:\Users\YourName\.cache\`
- Linux/Mac: `~/.cache/`
  - Whisper: `~/.cache/whisper/`
  - Silero VAD: `~/.cache/torch/hub/`
  - FunASR: `~/.cache/modelscope/hub/models/`

如果不需要某个模型，可以删除对应文件夹以节省存储空间。

### 2. 运行程序

```bash
python -m cli_client.main
```

### 3. 使用流程

1. **选择音频设备**：程序启动后会显示可用的麦克风设备，选择合适的设备
2. **连接服务器**：程序会尝试连接到配置的语音服务器
3. **开始对话**：连接成功后，直接说话即可，系统会自动检测语音并进行识别

## ⚙️ 配置说明

### 主要配置文件

- `configs/asr_config.json` - **ASR引擎配置（重要）**：选择Whisper或FunASR引擎
- `configs/audio_config.json` - 音频设备和参数配置
- `configs/vad_config.json` - 语音活动检测配置  
- `configs/connection_config.json` - 服务器连接配置
- `configs/display_config.json` - 界面显示配置

### ASR引擎配置 (asr_config.json) ⭐ **重要**

这是**最重要的配置文件**，用于选择和使用语音识别引擎。支持两种引擎：**Whisper** 和 **FunASR**。

#### 使用Whisper引擎

```json
{
  "engine_type": "whisper",       // 引擎类型：whisper 或 funasr
  "language": "auto",             // 识别语言：auto/en/zh等，auto为自动检测
  "device": "cuda",               // 计算设备：cpu 或 cuda（需要GPU）
  "enabled": true,                // 是否启用ASR引擎
  "enable_smart_merge": true,     // 是否启用智能合并（合并短语音片段）
  "merge_wait_timeout": 2.0,      // 合并等待超时时间（秒）
  "pause_resume_timeout": 0.3,    // 暂停恢复超时时间（秒）
  "model_size": "base",           // Whisper模型大小：tiny/base/small/medium/large
  "fp16": false,                  // 是否使用FP16精度（需要GPU支持）
  "model_path": "",               // FunASR模型路径（Whisper时为空）
  "hotwords": null                // 热词列表（Whisper不支持，设为null）
}
```

**Whisper模型大小说明：**
- `tiny` - 最快，精度较低，约75MB
- `base` - 推荐，平衡速度和精度，约150MB
- `small` - 较慢，精度较高，约500MB
- `medium` - 慢，精度高，约1.5GB
- `large` - 最慢，精度最高，约3GB

#### 使用FunASR引擎（中文优化，推荐）

```json
{
  "engine_type": "funasr",        // 引擎类型：funasr
  "language": "auto",             // 识别语言：auto/zh/en等
  "device": "cuda",               // 计算设备：cpu 或 cuda
  "enabled": true,                // 是否启用ASR引擎
  "enable_smart_merge": true,     // 是否启用智能合并
  "merge_wait_timeout": 2.0,      // 合并等待超时时间（秒）
  "pause_resume_timeout": 0.3,    // 暂停恢复超时时间（秒）
  "model_size": "base",           // 模型大小（FunASR中此字段可选）
  "fp16": false,                  // 是否使用FP16精度
  "model_path": "C:/Users/YourName/.cache/modelscope/hub/models/FunAudioLLM/Fun-ASR-Nano-2512",  // FunASR模型本地路径（必填）
  "hotwords": ["Gura", "哈基米", "南北绿豆"]  // 热词列表，提高特定词汇识别准确率
}
```

**FunASR配置说明：**
- `model_path` - **必填**，FunASR模型的本地路径。模型下载后通常位于：
  - Windows: `C:\Users\YourName\.cache\modelscope\hub\models\FunAudioLLM\Fun-ASR-Nano-2512`
  - Linux/Mac: `~/.cache/modelscope/hub/models/FunAudioLLM/Fun-ASR-Nano-2512`
- `hotwords` - 热词列表，可以显著提高特定词汇的识别准确率，例如人名、专业术语等
- `language` - 建议设置为 `"auto"` 以支持多语言识别

**Whisper vs FunASR 对比：**

| 特性 | Whisper | FunASR |
|------|---------|--------|
| 速度 | ⭐⭐ | ⭐⭐⭐⭐ |
| 准确率 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| 中文优化 | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| 热词支持 | ❌ | ✅ |
| 模型大小 | 75MB-3GB | ~500MB-1GB |
| 适用场景 | 高精度需求 | 实时性+中文场景 |

**切换引擎：**
只需修改 `engine_type` 字段：
- `"whisper"` - 使用Whisper引擎
- `"funasr"` - 使用FunASR引擎

### 音频配置 (audio_config.json)

```json
{
  "sample_rate": 16000,           // 采样率
  "channels": 1,                  // 声道数
  "chunk_size": 512,              // 音频块大小
  "output_volume": 0.8,           // 输出音量
  "supported_sample_rates": [     // 支持的采样率
    8000, 16000, 22050, 32000, 44100, 48000
  ]
}
```

### VAD配置 (vad_config.json)

```json
{
  "threshold": 0.3,               // 语音检测阈值 (0-1)，越高越严格
  "min_speech_duration": 0.5,     // 最小语音时长(秒)
  "min_silence_duration": 1,      // 最小静音时长(秒)
  "model_type": "silero",         // VAD模型类型：silero/energy/webrtc
  "enabled": true                 // 是否启用VAD
}
```

### 连接配置 (connection_config.json)

```json
{
  "hostname": "localhost",        // 服务器地址
  "port": 8765,                   // 服务器端口
  "connection_mode": "websocket", // 连接模式
  "timeout": 30,                  // 连接超时(秒)
  "retry_attempts": 3             // 重试次数
}
```

## 🎯 功能特性

- **🎤 智能语音检测**：基于Silero VAD模型的实时语音活动检测
- **🔤 高精度识别**：集成OpenAI Whisper引擎进行语音转文本
- **🎵 独立音频播放**：多线程音频播放系统，不干扰语音识别
- **⚡ 实时处理**：低延迟的音频流处理和队列系统
- **🔧 灵活配置**：模块化配置管理，支持多种自定义选项
- **📊 实时监控**：命令行界面显示音频状态和识别结果
- **🔄 自动重连**：网络断线自动重连机制

## 📁 项目结构

```
├── cli_client/                 # 主程序包
│   ├── audio/                  # 音频管理模块
│   ├── vad/                    # VAD语音检测模块
│   ├── whisper/                # Whisper识别模块
│   ├── connection/             # 连接管理模块
│   ├── display/                # 显示管理模块
│   ├── queue/                  # 队列系统模块
│   ├── config/                 # 配置管理模块
│   ├── utils/                  # 工具模块
│   └── main.py                 # 主程序入口
├── configs/                    # 配置文件目录
├── logs/                       # 日志文件目录
├── debug_audio/                # 调试音频文件目录
└── requirements.txt            # 依赖包列表
```

## 🔧 系统要求

- **Python**: 3.8+
- **操作系统**: Windows / macOS / Linux
- **硬件**: 麦克风和扬声器
- **内存**: 建议2GB以上可用内存
- **网络**: 需要连接到语音服务器

## 📝 日志系统

程序运行时会在 `logs/` 目录下生成详细日志：

- `cli_voice_client.log` - 主程序日志
- `audio.log` - 音频处理日志
- `vad.log` - 语音检测日志
- `whisper.log` - 语音识别日志
- `connection.log` - 连接管理日志

查看实时日志：
```bash
# Windows
type logs\cli_voice_client.log

# Linux/macOS  
tail -f logs/cli_voice_client.log
```

## 🐛 故障排除

### 常见问题

**1. 找不到音频设备**
- 检查麦克风是否正确连接
- 确认音频驱动程序已安装
- 查看 `logs/audio.log` 获取详细错误信息

**2. 连接服务器失败**
- 检查服务器地址和端口配置
- 确认网络连接正常
- 查看 `logs/connection.log` 获取连接错误详情

**3. 语音识别不准确**
- 调整VAD阈值设置 (降低threshold值)
- 检查麦克风音量和环境噪音
- 尝试使用更大的Whisper模型（如medium或large）
- 如果使用FunASR，可以添加热词到 `asr_config.json` 的 `hotwords` 字段
- 检查 `asr_config.json` 中的 `language` 设置，确保与使用语言匹配

**4. ASR引擎切换问题**
- 确保 `asr_config.json` 中的 `engine_type` 正确设置（"whisper" 或 "funasr"）
- 使用FunASR时，确保 `model_path` 路径正确且模型已下载
- 使用Whisper时，确保已下载对应大小的模型
- 查看 `logs/cli_voice_client.log` 获取详细错误信息

**5. 音频播放问题**
- 检查扬声器设备连接
- 调整output_volume设置
- 确认supported_sample_rates包含服务器音频采样率

### 调试模式

启用详细日志输出：
1. 修改 `configs/display_config.json` 中的 `log_level` 为 `"DEBUG"`
2. 重启程序查看详细日志信息

## 📞 技术支持

如遇到问题，请：
1. 查看相关日志文件
2. 检查配置文件设置
3. 确认系统要求满足
4. 提供错误日志信息以便排查

---

**注意**: 首次运行时程序会自动下载Silero VAD模型和Whisper模型，请确保网络连接正常。