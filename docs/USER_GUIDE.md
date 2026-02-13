# CLI语音客户端用户指南

## 目录

1. [快速开始](#快速开始)
2. [界面介绍](#界面介绍)
3. [基本操作](#基本操作)
4. [配置管理](#配置管理)
5. [高级功能](#高级功能)
6. [故障排除](#故障排除)
7. [最佳实践](#最佳实践)

## 快速开始

### 启动应用程序

```bash
# 基本启动
python -m cli_client.main

# 使用特定配置文件
python -m cli_client.main --config /path/to/config

# 调试模式启动
python -m cli_client.main --debug
```

### 首次使用流程

1. **设备选择阶段**
   - 程序启动后会显示可用的音频设备列表
   - 使用数字键选择麦克风设备
   - 系统会自动测试设备可用性

2. **连接配置阶段**
   - 显示当前连接配置信息
   - 程序尝试连接到配置的服务器
   - 连接成功后进入对话模式

3. **对话模式**
   - 看到"正在监听..."提示后开始说话
   - 系统自动检测语音并进行识别
   - AI回复会显示在屏幕上并播放音频

## 界面介绍

### 主界面布局

```
┌─────────────────────────────────────────────────────────────┐
│ CLI语音客户端 v1.0.0                                        │
├─────────────────────────────────────────────────────────────┤
│ 连接状态: ● 已连接 (ws://server:8080)                       │
│ 音频设备: 🎤 USB麦克风 | 🔊 系统扬声器                      │
│ 音频级别: ████████░░ (80%)                                  │
├─────────────────────────────────────────────────────────────┤
│ [12:34:56] 用户: 今天天气怎么样？                           │
│ [12:35:02] AI: 今天是晴天，温度25度，适合外出活动。         │
│                                                             │
│ 状态: 正在监听... (按 Ctrl+C 退出)                         │
└─────────────────────────────────────────────────────────────┘
```

### 状态指示器

- **连接状态**
  - ● 绿色圆点: 已连接
  - ○ 红色圆点: 未连接
  - ◐ 黄色圆点: 连接中

- **音频状态**
  - 🎤 麦克风图标: 正在录音
  - 🔇 静音图标: 麦克风静音
  - 🔊 扬声器图标: 正在播放

- **处理状态**
  - "正在监听...": 等待语音输入
  - "检测到语音": 开始录音
  - "正在识别...": Whisper处理中
  - "等待回复...": 发送到服务器
  - "正在播放": 播放AI回复

## 基本操作

### 语音交互

#### 开始对话
1. 确保看到"正在监听..."状态
2. 对着麦克风清晰说话
3. 系统自动检测语音开始和结束
4. 等待识别结果和AI回复

#### 语音技巧
- **清晰发音**: 保持正常语速，发音清晰
- **适当距离**: 距离麦克风15-30cm
- **环境安静**: 避免背景噪音干扰
- **自然停顿**: 说完后稍作停顿让系统检测结束

### 键盘快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl+C` | 退出程序 |
| `Ctrl+R` | 重新连接服务器 |
| `Ctrl+M` | 切换麦克风静音 |
| `Ctrl+L` | 清空对话历史 |
| `Ctrl+S` | 保存当前对话 |
| `Ctrl+D` | 显示调试信息 |
| `F1` | 显示帮助信息 |
| `F5` | 刷新设备列表 |

### 命令行参数

```bash
# 显示帮助
python -m cli_client.main --help

# 指定配置目录
python -m cli_client.main --config-dir /path/to/configs

# 设置日志级别
python -m cli_client.main --log-level DEBUG

# 测试模式（不连接服务器）
python -m cli_client.main --test-mode

# 指定音频设备
python -m cli_client.main --audio-device 1

# 禁用音频播放
python -m cli_client.main --no-audio-output
```

## 配置管理

### 配置文件位置

所有配置文件位于 `configs/` 目录：

```
configs/
├── cli_config.json          # 主配置
├── audio_config.json        # 音频配置
├── vad_config.json          # VAD配置
├── whisper_config.json      # Whisper配置
├── connection_config.json   # 连接配置
└── display_config.json      # 显示配置
```

### 主配置 (cli_config.json)

```json
{
  "app_name": "CLI语音客户端",
  "version": "1.0.0",
  "language": "zh-CN",
  "auto_save_conversation": true,
  "conversation_history_limit": 100,
  "startup_check_updates": false,
  "debug_mode": false
}
```

### 音频配置 (audio_config.json)

```json
{
  "input_device": "default",
  "output_device": "default", 
  "sample_rate": 16000,
  "channels": 1,
  "chunk_size": 1024,
  "output_volume": 0.8,
  "auto_resample": true,
  "supported_sample_rates": [8000, 16000, 22050, 44100, 48000],
  "audio_format": "int16",
  "buffer_duration": 0.1
}
```

**参数说明**:
- `input_device`: 输入设备名称或索引
- `output_device`: 输出设备名称或索引
- `sample_rate`: 音频采样率 (Hz)
- `channels`: 声道数 (1=单声道, 2=立体声)
- `chunk_size`: 音频块大小 (样本数)
- `output_volume`: 输出音量 (0.0-1.0)
- `auto_resample`: 是否自动重采样

### VAD配置 (vad_config.json)

```json
{
  "threshold": 0.5,
  "min_speech_duration": 0.3,
  "min_silence_duration": 0.5,
  "model_type": "silero",
  "enabled": true,
  "aggressiveness": 2,
  "frame_duration": 30
}
```

**参数说明**:
- `threshold`: 语音检测阈值 (0.0-1.0)
- `min_speech_duration`: 最小语音持续时间 (秒)
- `min_silence_duration`: 最小静音持续时间 (秒)
- `model_type`: VAD模型类型
- `aggressiveness`: 检测敏感度 (0-3)

### Whisper配置 (whisper_config.json)

```json
{
  "model_size": "base",
  "language": "zh",
  "device": "cpu",
  "fp16": false,
  "enabled": true,
  "beam_size": 5,
  "temperature": 0.0,
  "compression_ratio_threshold": 2.4,
  "logprob_threshold": -1.0,
  "no_speech_threshold": 0.6
}
```

**参数说明**:
- `model_size`: 模型大小 (tiny, base, small, medium, large)
- `language`: 识别语言代码
- `device`: 计算设备 (cpu, cuda)
- `fp16`: 是否使用半精度浮点
- `beam_size`: 束搜索大小

### 连接配置 (connection_config.json)

```json
{
  "hostname": "localhost",
  "port": 8080,
  "connection_mode": "websocket",
  "timeout": 30,
  "retry_attempts": 3,
  "retry_delay": 5,
  "ssl_enabled": false,
  "ssl_verify": true,
  "headers": {},
  "auth_token": ""
}
```

### 显示配置 (display_config.json)

```json
{
  "show_audio_level": true,
  "update_interval": 0.1,
  "log_level": "INFO",
  "color_enabled": true,
  "max_display_lines": 50,
  "timestamp_format": "%H:%M:%S",
  "theme": "default"
}
```

## 高级功能

### 多配置文件管理

#### 创建配置文件集

```bash
# 创建工作配置
python -m cli_client.main --create-config work

# 创建家庭配置  
python -m cli_client.main --create-config home

# 使用特定配置
python -m cli_client.main --profile work
```

#### 配置文件继承

创建 `configs/profiles/work.json`:
```json
{
  "base_config": "default",
  "overrides": {
    "audio_config": {
      "input_device": "USB会议麦克风"
    },
    "connection_config": {
      "hostname": "work-server.company.com"
    }
  }
}
```

### 插件系统

#### 加载自定义VAD插件

```python
# plugins/custom_vad.py
from cli_client.vad import VADSystem

class CustomVAD(VADSystem):
    def process_audio_chunk(self, audio_data, timestamp):
        # 自定义VAD逻辑
        pass
```

配置文件中启用:
```json
{
  "vad_config": {
    "model_type": "custom",
    "plugin_path": "plugins.custom_vad.CustomVAD"
  }
}
```

### 批处理模式

#### 批量处理音频文件

```bash
# 处理单个文件
python -m cli_client.main --batch-file input.wav --output result.txt

# 处理目录中的所有文件
python -m cli_client.main --batch-dir /path/to/audio --output-dir /path/to/results
```

### API模式

#### 启动API服务器

```bash
python -m cli_client.main --api-mode --port 8888
```

#### API调用示例

```python
import requests

# 发送音频进行识别
with open('audio.wav', 'rb') as f:
    response = requests.post(
        'http://localhost:8888/transcribe',
        files={'audio': f}
    )
    result = response.json()
    print(result['text'])
```

## 故障排除

### 常见问题

#### 1. 音频设备问题

**问题**: 找不到音频设备
```bash
# 列出所有音频设备
python -m cli_client.main --list-devices

# 测试特定设备
python -m cli_client.main --test-device 1
```

**问题**: 音频质量差
- 检查麦克风位置和距离
- 调整VAD阈值设置
- 更换更好的音频设备

#### 2. 连接问题

**问题**: 无法连接服务器
```bash
# 测试网络连接
ping your-server.com

# 检查端口是否开放
telnet your-server.com 8080

# 查看连接日志
tail -f logs/connection.log
```

**问题**: 连接频繁断开
- 检查网络稳定性
- 增加重试次数和延迟
- 启用SSL连接

#### 3. 识别问题

**问题**: 识别准确率低
- 调整Whisper模型大小
- 改善录音环境
- 调整VAD参数

**问题**: 识别速度慢
- 使用更小的Whisper模型
- 启用GPU加速
- 减少音频块大小

### 日志分析

#### 查看实时日志

```bash
# 主程序日志
tail -f logs/cli_voice_client.log

# 错误日志
tail -f logs/cli_voice_client_error.log

# 特定模块日志
tail -f logs/audio.log
tail -f logs/vad.log
tail -f logs/whisper.log
tail -f logs/connection.log
```

#### 日志级别设置

```json
{
  "display_config": {
    "log_level": "DEBUG"  // CRITICAL, ERROR, WARNING, INFO, DEBUG
  }
}
```

### 性能优化

#### 内存优化

```json
{
  "whisper_config": {
    "model_size": "base",  // 使用较小模型
    "fp16": true          // 启用半精度
  },
  "audio_config": {
    "chunk_size": 512,    // 减小块大小
    "buffer_duration": 0.05  // 减小缓冲区
  }
}
```

#### CPU优化

```json
{
  "vad_config": {
    "frame_duration": 30,  // 增加帧持续时间
    "aggressiveness": 1    // 降低敏感度
  }
}
```

## 最佳实践

### 音频设置建议

1. **麦克风选择**
   - 优先使用USB麦克风
   - 避免使用笔记本内置麦克风
   - 考虑使用指向性麦克风

2. **环境设置**
   - 选择安静的环境
   - 避免回音和混响
   - 保持稳定的说话距离

3. **配置优化**
   - 根据硬件性能调整模型大小
   - 定期更新配置文件
   - 备份重要配置

### 使用技巧

1. **提高识别准确率**
   - 说话清晰，语速适中
   - 避免方言和口音过重
   - 使用标准普通话

2. **提高响应速度**
   - 使用有线网络连接
   - 选择地理位置较近的服务器
   - 优化本地配置参数

3. **节省资源**
   - 不使用时及时关闭程序
   - 定期清理日志文件
   - 监控系统资源使用

### 安全建议

1. **网络安全**
   - 使用HTTPS/WSS连接
   - 验证服务器证书
   - 不在公共网络使用

2. **隐私保护**
   - 定期清理对话历史
   - 不录制敏感信息
   - 了解数据处理政策

3. **系统安全**
   - 保持软件更新
   - 使用强密码
   - 定期备份配置

## 技术支持

### 获取帮助

1. **文档资源**
   - [安装指南](INSTALLATION.md)
   - [API文档](API.md)
   - [开发指南](DEVELOPMENT.md)

2. **社区支持**
   - GitHub Issues
   - 用户论坛
   - 技术博客

3. **联系方式**
   - 邮箱: support@example.com
   - QQ群: 123456789
   - 微信群: 扫描二维码加入

### 反馈建议

我们欢迎您的反馈和建议：

1. **Bug报告**: 通过GitHub Issues提交
2. **功能建议**: 发送邮件或论坛讨论
3. **文档改进**: 提交Pull Request

提交反馈时请包含：
- 详细的问题描述
- 重现步骤
- 系统环境信息
- 相关日志文件