# CLI语音客户端安装指南

## 系统要求

### 最低系统要求
- **操作系统**: Windows 10+, macOS 10.14+, Ubuntu 18.04+
- **Python版本**: Python 3.8 或更高版本
- **内存**: 至少 2GB RAM
- **存储空间**: 至少 1GB 可用空间
- **音频设备**: 麦克风和扬声器/耳机

### 推荐系统配置
- **内存**: 4GB+ RAM
- **处理器**: 多核CPU (推荐4核心以上)
- **音频设备**: 高质量USB麦克风
- **网络**: 稳定的互联网连接

## 安装步骤

### 1. 安装Python

#### Windows
1. 访问 [Python官网](https://www.python.org/downloads/)
2. 下载Python 3.8+版本
3. 运行安装程序，确保勾选"Add Python to PATH"
4. 验证安装：
   ```cmd
   python --version
   pip --version
   ```

#### macOS
使用Homebrew安装：
```bash
# 安装Homebrew (如果未安装)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 安装Python
brew install python@3.9

# 验证安装
python3 --version
pip3 --version
```

#### Linux (Ubuntu/Debian)
```bash
# 更新包列表
sudo apt update

# 安装Python和pip
sudo apt install python3 python3-pip python3-venv

# 验证安装
python3 --version
pip3 --version
```

### 2. 克隆项目

```bash
git clone https://github.com/example/cli-voice-client.git
cd cli-voice-client
```

### 3. 创建虚拟环境

#### Windows
```cmd
python -m venv venv
venv\Scripts\activate
```

#### macOS/Linux
```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. 安装依赖

```bash
pip install -r requirements.txt
```

### 5. 安装音频依赖

#### Windows
```cmd
# 安装Windows音频库
pip install pyaudio
```

如果遇到编译错误，可以使用预编译版本：
```cmd
pip install pipwin
pipwin install pyaudio
```

#### macOS
```bash
# 安装系统依赖
brew install portaudio

# 安装Python音频库
pip install pyaudio
```

#### Linux
```bash
# 安装系统依赖
sudo apt install portaudio19-dev python3-pyaudio

# 安装Python音频库
pip install pyaudio
```

### 6. 验证安装

运行测试命令验证安装：
```bash
python -m cli_client.main --help
```

如果看到帮助信息，说明安装成功。

## 首次配置

### 1. 运行初始化

```bash
python -m cli_client.main --init
```

这将创建必要的目录结构：
- `configs/` - 配置文件目录
- `logs/` - 日志文件目录
- `conversation/` - 对话历史目录

### 2. 配置音频设备

首次运行时，程序会自动检测音频设备：

```bash
python -m cli_client.main
```

按照提示选择：
1. 输入设备（麦克风）
2. 输出设备（扬声器）
3. 测试音频设备

### 3. 配置服务器连接

编辑 `configs/connection_config.json`：

```json
{
  "hostname": "your-server.com",
  "port": 8080,
  "connection_mode": "websocket",
  "timeout": 30,
  "retry_attempts": 3,
  "retry_delay": 5
}
```

### 4. 测试连接

```bash
python -m cli_client.main --test-connection
```

## 高级安装选项

### 开发模式安装

如果您需要修改代码或贡献开发：

```bash
# 克隆开发分支
git clone -b develop https://github.com/example/cli-voice-client.git

# 安装开发依赖
pip install -r requirements-dev.txt

# 安装为可编辑包
pip install -e .
```

### Docker安装

使用Docker运行（需要音频设备支持）：

```bash
# 构建镜像
docker build -t cli-voice-client .

# 运行容器（Linux）
docker run -it --device /dev/snd cli-voice-client

# 运行容器（macOS）
docker run -it -v /tmp/.X11-unix:/tmp/.X11-unix cli-voice-client
```

### 系统服务安装

#### Linux systemd服务

创建服务文件 `/etc/systemd/system/cli-voice-client.service`：

```ini
[Unit]
Description=CLI Voice Client
After=network.target

[Service]
Type=simple
User=your-username
WorkingDirectory=/path/to/cli-voice-client
ExecStart=/path/to/venv/bin/python -m cli_client.main
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启用服务：
```bash
sudo systemctl enable cli-voice-client
sudo systemctl start cli-voice-client
```

## 故障排除

### 常见安装问题

#### 1. PyAudio安装失败

**Windows错误**: `Microsoft Visual C++ 14.0 is required`
```cmd
# 解决方案1: 安装Visual Studio Build Tools
# 下载并安装: https://visualstudio.microsoft.com/visual-cpp-build-tools/

# 解决方案2: 使用预编译版本
pip install pipwin
pipwin install pyaudio
```

**macOS错误**: `portaudio.h not found`
```bash
# 安装portaudio
brew install portaudio

# 重新安装pyaudio
pip uninstall pyaudio
pip install pyaudio
```

**Linux错误**: `portaudio.h: No such file or directory`
```bash
# Ubuntu/Debian
sudo apt install portaudio19-dev

# CentOS/RHEL
sudo yum install portaudio-devel

# 重新安装pyaudio
pip uninstall pyaudio
pip install pyaudio
```

#### 2. 权限问题

**Linux音频设备权限**:
```bash
# 将用户添加到audio组
sudo usermod -a -G audio $USER

# 重新登录或重启
```

**macOS麦克风权限**:
1. 系统偏好设置 > 安全性与隐私 > 隐私
2. 选择"麦克风"
3. 勾选终端应用程序

#### 3. 网络连接问题

检查防火墙设置：
```bash
# Linux (ufw)
sudo ufw allow 8080

# Windows防火墙
# 通过控制面板添加程序例外
```

#### 4. 依赖冲突

清理并重新安装：
```bash
# 删除虚拟环境
rm -rf venv

# 重新创建
python -m venv venv
source venv/bin/activate  # Linux/macOS
# 或 venv\Scripts\activate  # Windows

# 重新安装
pip install -r requirements.txt
```

### 日志分析

查看安装和运行日志：
```bash
# 查看主日志
tail -f logs/cli_voice_client.log

# 查看错误日志
tail -f logs/cli_voice_client_error.log

# 查看特定模块日志
tail -f logs/audio.log
```

## 卸载

### 完全卸载

```bash
# 停止服务（如果安装了）
sudo systemctl stop cli-voice-client
sudo systemctl disable cli-voice-client

# 删除项目目录
rm -rf /path/to/cli-voice-client

# 删除虚拟环境
rm -rf venv

# 删除配置文件（可选）
rm -rf ~/.cli-voice-client
```

### 保留配置卸载

```bash
# 只删除程序文件，保留配置
rm -rf cli_client/
rm requirements.txt
rm setup.py
```

## 更新

### 更新到最新版本

```bash
# 拉取最新代码
git pull origin main

# 更新依赖
pip install -r requirements.txt --upgrade

# 重启服务
sudo systemctl restart cli-voice-client
```

### 版本回滚

```bash
# 查看版本历史
git log --oneline

# 回滚到特定版本
git checkout <commit-hash>

# 重新安装依赖
pip install -r requirements.txt
```

## 技术支持

如果遇到安装问题：

1. 查看 [故障排除文档](TROUBLESHOOTING.md)
2. 搜索 [GitHub Issues](https://github.com/example/cli-voice-client/issues)
3. 提交新的Issue并包含：
   - 操作系统和版本
   - Python版本
   - 错误信息和日志
   - 安装步骤