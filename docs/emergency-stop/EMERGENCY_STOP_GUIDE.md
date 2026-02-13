# 紧急停止功能指南
# Emergency Stop Functionality Guide

## 概述 Overview

紧急停止功能允许在不卸载模型的情况下，立即停止所有正在进行的工作并重置运行时状态，使系统准备好接受新的输入。

The emergency stop functionality allows immediate termination of all ongoing work and reset of runtime state without unloading models, preparing the system to accept new inputs.

---

## 功能特性 Features

### ✅ 会停止的内容 What Gets Stopped

1. **LLM流式生成** - LLM Streaming Generation
   - 设置停止标志，在下一个chunk时中断生成
   - Sets stop flag, interrupts generation at next chunk

2. **TTS任务** - TTS Tasks
   - 取消所有未完成的TTS音频生成任务
   - Cancels all pending TTS audio generation tasks

3. **WebSocket发送** - WebSocket Transmission
   - 清理WebSocket回调，停止向客户端发送数据
   - Clears WebSocket callbacks, stops sending data to clients

4. **运行时状态** - Runtime State
   - 重置处理状态为IDLE
   - 清空当前指标
   - 清理会话级别的片段跟踪
   - Resets processing status to IDLE
   - Clears current metrics
   - Cleans up session-level segment tracking

### ❌ 不会影响的内容 What Remains Unchanged

1. **模型加载状态** - Model Loading State
   - LLM和TTS模型保持加载状态
   - LLM and TTS models remain loaded

2. **会话历史** - Session History
   - 会话信息和对话历史保留
   - Session information and conversation history preserved

3. **配置信息** - Configuration
   - LLM和TTS配置保持不变
   - LLM and TTS configurations remain unchanged

4. **其他会话** - Other Sessions
   - 如果指定了session_id，其他会话不受影响
   - If session_id is specified, other sessions are unaffected

---

## 使用方法 Usage

### 1. 客户端调用 Client-Side Call

通过WebSocket发送紧急停止消息：

```python
import json
import asyncio
import websockets

async def emergency_stop_client(session_id: str, stop_all: bool = False):
    """客户端发送紧急停止请求"""
    uri = "ws://localhost:8765"
    
    async with websockets.connect(uri) as websocket:
        # 发送紧急停止消息
        emergency_stop_message = {
            "type": "emergency_stop",
            "session_id": session_id,
            "data": {
                "stop_all_sessions": stop_all,  # True=停止所有会话，False=只停止当前会话
                "send_notification": False       # 是否通过processor发送通知
            },
            "timestamp": datetime.now().isoformat()
        }
        
        await websocket.send(json.dumps(emergency_stop_message))
        print(f"✅ Emergency stop request sent for session: {session_id}")
        
        # 接收响应
        response = await websocket.recv()
        result = json.loads(response)
        
        if result.get("type") == "emergency_stop_result":
            data = result.get("data", {})
            stop_result = data.get("result", {})
            
            if stop_result.get("success"):
                print(f"✅ Emergency stop successful!")
                print(f"   Stopped sessions: {stop_result.get('stopped_sessions', [])}")
                print(f"   Cancelled TTS tasks: {stop_result.get('cancelled_tts_tasks', 0)}")
            else:
                print(f"❌ Emergency stop failed: {stop_result.get('error', 'Unknown error')}")
        else:
            print(f"⚠️  Unexpected response type: {result.get('type')}")

# 使用示例
asyncio.run(emergency_stop_client("your-session-id", stop_all=False))
```

### 2. 服务端内部调用 Server-Side Internal Call

在服务器代码中直接调用：

```python
# 在 EndToEndProcessor 或 APIServer 中调用

# 停止单个会话
result = await processor.emergency_stop(session_id="xxx")

# 停止所有会话
result = await processor.emergency_stop()

# 停止并发送通知
result = await processor.emergency_stop(
    session_id="xxx",
    send_notification=True
)

# 检查结果
if result["success"]:
    print(f"Stopped sessions: {result['stopped_sessions']}")
    print(f"Cancelled TTS tasks: {result['cancelled_tts_tasks']}")
else:
    print(f"Error: {result['error']}")
```

---

## 消息格式 Message Format

### 请求消息 Request Message

```json
{
  "type": "emergency_stop",
  "session_id": "your-session-id",
  "data": {
    "stop_all_sessions": false,
    "send_notification": false
  },
  "timestamp": "2026-01-17T12:00:00.000000"
}
```

**字段说明 Field Description:**
- `type`: 消息类型，必须为 "emergency_stop"
- `session_id`: 当前会话ID
- `data.stop_all_sessions`: 是否停止所有会话（true）还是只停止当前会话（false）
- `data.send_notification`: 是否通过processor向客户端发送停止通知
- `timestamp`: 请求时间戳

### 响应消息 Response Message

```json
{
  "type": "emergency_stop_result",
  "data": {
    "session_id": "your-session-id",
    "result": {
      "success": true,
      "stopped_sessions": ["session-id-1", "session-id-2"],
      "cancelled_tts_tasks": 5,
      "llm_stopped": true,
      "timestamp": "2026-01-17T12:00:00.123456"
    },
    "timestamp": "2026-01-17T12:00:00.123456"
  }
}
```

**字段说明 Field Description:**
- `result.success`: 是否成功执行急停
- `result.stopped_sessions`: 被停止的会话ID列表
- `result.cancelled_tts_tasks`: 取消的TTS任务数量
- `result.llm_stopped`: LLM是否成功停止
- `result.timestamp`: 停止完成时间戳

### 错误响应 Error Response

```json
{
  "type": "error",
  "data": {
    "error_message": "Emergency stop failed: ...",
    "timestamp": "2026-01-17T12:00:00.123456"
  }
}
```

---

## 执行流程 Execution Flow

```
客户端请求 Client Request
    ↓
API服务器接收 API Server Receives
    ↓
路由到 _handle_emergency_stop
    ↓
调用 processor.emergency_stop()
    ↓
┌─────────────────────────────────────┐
│ 1. 停止LLM生成                       │
│    Stop LLM Generation              │
├─────────────────────────────────────┤
│ 2. 取消TTS任务                       │
│    Cancel TTS Tasks                 │
├─────────────────────────────────────┤
│ 3. 发送停止通知（可选）              │
│    Send Stop Notification (Optional)│
├─────────────────────────────────────┤
│ 4. 清理WebSocket回调                │
│    Clear WebSocket Callbacks        │
├─────────────────────────────────────┤
│ 5. 重置当前响应回调                  │
│    Reset Current Response Callback  │
├─────────────────────────────────────┤
│ 6. 重置处理状态                      │
│    Reset Processing Status          │
├─────────────────────────────────────┤
│ 7. 重置当前指标                      │
│    Reset Current Metrics            │
├─────────────────────────────────────┤
│ 8. 重置LLM停止标志                   │
│    Reset LLM Stop Flag              │
└─────────────────────────────────────┘
    ↓
返回结果给客户端 Return Result to Client
    ↓
系统准备接受新请求 System Ready for New Requests
```

---

## 使用场景 Use Cases

### 1. 用户取消生成 User Cancels Generation
用户在生成过程中决定取消当前请求，立即停止所有处理。

User decides to cancel current request during generation, immediately stops all processing.

### 2. 生成错误恢复 Error Recovery
当检测到生成出现问题（如重复、卡死）时，快速重置系统状态。

Quickly reset system state when generation issues are detected (e.g., repetition, hanging).

### 3. 会话切换 Session Switching
用户需要快速切换到新的对话主题，清理当前会话状态。

User needs to quickly switch to a new conversation topic, clearing current session state.

### 4. 系统维护 System Maintenance
在不重启服务的情况下，清理所有活跃会话，准备维护操作。

Clear all active sessions without restarting service, preparing for maintenance operations.

---

## 注意事项 Important Notes

### ⚠️ TTS集群不需要停止
TTS集群的生成速度很快，且使用独立的session_id，即使TTS任务完成返回，由于WebSocket回调已被清理，数据也不会发送给客户端。

TTS cluster generation is fast and uses independent session_id. Even if TTS tasks complete, data won't be sent to clients as WebSocket callbacks are cleared.

### ⚠️ 竞态条件处理
在清理WebSocket回调的瞬间，可能有TTS任务刚好完成并尝试发送。这种情况下，发送会因为回调不存在而静默失败，这是预期行为。

During WebSocket callback cleanup, TTS tasks might complete and attempt to send. In this case, sending will silently fail due to missing callback, which is expected behavior.

### ⚠️ 客户端状态同步
客户端收到 `emergency_stop` 或 `emergency_stop_result` 消息后，应该重置自己的状态，清理UI显示，准备接受新的输入。

After receiving `emergency_stop` or `emergency_stop_result` message, client should reset its own state, clear UI display, and prepare for new input.

### ⚠️ 会话历史保留
急停不会删除会话历史记录，如果需要清空历史，应该使用单独的清空历史API。

Emergency stop does not delete session history. Use separate clear history API if needed.

---

## 测试建议 Testing Recommendations

### 1. 单会话停止测试
```python
# 启动一个长时间生成任务
# 在生成过程中触发急停
# 验证：
# - LLM生成立即停止
# - 不再收到新的TTS片段
# - 可以立即发起新请求
```

### 2. 多会话停止测试
```python
# 启动多个会话的生成任务
# 触发全局急停（stop_all_sessions=True）
# 验证：
# - 所有会话的生成都停止
# - 所有WebSocket回调被清理
# - 系统状态完全重置
```

### 3. 边界情况测试
```python
# 测试场景：
# - 在LLM刚开始生成时急停
# - 在LLM即将结束时急停
# - 在TTS任务处理中急停
# - 连续多次急停
# - 急停后立即发起新请求
```

---

## 故障排查 Troubleshooting

### 问题1: 急停后仍收到数据
**可能原因：**
- TTS任务在急停前已完成
- WebSocket回调清理延迟

**解决方案：**
- 客户端应该忽略急停后收到的数据
- 检查日志确认回调清理时间

### 问题2: 急停后无法发起新请求
**可能原因：**
- LLM停止标志未重置
- 处理状态未正确重置

**解决方案：**
- 检查 `reset_stop_flag()` 是否被调用
- 检查 `ProcessingStatus` 是否为 IDLE

### 问题3: 部分TTS任务未取消
**可能原因：**
- TTS任务已经完成（done=True）
- 任务锁竞争

**解决方案：**
- 这是正常情况，已完成的任务无需取消
- 检查日志中的 `cancelled_tts_tasks` 数量

---

## 代码位置 Code Locations

### 核心实现 Core Implementation
- **EndToEndProcessor**: `server/end_to_end_processor.py`
  - `emergency_stop()` 方法（第4000+行）

### API集成 API Integration
- **APIServer**: `server/api/server.py`
  - 消息路由：`_handle_client_message()` 方法
  - 处理方法：`_handle_emergency_stop()` 方法

### 相关组件 Related Components
- **SessionManager**: `server/session/manager.py`
  - `clear_websocket_callback()` 方法
- **LLMEngine**: `server/llm/engine.py`
  - `trigger_stop_generation()` 方法
  - `reset_stop_flag()` 方法

---

## 版本历史 Version History

### v1.0.0 (2026-01-17)
- ✅ 初始实现急停功能
- ✅ 支持单会话和全局停止
- ✅ 集成到WebSocket API
- ✅ 完整的状态重置机制

---

## 未来改进 Future Improvements

### 计划功能 Planned Features
1. **超时保护** - 如果急停执行时间过长，强制终止
2. **停止优先级** - 支持不同级别的停止（软停止、硬停止）
3. **停止历史** - 记录急停操作的历史和统计
4. **自动恢复** - 急停后自动恢复到安全状态

### 性能优化 Performance Optimization
1. **并行清理** - 并行执行多个清理操作
2. **批量取消** - 批量取消TTS任务以提高效率
3. **缓存清理** - 清理相关的缓存数据

---

## 联系与支持 Contact & Support

如有问题或建议，请查看项目文档或提交Issue。

For questions or suggestions, please refer to project documentation or submit an Issue.
