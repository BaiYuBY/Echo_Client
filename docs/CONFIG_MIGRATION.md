# 配置文件迁移指南

## 从旧版本迁移到新版本

### whisper_config.json → asr_config.json

新版本引入了统一的ASR配置文件 `asr_config.json`，以支持多种ASR引擎。

#### 自动迁移

程序会自动检测旧的 `whisper_config.json` 并迁移到 `asr_config.json`。

#### 手动迁移

如果需要手动迁移，请按以下步骤操作：

**旧配置 (whisper_config.json):**
```json
{
  "model_size": "base",
  "language": "auto",
  "device": "cuda",
  "fp16": false,
  "enabled": true,
  "enable_smart_merge": true,
  "merge_wait_timeout": 2.0,
  "pause_resume_timeout": 0.3
}
```

**新配置 (asr_config.json):**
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

**变化说明：**
1. 添加了 `engine_type` 字段（必填）
2. 添加了 `model_path` 字段（FunASR使用）
3. 添加了 `hotwords` 字段（FunASR使用）
4. 其他字段保持不变

### VAD配置更新

VAD配置新增了对更多VAD类型的支持：

**新的 model_type 选项：**
- `silero`: Silero VAD（推荐）
- `energy`: 能量检测VAD
- `webrtc`: WebRTC VAD（待实现）
- `funasr_vad`: FunASR VAD（待实现）

## 向后兼容性

- 旧的 `whisper_config.json` 仍然可以使用
- `get_whisper_config()` 方法仍然可用（但已标记为废弃）
- 建议使用新的 `get_asr_config()` 方法

## 配置文件优先级

1. 如果存在 `asr_config.json`，优先使用
2. 如果不存在，尝试从 `whisper_config.json` 迁移
3. 如果都不存在，创建默认的 `asr_config.json`

## 注意事项

- 迁移后，旧的 `whisper_config.json` 不会被删除
- 可以手动删除旧配置文件
- 建议备份配置文件后再进行迁移
