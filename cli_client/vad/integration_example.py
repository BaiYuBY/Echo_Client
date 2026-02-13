"""
VAD系统集成示例

演示如何将VAD系统与音频管理器集成使用。
"""

import time
import logging
from typing import Optional

from ..audio.manager import AudioManager
from ..config.models import AudioConfig, VADConfig
from .system import VADSystem, SpeechSegment


class VADIntegrationExample:
    """VAD集成示例类"""
    
    def __init__(self):
        # 配置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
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
            model_type="energy",  # 使用能量检测作为示例
            enabled=True
        )
        
        # 初始化组件
        self.audio_manager = None
        self.vad_system = None
        self.running = False
    
    def initialize(self) -> bool:
        """初始化系统组件"""
        try:
            # 初始化音频管理器
            self.audio_manager = AudioManager(self.audio_config)
            
            # 列出可用设备
            devices = self.audio_manager.list_audio_devices()
            if not devices:
                logging.error("没有找到可用的音频设备")
                return False
            
            logging.info(f"找到 {len(devices)} 个音频设备")
            for device in devices:
                logging.info(f"  - {device.name} (索引: {device.index})")
            
            # 选择第一个设备
            if not self.audio_manager.select_device(devices[0].index):
                logging.error("无法选择音频设备")
                return False
            
            # 初始化VAD系统
            self.vad_system = VADSystem(self.vad_config)
            
            # 设置VAD回调
            self.vad_system.set_speech_callbacks(
                start_callback=self._on_speech_start,
                end_callback=self._on_speech_end
            )
            
            logging.info("系统初始化完成")
            return True
            
        except Exception as e:
            logging.error(f"初始化失败: {e}")
            return False
    
    def _on_speech_start(self):
        """语音开始回调"""
        logging.info("🎤 检测到语音开始")
    
    def _on_speech_end(self, segment: SpeechSegment):
        """语音结束回调"""
        duration = segment.end_time - segment.start_time
        audio_length = len(segment.audio_data)
        logging.info(f"🔇 语音结束 - 时长: {duration:.2f}秒, 音频长度: {audio_length} 样本")
    
    def start_monitoring(self, duration: float = 10.0):
        """开始监控语音活动"""
        if not self.audio_manager or not self.vad_system:
            logging.error("系统未初始化")
            return
        
        try:
            logging.info(f"开始监控语音活动，持续 {duration} 秒...")
            logging.info("请对着麦克风说话...")
            
            self.running = True
            start_time = time.time()
            
            # 开始录音
            if not self.audio_manager.start_recording():
                logging.error("无法开始录音")
                return
            
            # 监控循环
            while self.running and (time.time() - start_time) < duration:
                try:
                    # 获取音频数据
                    audio_data = self.audio_manager.get_audio_chunk()
                    if audio_data:
                        # 获取音量级别
                        level = self.audio_manager.get_audio_level()
                        
                        # VAD处理
                        current_time = time.time()
                        speech_segment = self.vad_system.process_audio_chunk(
                            audio_data, current_time
                        )
                        
                        # 显示状态
                        vad_status = "🔴" if self.vad_system.is_speech_active() else "⚫"
                        print(f"\r音量: {level.current_level:6.2f} | VAD: {vad_status} | "
                              f"时长: {self.vad_system.get_current_speech_duration():.1f}s", 
                              end="", flush=True)
                        
                        # 如果检测到完整语音片段，这里可以进行进一步处理
                        if speech_segment:
                            print()  # 换行
                            logging.info("检测到完整语音片段，可以发送给Whisper进行识别")
                    
                    time.sleep(0.01)  # 短暂休眠
                    
                except KeyboardInterrupt:
                    break
                except Exception as e:
                    logging.error(f"监控过程中出错: {e}")
                    break
            
            print()  # 换行
            logging.info("监控结束")
            
        except Exception as e:
            logging.error(f"监控失败: {e}")
        finally:
            self.stop_monitoring()
    
    def stop_monitoring(self):
        """停止监控"""
        self.running = False
        if self.audio_manager:
            self.audio_manager.stop_recording()
        logging.info("已停止监控")
    
    def cleanup(self):
        """清理资源"""
        self.stop_monitoring()
        if self.vad_system:
            self.vad_system.reset_state()
        logging.info("资源清理完成")


def main():
    """主函数 - 运行集成示例"""
    example = VADIntegrationExample()
    
    try:
        if example.initialize():
            example.start_monitoring(duration=30.0)  # 监控30秒
        else:
            logging.error("初始化失败")
    except KeyboardInterrupt:
        logging.info("用户中断")
    finally:
        example.cleanup()


if __name__ == "__main__":
    main()