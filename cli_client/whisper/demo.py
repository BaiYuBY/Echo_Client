"""
Whisper引擎演示脚本

演示Whisper引擎的基本功能，包括同步和异步识别。
"""

import numpy as np
import time
import logging
from typing import Optional

from .engine import WhisperEngine, SpeechSegment, TranscriptionResult
from ..config.models import WhisperConfig
from ..utils.logging import setup_logging


def create_test_audio(duration: float = 1.0, sample_rate: int = 16000) -> np.ndarray:
    """
    创建测试音频数据（正弦波）
    
    Args:
        duration: 音频时长（秒）
        sample_rate: 采样率
        
    Returns:
        np.ndarray: 测试音频数据
    """
    t = np.linspace(0, duration, int(duration * sample_rate), False)
    # 创建440Hz的正弦波（A4音符）
    frequency = 440.0
    audio = np.sin(2 * np.pi * frequency * t).astype(np.float32)
    
    # 添加一些噪声使其更真实
    noise = np.random.normal(0, 0.1, audio.shape).astype(np.float32)
    audio = audio * 0.8 + noise * 0.2
    
    return audio


def demo_sync_recognition():
    """演示同步识别功能"""
    print("\n=== 同步识别演示 ===")
    
    # 创建配置
    config = WhisperConfig(
        model_size="tiny",
        language="zh",
        device="cpu",
        enabled=True
    )
    
    # 创建引擎
    engine = WhisperEngine(config)
    
    # 加载模型
    print("正在加载Whisper模型...")
    if not engine.load_model():
        print("❌ 模型加载失败")
        return
    
    print("✅ 模型加载成功")
    
    # 创建测试音频
    print("创建测试音频数据...")
    test_audio = create_test_audio(duration=2.0)
    
    # 创建语音片段
    speech_segment = SpeechSegment(
        audio_data=test_audio,
        start_time=0.0,
        end_time=2.0,
        confidence=0.8
    )
    
    # 执行识别
    print("开始同步识别...")
    start_time = time.time()
    
    result = engine.transcribe(speech_segment)
    
    end_time = time.time()
    
    # 显示结果
    if result:
        print(f"✅ 识别完成:")
        print(f"   文本: '{result.text}'")
        print(f"   语言: {result.language}")
        print(f"   置信度: {result.confidence:.2f}")
        print(f"   处理时间: {result.processing_time:.2f}秒")
        print(f"   总耗时: {end_time - start_time:.2f}秒")
    else:
        print("❌ 识别失败")
    
    # 显示统计信息
    stats = engine.get_status()['stats']
    print(f"\n统计信息:")
    print(f"   总识别次数: {stats['total_recognitions']}")
    print(f"   成功次数: {stats['successful_recognitions']}")
    print(f"   失败次数: {stats['failed_recognitions']}")
    print(f"   平均处理时间: {stats['average_processing_time']:.2f}秒")


def demo_async_recognition():
    """演示异步识别功能"""
    print("\n=== 异步识别演示 ===")
    
    # 创建配置
    config = WhisperConfig(
        model_size="tiny",
        language="auto",  # 自动检测语言
        device="cpu",
        enabled=True
    )
    
    # 创建引擎
    engine = WhisperEngine(config)
    
    # 加载模型
    print("正在加载Whisper模型...")
    if not engine.load_model():
        print("❌ 模型加载失败")
        return
    
    print("✅ 模型加载成功")
    
    # 结果收集
    results = []
    errors = []
    
    def on_result(result: TranscriptionResult):
        """结果回调"""
        results.append(result)
        print(f"🎯 异步识别结果: '{result.text}' (语言: {result.language})")
    
    def on_error(error: Exception):
        """错误回调"""
        errors.append(error)
        print(f"❌ 异步识别错误: {error}")
    
    # 设置回调
    engine.set_result_callback(on_result)
    engine.set_error_callback(on_error)
    
    # 启动异步处理
    print("启动异步处理...")
    if not engine.start_async_processing():
        print("❌ 启动异步处理失败")
        return
    
    print("✅ 异步处理已启动")
    
    # 创建多个测试音频片段
    print("创建测试音频片段...")
    test_segments = []
    
    for i in range(3):
        audio = create_test_audio(duration=1.5, sample_rate=16000)
        segment = SpeechSegment(
            audio_data=audio,
            start_time=i * 1.5,
            end_time=(i + 1) * 1.5,
            confidence=0.7 + i * 0.1
        )
        test_segments.append(segment)
    
    # 提交异步识别任务
    print(f"提交 {len(test_segments)} 个识别任务...")
    
    for i, segment in enumerate(test_segments):
        success = engine.transcribe_async(segment)
        if success:
            print(f"   任务 {i+1} 已提交")
        else:
            print(f"   任务 {i+1} 提交失败")
        
        # 稍微延迟避免队列溢出
        time.sleep(0.1)
    
    # 等待处理完成
    print("等待异步处理完成...")
    timeout = 30  # 30秒超时
    start_wait = time.time()
    
    while len(results) + len(errors) < len(test_segments):
        if time.time() - start_wait > timeout:
            print("⏰ 等待超时")
            break
        
        time.sleep(0.5)
        print(f"   进度: {len(results) + len(errors)}/{len(test_segments)}")
    
    # 停止异步处理
    print("停止异步处理...")
    engine.stop_async_processing()
    
    # 显示最终结果
    print(f"\n异步识别完成:")
    print(f"   成功: {len(results)} 个")
    print(f"   失败: {len(errors)} 个")
    
    if results:
        print("   成功结果:")
        for i, result in enumerate(results):
            print(f"     {i+1}. '{result.text}' (置信度: {result.confidence:.2f})")
    
    if errors:
        print("   错误信息:")
        for i, error in enumerate(errors):
            print(f"     {i+1}. {error}")


def demo_configuration():
    """演示配置功能"""
    print("\n=== 配置功能演示 ===")
    
    # 创建引擎
    config = WhisperConfig(
        model_size="tiny",
        language="zh",
        device="cpu"
    )
    
    engine = WhisperEngine(config)
    
    # 显示初始状态
    print("初始状态:")
    status = engine.get_status()
    for key, value in status.items():
        if key != 'stats':
            print(f"   {key}: {value}")
    
    # 测试语言设置
    print("\n测试语言设置:")
    languages = ["zh", "en", "auto"]
    
    for lang in languages:
        engine.set_language(lang)
        print(f"   设置语言为 '{lang}': {engine.config.language}")
    
    # 测试模型加载
    print("\n测试模型加载:")
    models = ["tiny", "base"]
    
    for model in models:
        print(f"   尝试加载模型 '{model}'...")
        success = engine.load_model(model)
        if success:
            print(f"   ✅ 模型 '{model}' 加载成功")
        else:
            print(f"   ❌ 模型 '{model}' 加载失败")
    
    # 显示最终状态
    print("\n最终状态:")
    status = engine.get_status()
    for key, value in status.items():
        if key != 'stats':
            print(f"   {key}: {value}")


def main():
    """主函数"""
    print("🎤 Whisper引擎演示")
    print("=" * 50)
    
    # 设置日志
    setup_logging(level=logging.INFO)
    
    try:
        # 演示配置功能
        demo_configuration()
        
        # 演示同步识别
        demo_sync_recognition()
        
        # 演示异步识别
        demo_async_recognition()
        
        print("\n✅ 所有演示完成")
        
    except KeyboardInterrupt:
        print("\n⌨️  收到中断信号，退出演示")
    except Exception as e:
        print(f"\n❌ 演示过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()