"""
Whisper引擎集成示例

演示如何将Whisper引擎与VAD系统和音频管理器集成使用。
"""

import numpy as np
import time
import logging
from typing import Optional

from .engine import WhisperEngine, SpeechSegment, TranscriptionResult
from ..config.models import WhisperConfig, AudioConfig, VADConfig
from ..vad.system import VADSystem
from ..audio.manager import AudioManager
from ..utils.logging import setup_logging


class WhisperVADIntegration:
    """Whisper与VAD集成示例类"""
    
    def __init__(self):
        """初始化集成系统"""
        # 设置日志
        setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # 创建配置
        self.audio_config = AudioConfig(
            sample_rate=16000,
            chunk_size=1024,
            channels=1
        )
        
        self.vad_config = VADConfig(
            threshold=0.5,
            min_speech_duration=0.3,
            min_silence_duration=0.5,
            enabled=True
        )
        
        self.whisper_config = WhisperConfig(
            model_size="tiny",  # 使用小模型进行演示
            language="zh",
            device="cpu",
            enabled=True
        )
        
        # 初始化组件
        self.audio_manager: Optional[AudioManager] = None
        self.vad_system: Optional[VADSystem] = None
        self.whisper_engine: Optional[WhisperEngine] = None
        
        # 状态变量
        self.running = False
        self.recognition_count = 0
    
    def initialize(self) -> bool:
        """
        初始化所有组件
        
        Returns:
            bool: 初始化是否成功
        """
        try:
            self.logger.info("正在初始化Whisper-VAD集成系统...")
            
            # 初始化音频管理器
            self.audio_manager = AudioManager(self.audio_config)
            if not self.audio_manager.initialize():
                self.logger.error("音频管理器初始化失败")
                return False
            
            # 初始化VAD系统
            self.vad_system = VADSystem(self.vad_config)
            if not self.vad_system.initialize():
                self.logger.error("VAD系统初始化失败")
                return False
            
            # 初始化Whisper引擎
            self.whisper_engine = WhisperEngine(self.whisper_config)
            if not self.whisper_engine.load_model():
                self.logger.error("Whisper引擎初始化失败")
                return False
            
            # 设置回调函数
            self.whisper_engine.set_result_callback(self._on_recognition_result)
            self.whisper_engine.set_error_callback(self._on_recognition_error)
            
            # 启动异步处理
            if not self.whisper_engine.start_async_processing():
                self.logger.error("启动Whisper异步处理失败")
                return False
            
            self.logger.info("✅ Whisper-VAD集成系统初始化成功")
            return True
            
        except Exception as e:
            self.logger.error(f"初始化失败: {e}")
            return False
    
    def start_recognition(self) -> bool:
        """
        开始语音识别
        
        Returns:
            bool: 启动是否成功
        """
        try:
            if not all([self.audio_manager, self.vad_system, self.whisper_engine]):
                self.logger.error("组件未初始化")
                return False
            
            if self.running:
                self.logger.warning("识别已在运行")
                return True
            
            self.logger.info("开始语音识别...")
            self.running = True
            
            # 开始音频录制
            if not self.audio_manager.start_recording():
                self.logger.error("启动音频录制失败")
                return False
            
            # 启动VAD处理
            if not self.vad_system.start():
                self.logger.error("启动VAD处理失败")
                return False
            
            self.logger.info("🎤 语音识别已启动，开始监听...")
            return True
            
        except Exception as e:
            self.logger.error(f"启动语音识别失败: {e}")
            return False
    
    def stop_recognition(self):
        """停止语音识别"""
        try:
            if not self.running:
                return
            
            self.logger.info("正在停止语音识别...")
            self.running = False
            
            # 停止各个组件
            if self.audio_manager:
                self.audio_manager.stop_recording()
            
            if self.vad_system:
                self.vad_system.stop()
            
            if self.whisper_engine:
                self.whisper_engine.stop_async_processing()
            
            self.logger.info("🛑 语音识别已停止")
            
        except Exception as e:
            self.logger.error(f"停止语音识别时出错: {e}")
    
    def process_audio_loop(self):
        """
        音频处理主循环
        
        这个方法演示了如何在实际应用中集成各个组件
        """
        try:
            self.logger.info("开始音频处理循环...")
            
            while self.running:
                # 获取音频数据
                audio_chunk = self.audio_manager.get_audio_chunk()
                if audio_chunk is None:
                    time.sleep(0.01)
                    continue
                
                # VAD处理
                speech_segment = self.vad_system.process_audio_chunk(
                    audio_chunk, 
                    time.time()
                )
                
                # 如果检测到完整的语音片段，发送给Whisper
                if speech_segment is not None:
                    self.logger.debug("检测到语音片段，发送给Whisper识别")
                    
                    # 创建SpeechSegment对象
                    whisper_segment = SpeechSegment(
                        audio_data=speech_segment.audio_data,
                        start_time=speech_segment.start_time,
                        end_time=speech_segment.end_time,
                        confidence=speech_segment.confidence,
                        sample_rate=self.audio_config.sample_rate
                    )
                    
                    # 异步识别
                    success = self.whisper_engine.transcribe_async(whisper_segment)
                    if not success:
                        self.logger.warning("Whisper队列已满，跳过此语音片段")
                
                # 短暂休眠避免CPU占用过高
                time.sleep(0.001)
                
        except KeyboardInterrupt:
            self.logger.info("收到中断信号，停止处理")
        except Exception as e:
            self.logger.error(f"音频处理循环出错: {e}")
        finally:
            self.stop_recognition()
    
    def _on_recognition_result(self, result: TranscriptionResult):
        """
        识别结果回调
        
        Args:
            result: 识别结果
        """
        try:
            self.recognition_count += 1
            
            if result.text:
                self.logger.info(f"🎯 识别结果 #{self.recognition_count}: {result.text}")
                self.logger.info(f"   语言: {result.language}")
                self.logger.info(f"   置信度: {result.confidence:.2f}")
                self.logger.info(f"   处理时间: {result.processing_time:.2f}秒")
                
                # 在这里可以添加后续处理逻辑
                # 例如：发送到服务器、保存到文件等
                self._handle_recognized_text(result.text)
            else:
                self.logger.debug("识别结果为空")
                
        except Exception as e:
            self.logger.error(f"处理识别结果时出错: {e}")
    
    def _on_recognition_error(self, error: Exception):
        """
        识别错误回调
        
        Args:
            error: 错误信息
        """
        self.logger.error(f"Whisper识别出错: {error}")
    
    def _handle_recognized_text(self, text: str):
        """
        处理识别的文本
        
        Args:
            text: 识别的文本
        """
        # 这里可以添加具体的文本处理逻辑
        # 例如：
        # - 发送到聊天服务器
        # - 执行语音命令
        # - 保存到对话历史
        
        self.logger.debug(f"处理识别文本: {text}")
        
        # 示例：简单的命令处理
        if "停止" in text or "退出" in text:
            self.logger.info("检测到停止命令，准备退出...")
            self.running = False
    
    def get_status(self) -> dict:
        """
        获取系统状态
        
        Returns:
            dict: 状态信息
        """
        status = {
            'running': self.running,
            'recognition_count': self.recognition_count,
            'audio_manager': None,
            'vad_system': None,
            'whisper_engine': None
        }
        
        if self.audio_manager:
            status['audio_manager'] = self.audio_manager.get_status()
        
        if self.vad_system:
            status['vad_system'] = self.vad_system.get_status()
        
        if self.whisper_engine:
            status['whisper_engine'] = self.whisper_engine.get_status()
        
        return status
    
    def cleanup(self):
        """清理资源"""
        try:
            self.stop_recognition()
            
            if self.whisper_engine:
                self.whisper_engine.stop_async_processing()
            
            self.logger.info("资源清理完成")
            
        except Exception as e:
            self.logger.error(f"清理资源时出错: {e}")


def main():
    """主函数 - 演示集成使用"""
    integration = WhisperVADIntegration()
    
    try:
        # 初始化系统
        if not integration.initialize():
            print("❌ 系统初始化失败")
            return
        
        # 开始识别
        if not integration.start_recognition():
            print("❌ 启动语音识别失败")
            return
        
        print("🎤 语音识别已启动，请说话...")
        print("💡 说 '停止' 或 '退出' 来结束程序")
        print("⌨️  或按 Ctrl+C 强制退出")
        
        # 运行音频处理循环
        integration.process_audio_loop()
        
    except KeyboardInterrupt:
        print("\n收到中断信号，正在退出...")
    except Exception as e:
        print(f"❌ 运行出错: {e}")
    finally:
        integration.cleanup()
        print("👋 程序已退出")


if __name__ == "__main__":
    main()