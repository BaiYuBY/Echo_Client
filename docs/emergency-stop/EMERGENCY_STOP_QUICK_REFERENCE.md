# 紧急停止快速参考
# Emergency Stop Quick Reference

## 一句话总结 One-Line Summary
在不卸载模型的情况下，立即停止所有工作并重置状态。
Immediately stop all work and reset state without unloading models.

---

## 客户端调用 Client Call

```python
# WebSocket消息
{
  "type": "emergency_stop",
  "session_id": "your-session-id",
  "data": {
    "stop_all_sessions": false,  # true=停止所有, false=只停止当前
    "send_notification": false
  }
}
```

---

## 服务端调用 Server Call

```python
# 停止单个会话
result = await processor.emergency_stop(session_id="xxx")

# 停止所有会话
result = await processor.emergency_stop()
```

---

## 返回结果 Return Value

```python
{
  "success": True,
  "stopped_sessions": ["session-id-1", "session-id-2"],
  "cancelled_tts_tasks": 5,
  "llm_stopped": True,
  "timestamp": "2026-01-17T12:00:00.123456"
}
```

---

## 会停止什么 What Stops

✅ LLM流式生成  
✅ TTS任务  
✅ WebSocket发送  
✅ 运行时状态  

---

## 不会影响什么 What Remains

❌ 模型加载  
❌ 会话历史  
❌ 配置信息  
❌ 其他会话（如果指定session_id）  

---

## 代码位置 Code Location

- **实现**: `server/end_to_end_processor.py` (第4020行)
- **API**: `server/api/server.py` (第850行)
- **文档**: `EMERGENCY_STOP_GUIDE.md`
- **示例**: `emergency_stop_example.py`

---

## 使用场景 Use Cases

1. 用户取消生成
2. 生成错误恢复
3. 会话切换
4. 系统维护

---

## 注意事项 Notes

⚠️ TTS集群不需要停止（速度快，session_id独立）  
⚠️ 客户端需要自行重置UI状态  
⚠️ 会话历史不会被删除  

---

## 测试命令 Test Command

```bash
python emergency_stop_example.py
```

---

## 完整文档 Full Documentation

详见 `EMERGENCY_STOP_GUIDE.md`
