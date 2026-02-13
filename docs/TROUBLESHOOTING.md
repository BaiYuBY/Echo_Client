# CLI语音客户端故障排除指南

## 目录

1. [常见问题快速解决](#常见问题快速解决)
2. [音频设备问题](#音频设备问题)
3. [网络连接问题](#网络连接问题)
4. [语音识别问题](#语音识别问题)
5. [性能问题](#性能问题)
6. [配置问题](#配置问题)
7. [系统兼容性问题](#系统兼容性问题)
8. [日志分析](#日志分析)
9. [高级诊断](#高级诊断)

## 常见问题快速解决

### 问题检查清单

在深入诊断之前，请先检查以下基本项目：

- [ ] Python版本是否为3.8+
- [ ] 所有依赖是否正确安装
- [ ] 音频设备是否正常连接
- [ ] 网络连接是否稳定
- [ ] 配置文件是否存在且格式正确
- [ ] 日志文件中是否有明显错误信息

### 快速诊断命令

```bash
# 系统信息检查
python -m cli_client.main --system-info

# 配置验证
python -m cli_client.main --validate-config

# 设备测试
python -m cli_client.main --test-devices

# 连接测试
python -m cli_client.main --test-connection

# 完整诊断
python -m cli_client.main --diagnose
```

## 音频设备问题

### 1. 找不到音频设备

**症状**: 程序启动时显示"未找到音频设备"

**原因分析**:
- 音频驱动未正确安装
- 设备被其他程序占用
- 权限不足
- PyAudio安装不完整

**解决方案**:

#### Windows
```cmd
# 检查设备管理器中的音频设备
devmgmt.msc

# 重新安装音频驱动
# 下载并安装最新驱动程序

# 检查PyAudio安装
pip uninstall pyaudio
pip install pyaudio

# 如果安装失败，使用预编译版本
pip install pipwin
pipwin install pyaudio
```

#### macOS
```bash
# 检查系统音频设置
system_profiler SPAudioDataType

# 重置音频系统
sudo killall coreaudiod

# 检查权限设置
# 系统偏好设置 > 安全性与隐私 > 隐私 > 麦克风

# 重新安装PyAudio
brew install portaudio
pip uninstall pyaudio
pip install pyaudio
```

#### Linux
```bash
# 检查音频设备
aplay -l
arecord -l

# 检查ALSA配置
cat /proc/asound/cards

# 安装音频依赖
sudo apt install portaudio19-dev python3-pyaudio alsa-utils

# 添加用户到audio组
sudo usermod -a -G audio $USER

# 重新登录后测试
```

### 2. 音频设备初始化失败

**症状**: 选择设备后显示"设备初始化失败"

**诊断步骤**:
```bash
# 查看详细错误信息
python -m cli_client.main --debug --log-level DEBUG

# 测试特定设备
python -c "
import pyaudio
p = pyaudio.PyAudio()
for i in range(p.get_device_count()):
    info = p.get_device_info_by_index(i)
    print(f'{i}: {info[\"name\"]} - {info[\"maxInputChannels\"]} channels')
p.terminate()
"
```

**解决方案**:
1. **设备被占用**: 关闭其他音频应用程序
2. **采样率不匹配**: 修改配置文件中的采样率
3. **缓冲区设置**: 调整chunk_size参数

```json
{
  "audio_config": {
    "sample_rate": 44100,
    "chunk_size": 1024,
    "channels": 1
  }
}
```

### 3. 音频质量问题

**症状**: 录音有杂音、断断续续或音量过低

**解决方案**:

#### 杂音问题
```json
{
  "vad_config": {
    "threshold": 0.6,  // 提高阈值过滤噪音
    "aggressiveness": 3  // 提高VAD敏感度
  },
  "audio_config": {
    "chunk_size": 2048  // 增大缓冲区
  }
}
```

#### 音量问题
```json
{
  "audio_config": {
    "input_gain": 1.5,  // 增加输入增益
    "auto_gain_control": true  // 启用自动增益
  }
}
```

#### 延迟问题
```json
{
  "audio_config": {
    "buffer_duration": 0.05,  // 减小缓冲时间
    "chunk_size": 512  // 减小块大小
  }
}
```

## 网络连接问题

### 1. 无法连接服务器

**症状**: 显示"连接服务器失败"或"连接超时"

**诊断步骤**:
```bash
# 测试网络连通性
ping your-server.com

# 测试端口连通性
telnet your-server.com 8080
# 或使用nc命令
nc -zv your-server.com 8080

# 检查DNS解析
nslookup your-server.com

# 查看连接日志
tail -f logs/connection.log
```

**解决方案**:

#### 网络配置问题
```json
{
  "connection_config": {
    "hostname": "192.168.1.100",  // 使用IP地址
    "port": 8080,
    "timeout": 60,  // 增加超时时间
    "retry_attempts": 5,  // 增加重试次数
    "retry_delay": 10  // 增加重试间隔
  }
}
```

#### 防火墙问题
```bash
# Linux (ufw)
sudo ufw allow out 8080

# Windows防火墙
# 控制面板 > 系统和安全 > Windows Defender防火墙 > 允许应用通过防火墙

# macOS防火墙
# 系统偏好设置 > 安全性与隐私 > 防火墙 > 防火墙选项
```

#### 代理设置
```json
{
  "connection_config": {
    "proxy": {
      "http": "http://proxy.company.com:8080",
      "https": "https://proxy.company.com:8080"
    }
  }
}
```

### 2. 连接频繁断开

**症状**: 连接建立后经常自动断开

**原因分析**:
- 网络不稳定
- 服务器负载过高
- 心跳机制问题
- NAT超时

**解决方案**:
```json
{
  "connection_config": {
    "keepalive_interval": 30,  // 心跳间隔
    "keepalive_timeout": 10,   // 心跳超时
    "auto_reconnect": true,    // 自动重连
    "reconnect_delay": 5       // 重连延迟
  }
}
```

### 3. SSL/TLS连接问题

**症状**: HTTPS连接失败或证书错误

**解决方案**:
```json
{
  "connection_config": {
    "ssl_enabled": true,
    "ssl_verify": false,  // 临时禁用证书验证
    "ssl_cert_path": "/path/to/cert.pem",  // 指定证书路径
    "ssl_key_path": "/path/to/key.pem"
  }
}
```

## 语音识别问题

### 1. VAD检测不准确

**症状**: 无法检测到语音或误检测

**调试VAD**:
```bash
# 启用VAD调试模式
python -m cli_client.main --vad-debug

# 查看VAD日志
tail -f logs/vad.log
```

**参数调优**:
```json
{
  "vad_config": {
    "threshold": 0.5,  // 检测阈值 (0.0-1.0)
    "min_speech_duration": 0.3,  // 最小语音时长
    "min_silence_duration": 0.5,  // 最小静音时长
    "aggressiveness": 2,  // 敏感度 (0-3)
    "frame_duration": 30  // 帧长度 (10, 20, 30ms)
  }
}
```

**环境优化**:
- 减少背景噪音
- 保持稳定的说话距离
- 使用指向性麦克风

### 2. Whisper识别错误

**症状**: 识别结果不准确或识别失败

**模型选择**:
```json
{
  "whisper_config": {
    "model_size": "medium",  // tiny < base < small < medium < large
    "language": "zh",        // 指定语言
    "device": "cuda"         // 使用GPU加速
  }
}
```

**参数调优**:
```json
{
  "whisper_config": {
    "temperature": 0.0,      // 降低随机性
    "beam_size": 5,          // 增加束搜索
    "best_of": 5,           // 增加候选数
    "compression_ratio_threshold": 2.4,
    "logprob_threshold": -1.0,
    "no_speech_threshold": 0.6
  }
}
```

### 3. 识别速度慢

**症状**: Whisper处理时间过长

**性能优化**:
```json
{
  "whisper_config": {
    "model_size": "base",    // 使用较小模型
    "fp16": true,           // 启用半精度
    "device": "cuda",       // 使用GPU
    "num_workers": 4        // 增加工作线程
  }
}
```

**系统优化**:
```bash
# 检查GPU可用性
python -c "import torch; print(torch.cuda.is_available())"

# 监控资源使用
htop  # Linux
Activity Monitor  # macOS
Task Manager  # Windows
```

## 性能问题

### 1. 内存使用过高

**症状**: 程序运行时内存占用持续增长

**诊断**:
```bash
# 监控内存使用
python -m cli_client.main --memory-profile

# 查看内存日志
tail -f logs/memory.log
```

**优化方案**:
```json
{
  "whisper_config": {
    "model_size": "base",  // 使用较小模型
    "fp16": true          // 启用半精度
  },
  "audio_config": {
    "chunk_size": 512,    // 减小音频块
    "buffer_duration": 0.05  // 减小缓冲区
  },
  "queue_config": {
    "max_queue_size": 10  // 限制队列大小
  }
}
```

### 2. CPU使用率过高

**症状**: CPU占用率持续很高

**优化方案**:
```json
{
  "vad_config": {
    "frame_duration": 30,  // 增加帧时长
    "enabled": true       // 确保VAD启用
  },
  "whisper_config": {
    "device": "cuda",     // 使用GPU
    "num_threads": 2      // 限制线程数
  },
  "display_config": {
    "update_interval": 0.2  // 降低更新频率
  }
}
```

### 3. 音频延迟问题

**症状**: 音频播放有明显延迟

**解决方案**:
```json
{
  "audio_config": {
    "buffer_duration": 0.05,  // 减小缓冲
    "chunk_size": 256,        // 减小块大小
    "output_latency": "low"   // 低延迟模式
  }
}
```

## 配置问题

### 1. 配置文件损坏

**症状**: 程序启动时报配置文件错误

**修复步骤**:
```bash
# 备份当前配置
cp -r configs configs_backup

# 重新生成默认配置
python -m cli_client.main --reset-config

# 验证配置文件
python -m cli_client.main --validate-config
```

### 2. 配置参数无效

**症状**: 某些配置不生效或报参数错误

**验证配置**:
```bash
# 检查JSON格式
python -c "
import json
with open('configs/audio_config.json') as f:
    config = json.load(f)
    print('配置文件格式正确')
"

# 验证参数范围
python -m cli_client.main --check-config-values
```

## 系统兼容性问题

### 1. Windows兼容性

**常见问题**:
- Visual C++运行库缺失
- 音频驱动问题
- 权限不足

**解决方案**:
```cmd
# 安装Visual C++运行库
# 下载并安装Microsoft Visual C++ Redistributable

# 以管理员身份运行
# 右键点击命令提示符 > 以管理员身份运行

# 检查Windows版本兼容性
python -c "import sys; print(sys.version)"
```

### 2. macOS兼容性

**常见问题**:
- 权限设置
- Homebrew依赖
- 系统完整性保护

**解决方案**:
```bash
# 检查系统版本
sw_vers

# 安装Xcode命令行工具
xcode-select --install

# 重置权限
sudo chmod -R 755 /usr/local/lib/python3.*/site-packages/
```

### 3. Linux兼容性

**常见问题**:
- 音频系统配置
- 依赖包缺失
- 权限问题

**解决方案**:
```bash
# 检查发行版
cat /etc/os-release

# 安装系统依赖
# Ubuntu/Debian
sudo apt update
sudo apt install python3-dev portaudio19-dev libasound2-dev

# CentOS/RHEL
sudo yum install python3-devel portaudio-devel alsa-lib-devel

# Arch Linux
sudo pacman -S python portaudio alsa-lib
```

## 日志分析

### 日志文件说明

```
logs/
├── cli_voice_client.log        # 主程序日志
├── cli_voice_client_error.log  # 错误日志
├── audio.log                   # 音频模块日志
├── vad.log                     # VAD模块日志
├── whisper.log                 # Whisper模块日志
├── connection.log              # 连接模块日志
├── display.log                 # 显示模块日志
└── queue.log                   # 队列模块日志
```

### 日志级别

- **CRITICAL**: 严重错误，程序无法继续
- **ERROR**: 错误，功能受影响
- **WARNING**: 警告，可能的问题
- **INFO**: 信息，正常操作记录
- **DEBUG**: 调试，详细执行信息

### 常见错误模式

#### 音频错误
```
ERROR:audio:设备初始化失败: [Errno -9996] Invalid input device
```
**解决**: 检查音频设备连接和驱动

#### 连接错误
```
ERROR:connection:连接超时: [Errno 110] Connection timed out
```
**解决**: 检查网络连接和服务器状态

#### 识别错误
```
ERROR:whisper:模型加载失败: No module named 'torch'
```
**解决**: 安装PyTorch依赖

### 日志分析工具

```bash
# 实时查看错误日志
tail -f logs/cli_voice_client_error.log

# 搜索特定错误
grep -i "error" logs/*.log

# 统计错误类型
grep "ERROR" logs/*.log | cut -d: -f3 | sort | uniq -c

# 查看最近的警告
grep "WARNING" logs/*.log | tail -20
```

## 高级诊断

### 网络诊断

```bash
# 完整网络测试
python -m cli_client.main --network-test

# 测试WebSocket连接
python -c "
import websocket
ws = websocket.create_connection('ws://your-server:8080')
print('WebSocket连接成功')
ws.close()
"

# 测试HTTP连接
curl -v http://your-server:8080/health
```

### 性能分析

```bash
# 启用性能分析
python -m cProfile -o profile.stats -m cli_client.main

# 分析性能数据
python -c "
import pstats
p = pstats.Stats('profile.stats')
p.sort_stats('cumulative').print_stats(20)
"
```

### 内存分析

```bash
# 安装内存分析工具
pip install memory-profiler

# 运行内存分析
python -m memory_profiler cli_client/main.py
```

### 系统信息收集

```bash
# 生成诊断报告
python -m cli_client.main --generate-report

# 报告包含:
# - 系统信息
# - 配置文件
# - 错误日志
# - 性能数据
```

## 获取技术支持

### 提交Bug报告

提交Issue时请包含以下信息：

1. **系统环境**
   ```bash
   python -m cli_client.main --system-info
   ```

2. **错误日志**
   ```bash
   tail -100 logs/cli_voice_client_error.log
   ```

3. **配置文件**
   ```bash
   cat configs/*.json
   ```

4. **重现步骤**
   - 详细的操作步骤
   - 预期结果vs实际结果
   - 错误截图

### 联系方式

- **GitHub Issues**: https://github.com/example/cli-voice-client/issues
- **邮箱支持**: support@example.com
- **技术论坛**: https://forum.example.com
- **QQ群**: 123456789

### 紧急支持

对于严重的生产环境问题：
- 邮箱: urgent@example.com
- 电话: +86-400-123-4567
- 工作时间: 周一至周五 9:00-18:00

请在联系时说明问题的紧急程度和业务影响。