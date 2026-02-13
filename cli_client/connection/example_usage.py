"""
连接管理器使用示例

演示如何使用ConnectionManager进行服务器连接和消息处理。
"""

import asyncio
import time
from ..config.models import ConnectionConfig
from .manager import ConnectionManager, ConnectionStatus, ServerResponse


def status_callback(status: ConnectionStatus):
    """连接状态回调"""
    print(f"连接状态变化: {status.value}")


def response_callback(response: ServerResponse):
    """服务器响应回调"""
    print(f"收到响应: {response.text}")
    if response.has_audio and response.audio_data:
        print(f"音频数据: {len(response.audio_data)} 字节, 采样率: {response.sample_rate}Hz")
    if response.error:
        print(f"错误响应: {response.text}")


def websocket_example():
    """WebSocket连接示例"""
    print("=== WebSocket连接示例 ===")
    
    # 创建WebSocket配置
    config = ConnectionConfig(
        hostname="localhost",
        port=8080,
        connection_mode="websocket",
        timeout=10
    )
    
    # 创建连接管理器
    manager = ConnectionManager(config)
    manager.set_status_callback(status_callback)
    manager.set_response_callback(response_callback)
    
    try:
        # 尝试连接（这会失败，因为没有实际的服务器）
        print("尝试连接WebSocket服务器...")
        success = manager.connect()
        
        if success:
            print("连接成功！")
            
            # 发送测试消息
            manager.send_text("你好，服务器！")
            
            # 等待响应
            time.sleep(1)
            response = manager.receive_response()
            if response:
                print(f"收到响应: {response.text}")
            else:
                print("没有收到响应")
                
        else:
            print("连接失败（预期结果，因为没有实际服务器）")
            
    except Exception as e:
        print(f"连接过程中发生错误: {e}")
        
    finally:
        # 断开连接
        manager.disconnect()
        print("连接已断开")


def ssh_example():
    """SSH连接示例"""
    print("\n=== SSH连接示例 ===")
    
    # 创建SSH配置
    config = ConnectionConfig(
        hostname="localhost",
        port=22,
        connection_mode="ssh",
        username="testuser",
        auth_method="key",
        timeout=10
    )
    
    # 创建连接管理器
    manager = ConnectionManager(config)
    manager.set_status_callback(status_callback)
    manager.set_response_callback(response_callback)
    
    try:
        # 尝试连接（这会失败，因为没有配置SSH服务器）
        print("尝试连接SSH服务器...")
        success = manager.connect()
        
        if success:
            print("SSH连接成功！")
            
            # 发送测试消息
            manager.send_text("SSH测试消息")
            
        else:
            print("SSH连接失败（预期结果，因为没有配置SSH服务器）")
            
    except Exception as e:
        print(f"SSH连接过程中发生错误: {e}")
        
    finally:
        # 断开连接
        manager.disconnect()
        print("SSH连接已断开")


def response_handler_example():
    """响应处理器示例"""
    print("\n=== 响应处理器示例 ===")
    
    from .response_handler import ResponseHandler
    
    # 创建响应处理器
    handler = ResponseHandler()
    
    def text_callback(response):
        print(f"文本响应: {response.text}")
    
    def audio_callback(response):
        print(f"音频响应: {response.text}, 音频大小: {len(response.audio_data) if response.audio_data else 0} 字节")
    
    def error_callback(response):
        print(f"错误响应: {response.text}")
    
    # 设置回调
    handler.set_text_callback(text_callback)
    handler.set_audio_callback(audio_callback)
    handler.set_error_callback(error_callback)
    
    # 模拟处理各种响应
    print("处理文本响应...")
    text_response = {
        "type": "text_response",
        "text": "这是一个文本响应",
        "has_audio": False
    }
    handler.process_raw_response(text_response)
    
    print("处理错误响应...")
    error_response = {
        "type": "error",
        "message": "这是一个错误消息"
    }
    handler.process_raw_response(error_response)
    
    print("处理音频响应...")
    import base64
    test_audio = b"fake_audio_data"
    audio_response = {
        "type": "audio_response",
        "text": "这是带音频的响应",
        "has_audio": True,
        "audio_data": base64.b64encode(test_audio).decode(),
        "sample_rate": 16000
    }
    handler.process_raw_response(audio_response)
    
    # 显示统计信息
    stats = handler.get_statistics()
    print(f"处理统计: {stats}")


def main():
    """主函数"""
    print("连接管理器使用示例")
    print("=" * 50)
    
    # WebSocket示例
    websocket_example()
    
    # SSH示例
    ssh_example()
    
    # 响应处理器示例
    response_handler_example()
    
    print("\n示例完成！")


if __name__ == "__main__":
    main()