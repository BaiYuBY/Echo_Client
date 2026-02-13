"""
服务器响应处理器

实现响应解析和分发，支持文本和音频响应处理，实现分块音频重组。
"""

import json
import logging
import time
import base64
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from enum import Enum


class ResponseType(Enum):
    """响应类型枚举"""
    TEXT = "text"
    AUDIO = "audio"
    TEXT_WITH_AUDIO = "text_with_audio"
    ERROR = "error"
    STATUS = "status"


@dataclass
class AudioChunk:
    """音频块数据"""
    session_id: str
    chunk_index: int
    total_chunks: int
    chunk_data: str  # Base64编码的音频数据
    is_final_chunk: bool = False


@dataclass
class ProcessedResponse:
    """处理后的响应数据"""
    response_type: ResponseType
    text: str = ""
    audio_data: Optional[bytes] = None
    sample_rate: int = 32000
    has_audio: bool = False
    tts_source: str = "unknown"
    timestamp: float = field(default_factory=time.time)
    error: bool = False
    error_message: str = ""
    session_id: str = "default"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "type": self.response_type.value,
            "text": self.text,
            "has_audio": self.has_audio,
            "sample_rate": self.sample_rate,
            "tts_source": self.tts_source,
            "timestamp": self.timestamp,
            "error": self.error,
            "error_message": self.error_message,
            "session_id": self.session_id,
            "audio_size": len(self.audio_data) if self.audio_data else 0
        }


class ResponseHandler:
    """
    服务器响应处理器
    
    负责解析服务器响应，处理分块音频重组，分发处理后的响应。
    """
    
    def __init__(self):
        """初始化响应处理器"""
        self.logger = logging.getLogger(__name__)
        
        # 音频块缓存，用于重组分块音频
        self._audio_chunks: Dict[str, Dict[int, AudioChunk]] = {}
        self._pending_responses: Dict[str, ProcessedResponse] = {}
        
        # 响应回调函数
        self._text_callback: Optional[Callable[[ProcessedResponse], None]] = None
        self._audio_callback: Optional[Callable[[ProcessedResponse], None]] = None
        self._error_callback: Optional[Callable[[ProcessedResponse], None]] = None
        self._status_callback: Optional[Callable[[ProcessedResponse], None]] = None
        self._tts_stream_callback: Optional[Callable[[str, Dict, Dict], None]] = None
        self._request_accepted_callback: Optional[Callable[[str], None]] = None
        self._stream_completed_callback: Optional[Callable[[str], None]] = None
        
        # 统计信息
        self._stats = {
            "total_responses": 0,
            "text_responses": 0,
            "audio_responses": 0,
            "error_responses": 0,
            "chunked_audio_sessions": 0,
            "failed_audio_reassembly": 0
        }
    
    def set_text_callback(self, callback: Callable[[ProcessedResponse], None]):
        """设置文本响应回调"""
        self._text_callback = callback
    
    def set_audio_callback(self, callback: Callable[[ProcessedResponse], None]):
        """设置音频响应回调"""
        self._audio_callback = callback
    
    def set_error_callback(self, callback: Callable[[ProcessedResponse], None]):
        """设置错误响应回调"""
        self._error_callback = callback
    
    def set_status_callback(self, callback: Callable[[ProcessedResponse], None]):
        """设置状态响应回调"""
        self._status_callback = callback
    
    def set_tts_stream_callback(self, callback: Callable[[str, Dict, Dict], None]):
        """设置TTS流式回调"""
        self._tts_stream_callback = callback
    
    def set_request_accepted_callback(self, callback: Callable[[str], None]):
        """设置请求接受回调"""
        self._request_accepted_callback = callback
    
    def set_stream_completed_callback(self, callback: Callable[[str], None]):
        """设置流完成回调"""
        self._stream_completed_callback = callback
    
    def process_raw_response(self, raw_data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """
        处理原始响应数据
        
        Args:
            raw_data: 原始响应数据字典
            
        Returns:
            ProcessedResponse: 处理后的响应，如果是分块音频的中间块则返回None
        """
        try:
            self._stats["total_responses"] += 1
            
            message_type = raw_data.get("type", "unknown")
            
            if message_type == "connection_established":
                return self._handle_connection_established(raw_data)
            
            elif message_type == "text_response":
                return self._handle_text_response(raw_data)
            
            elif message_type == "sentence_audio":
                return self._handle_sentence_audio(raw_data)
            
            elif message_type == "audio_chunk":
                return self._handle_audio_chunk(raw_data)
            
            elif message_type == "error":
                return self._handle_error_response(raw_data)
            
            elif message_type == "request_queued":
                return self._handle_request_queued(raw_data)
            
            elif message_type == "ping":
                return self._handle_ping(raw_data)
            
            elif message_type == "tts_segment_stream":
                return self._handle_tts_segment_stream(raw_data)
            
            elif message_type == "request_accepted":
                return self._handle_request_accepted(raw_data)
            
            elif message_type == "stream_completed":
                return self._handle_stream_completed(raw_data)
            
            else:
                return self._handle_unknown_response(raw_data)
                
        except Exception as e:
            self.logger.error(f"处理响应时发生错误: {e}")
            return self._create_error_response(f"响应处理错误: {e}")
    
    def _handle_connection_established(self, data: Dict[str, Any]) -> ProcessedResponse:
        """处理连接建立响应"""
        session_id = data.get('session_id', 'unknown')
        
        response = ProcessedResponse(
            response_type=ResponseType.STATUS,
            text=f"连接已建立，会话ID: {session_id}",
            session_id=session_id
        )
        
        self.logger.info(f"连接已建立: {session_id}")
        self._notify_callback(response, self._status_callback)
        
        return response
    
    def _handle_text_response(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理标准文本响应（新格式）"""
        try:
            # 检查是否是分块传输模式
            chunked_audio = data.get("chunked_audio", False)
            
            if chunked_audio:
                # 分块传输模式 - 直接处理顶层字段
                return self._handle_chunked_response(data)
            else:
                # 标准模式 - 处理data嵌套结构
                return self._handle_standard_response(data)
                
        except Exception as e:
            self.logger.error(f"处理文本响应失败: {e}")
            return self._create_error_response(f"文本响应处理错误: {e}")
    
    def _handle_standard_response(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理标准响应格式"""
        # 新格式：{"type": "text_response", "data": {...}}
        response_data = data.get("data", {})
        
        response_text = response_data.get("response_text", "")
        audio_data_b64 = response_data.get("audio_data", "")
        session_id = response_data.get("session_id", "default")
        processing_time = response_data.get("processing_time", 0.0)
        
        # 检查是否有音频数据
        has_audio = bool(audio_data_b64)
        
        # 获取元数据
        metadata = response_data.get("metadata", {})
        audio_size = metadata.get("audio_size", 0)
        tts_duration = metadata.get("tts_duration", 0.0)
        
        self.logger.info(f"收到标准文本响应: {response_text[:50]}... (音频: {has_audio}, 大小: {audio_size})")
        
        # 创建响应对象
        response = ProcessedResponse(
            response_type=ResponseType.TEXT_WITH_AUDIO if has_audio else ResponseType.TEXT,
            text=response_text,
            sample_rate=32000,  # 默认采样率
            has_audio=has_audio,
            tts_source="api",
            session_id=session_id
        )
        
        # 处理音频数据
        if has_audio and audio_data_b64:
            try:
                audio_bytes = base64.b64decode(audio_data_b64)
                response.audio_data = audio_bytes
                self.logger.info(f"解码音频数据成功: {len(audio_bytes)} 字节")
            except Exception as e:
                self.logger.error(f"音频数据解码失败: {e}")
                response.has_audio = False
                response.error = True
                response.error_message = f"音频解码失败: {e}"
        
        # 更新统计
        if has_audio and response.audio_data:
            self._stats["audio_responses"] += 1
        else:
            self._stats["text_responses"] += 1
        
        # 通知回调
        if response.has_audio and response.audio_data:
            self._notify_callback(response, self._audio_callback)
        else:
            self._notify_callback(response, self._text_callback)
        
        return response
    
    def _handle_chunked_response(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理分块传输响应格式"""
        session_id = data.get("session_id", "default")
        text = data.get("text", "")
        has_audio = data.get("has_audio", False)
        sample_rate = data.get("sample_rate", 32000)
        tts_source = data.get("tts_source", "api")
        processing_time = data.get("processing_time", 0.0)
        
        # 获取metrics信息
        metrics = data.get("metrics", {})
        audio_size = metrics.get("audio_size", 0)
        
        self.logger.info(f"收到分块传输响应: {text[:50]}... (音频: {has_audio}, 大小: {audio_size})")
        
        # 创建响应对象
        response = ProcessedResponse(
            response_type=ResponseType.TEXT_WITH_AUDIO if has_audio else ResponseType.TEXT,
            text=text,
            sample_rate=sample_rate,
            has_audio=has_audio,
            tts_source=tts_source,
            session_id=session_id
        )
        
        if has_audio:
            # 分块音频，准备接收
            self._pending_responses[session_id] = response
            self._audio_chunks[session_id] = {}
            self._stats["chunked_audio_sessions"] += 1
            
            self.logger.info(f"准备接收分块音频，会话ID: {session_id}")
            return None  # 等待所有块接收完成
        else:
            # 只有文本，直接返回
            self._stats["text_responses"] += 1
            self._notify_callback(response, self._text_callback)
            return response
    
    def _handle_sentence_audio(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理句子级流式音频响应"""
        try:
            session_id = data.get("session_id", "default")
            sentence_id = data.get("sentence_id", 0)
            text = data.get("text", "")
            audio_data_b64 = data.get("audio_data", "")
            sample_rate = data.get("sample_rate", 32000)
            has_audio = data.get("has_audio", False)
            tts_source = data.get("tts_source", "streaming")
            
            self.logger.info(f"收到句子音频 {sentence_id}: {text[:30]}... (音频: {has_audio})")
            
            # 创建响应对象
            response = ProcessedResponse(
                response_type=ResponseType.TEXT_WITH_AUDIO if has_audio else ResponseType.TEXT,
                text=text,
                sample_rate=sample_rate,
                has_audio=has_audio,
                tts_source=tts_source,
                session_id=session_id
            )
            
            # 处理音频数据
            if has_audio and audio_data_b64:
                try:
                    audio_bytes = base64.b64decode(audio_data_b64)
                    response.audio_data = audio_bytes
                    self.logger.debug(f"句子 {sentence_id} 音频解码成功: {len(audio_bytes)} 字节")
                except Exception as e:
                    self.logger.error(f"句子 {sentence_id} 音频解码失败: {e}")
                    response.has_audio = False
                    response.error = True
                    response.error_message = f"音频解码失败: {e}"
            
            # 更新统计
            if has_audio and response.audio_data:
                self._stats["audio_responses"] += 1
            else:
                self._stats["text_responses"] += 1
            
            # 通知回调（句子级响应立即播放）
            if response.has_audio and response.audio_data:
                self._notify_callback(response, self._audio_callback)
            else:
                self._notify_callback(response, self._text_callback)
            
            return response
            
        except Exception as e:
            self.logger.error(f"处理句子音频失败: {e}")
            return self._create_error_response(f"句子音频处理错误: {e}")
    
    def _handle_ping(self, data: Dict[str, Any]) -> ProcessedResponse:
        """处理ping消息"""
        timestamp = data.get("timestamp", "")
        
        self.logger.debug(f"收到ping消息: {timestamp}")
        
        response = ProcessedResponse(
            response_type=ResponseType.STATUS,
            text=f"收到服务器ping: {timestamp}"
        )
        
        self._notify_callback(response, self._status_callback)
        
        return response
    
    def _handle_tts_segment_stream(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理TTS片段流式推送"""
        try:
            response_data = data.get("data", {})
            session_id = response_data.get("session_id", "default")
            segment_data = response_data.get("segment", {})
            session_info_data = response_data.get("session_info", {})
            
            sequence_id = segment_data.get("sequence_id", 0)
            text = segment_data.get("text", "")
            
            self.logger.info(f"📨 收到TTS片段流: 会话={session_id}, 序列={sequence_id}, 文本='{text[:30]}...'")
            
            # 通知TTS流式回调
            if self._tts_stream_callback:
                try:
                    self._tts_stream_callback(session_id, segment_data, session_info_data)
                    self.logger.debug(f"✅ TTS流式回调成功: 序列={sequence_id}")
                except Exception as e:
                    self.logger.error(f"❌ TTS流式回调失败: {e}")
            else:
                self.logger.warning(f"⚠️ TTS流式回调未设置，片段 {sequence_id} 将被忽略")
            
            # 创建状态响应
            response = ProcessedResponse(
                response_type=ResponseType.STATUS,
                text=f"TTS片段 {sequence_id}: {text}",
                session_id=session_id
            )
            
            self._notify_callback(response, self._status_callback)
            
            return response
            
        except Exception as e:
            self.logger.error(f"处理TTS片段流失败: {e}")
            return self._create_error_response(f"TTS片段流处理错误: {e}")
    
    def _handle_request_accepted(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理请求接受响应"""
        try:
            session_id = data.get("session_id", "unknown")
            timestamp = data.get("timestamp", "")
            processing_mode = data.get("processing_mode", "unknown")
            
            self.logger.info(f"📨 收到请求接受: session_id={session_id}, mode={processing_mode}")
            
            # 通知请求接受回调
            if self._request_accepted_callback:
                try:
                    self._request_accepted_callback(session_id)
                    self.logger.debug(f"✅ 请求接受回调成功: {session_id}")
                except Exception as e:
                    self.logger.error(f"❌ 请求接受回调失败: {e}")
            
            # 创建状态响应
            response = ProcessedResponse(
                response_type=ResponseType.STATUS,
                text=f"请求已接受: {session_id}",
                session_id=session_id
            )
            
            self._notify_callback(response, self._status_callback)
            
            return response
            
        except Exception as e:
            self.logger.error(f"处理请求接受失败: {e}")
            return self._create_error_response(f"请求接受处理错误: {e}")
    
    def _handle_stream_completed(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理流完成响应"""
        try:
            session_id = data.get("session_id", "unknown")
            full_text = data.get("full_text", "")
            total_chunks = data.get("total_chunks", 0)
            stop_reason = data.get("stop_reason", "unknown")
            
            self.logger.info(f"📨 收到流完成: session_id={session_id}, chunks={total_chunks}, reason={stop_reason}")
            
            # 通知流完成回调
            if self._stream_completed_callback:
                try:
                    self._stream_completed_callback(session_id)
                    self.logger.debug(f"✅ 流完成回调成功: {session_id}")
                except Exception as e:
                    self.logger.error(f"❌ 流完成回调失败: {e}")
            
            # 创建状态响应
            response = ProcessedResponse(
                response_type=ResponseType.STATUS,
                text=f"流已完成: {session_id}",
                session_id=session_id
            )
            
            self._notify_callback(response, self._status_callback)
            
            return response
            
        except Exception as e:
            self.logger.error(f"处理流完成失败: {e}")
            return self._create_error_response(f"流完成处理错误: {e}")
    
    def _handle_audio_chunk(self, data: Dict[str, Any]) -> Optional[ProcessedResponse]:
        """处理音频块"""
        try:
            session_id = data.get("session_id", "default")
            chunk_index = data.get("chunk_index", 0)
            total_chunks = data.get("total_chunks", 1)
            chunk_data = data.get("chunk_data", "")
            is_final_chunk = data.get("is_final_chunk", False)
            
            if session_id not in self._audio_chunks:
                self.logger.warning(f"收到未知会话的音频块: {session_id}")
                return None
            
            # 创建音频块对象
            audio_chunk = AudioChunk(
                session_id=session_id,
                chunk_index=chunk_index,
                total_chunks=total_chunks,
                chunk_data=chunk_data,
                is_final_chunk=is_final_chunk
            )
            
            # 存储音频块
            self._audio_chunks[session_id][chunk_index] = audio_chunk
            
            self.logger.debug(f"收到音频块 {chunk_index + 1}/{total_chunks}，会话: {session_id}")
            
            # 检查是否收到所有块
            if len(self._audio_chunks[session_id]) == total_chunks:
                return self._reassemble_audio(session_id, total_chunks)
            
            return None  # 继续等待更多块
            
        except Exception as e:
            self.logger.error(f"处理音频块错误: {e}")
            return self._create_error_response(f"音频块处理错误: {e}")
    
    def _reassemble_audio(self, session_id: str, total_chunks: int) -> Optional[ProcessedResponse]:
        """重组分块音频"""
        try:
            # 按顺序重组音频数据
            audio_base64 = ""
            chunks = self._audio_chunks[session_id]
            
            for i in range(total_chunks):
                if i not in chunks:
                    self.logger.error(f"缺少音频块 {i}，会话: {session_id}")
                    self._stats["failed_audio_reassembly"] += 1
                    return self._create_error_response(f"音频块缺失: {i}")
                
                audio_base64 += chunks[i].chunk_data
            
            # 解码完整音频
            try:
                audio_bytes = base64.b64decode(audio_base64)
                
                # 获取待处理的响应
                if session_id in self._pending_responses:
                    response = self._pending_responses[session_id]
                    response.audio_data = audio_bytes
                    response.response_type = ResponseType.TEXT_WITH_AUDIO
                    
                    self.logger.info(f"重组分块音频完成: {len(audio_bytes)} 字节，{total_chunks} 块")
                    
                    # 更新统计
                    self._stats["audio_responses"] += 1
                    
                    # 通知回调
                    self._notify_callback(response, self._audio_callback)
                    
                    return response
                else:
                    self.logger.error(f"找不到待处理响应，会话: {session_id}")
                    return self._create_error_response("找不到对应的响应数据")
                    
            except Exception as e:
                self.logger.error(f"分块音频解码失败: {e}")
                self._stats["failed_audio_reassembly"] += 1
                return self._create_error_response(f"音频解码失败: {e}")
                
        except Exception as e:
            self.logger.error(f"重组音频时发生错误: {e}")
            self._stats["failed_audio_reassembly"] += 1
            return self._create_error_response(f"音频重组错误: {e}")
            
        finally:
            # 清理缓存
            if session_id in self._audio_chunks:
                del self._audio_chunks[session_id]
            if session_id in self._pending_responses:
                del self._pending_responses[session_id]
    
    def _handle_error_response(self, data: Dict[str, Any]) -> ProcessedResponse:
        """处理错误响应（新格式）"""
        # 新格式：{"type": "error", "data": {"error_message": "..."}}
        error_data = data.get("data", {})
        error_msg = error_data.get("error_message", data.get("error_message", "未知错误"))
        timestamp = data.get("timestamp", "")
        
        self.logger.error(f"服务器错误: {error_msg} at {timestamp}")
        
        response = ProcessedResponse(
            response_type=ResponseType.ERROR,
            text=f"服务器错误: {error_msg}",
            error=True,
            error_message=error_msg
        )
        
        self._stats["error_responses"] += 1
        self._notify_callback(response, self._error_callback)
        
        return response
    
    def _handle_request_queued(self, data: Dict[str, Any]) -> ProcessedResponse:
        """处理请求排队响应"""
        request_id = data.get("request_id", "unknown")
        
        self.logger.info(f"请求已排队: {request_id}")
        
        response = ProcessedResponse(
            response_type=ResponseType.STATUS,
            text=f"请求已排队处理: {request_id}"
        )
        
        self._notify_callback(response, self._status_callback)
        
        return response
    
    def _handle_unknown_response(self, data: Dict[str, Any]) -> ProcessedResponse:
        """处理未知类型响应"""
        message_type = data.get("type", "unknown")
        
        self.logger.warning(f"未知消息类型: {message_type}")
        
        # 尝试提取有用信息
        fallback_text = data.get("message", data.get("text", f"未知消息类型: {message_type}"))
        
        response = ProcessedResponse(
            response_type=ResponseType.TEXT,
            text=fallback_text
        )
        
        self._notify_callback(response, self._text_callback)
        
        return response
    
    def _create_error_response(self, error_message: str) -> ProcessedResponse:
        """创建错误响应"""
        response = ProcessedResponse(
            response_type=ResponseType.ERROR,
            text=f"错误: {error_message}",
            error=True,
            error_message=error_message
        )
        
        self._stats["error_responses"] += 1
        self._notify_callback(response, self._error_callback)
        
        return response
    
    def _notify_callback(self, response: ProcessedResponse, callback: Optional[Callable]):
        """通知回调函数"""
        if callback:
            try:
                callback(response)
            except Exception as e:
                self.logger.error(f"回调函数执行错误: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取处理统计信息
        
        Returns:
            Dict: 统计信息
        """
        return {
            **self._stats,
            "pending_audio_sessions": len(self._audio_chunks),
            "pending_responses": len(self._pending_responses)
        }
    
    def clear_pending_data(self):
        """清理待处理数据"""
        self._audio_chunks.clear()
        self._pending_responses.clear()
        self.logger.info("已清理所有待处理数据")
    
    def get_pending_sessions(self) -> List[str]:
        """
        获取待处理的会话ID列表
        
        Returns:
            List[str]: 会话ID列表
        """
        return list(self._audio_chunks.keys())
    
    def cancel_session(self, session_id: str) -> bool:
        """
        取消指定会话的处理
        
        Args:
            session_id: 会话ID
            
        Returns:
            bool: 是否成功取消
        """
        cancelled = False
        
        if session_id in self._audio_chunks:
            del self._audio_chunks[session_id]
            cancelled = True
        
        if session_id in self._pending_responses:
            del self._pending_responses[session_id]
            cancelled = True
        
        if cancelled:
            self.logger.info(f"已取消会话处理: {session_id}")
        
        return cancelled