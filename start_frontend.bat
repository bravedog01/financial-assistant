@echo off
chcp 65001 >nul
REM 学校财务智能助手 - 前端启动脚本

echo ================================
echo   学校财务智能助手 - 前端界面
echo ================================
echo.

REM 设置环境变量
set PYTHONPATH=%cd%\src;%PYTHONPATH%

REM 检查是否安装了streamlit
streamlit --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到 streamlit，正在安装...
    pip install streamlit
)

echo ✅ 启动前端界面...
echo 📍 访问地址: http://localhost:8501
echo.
echo 💡 提示:
echo    - 按 Ctrl+C 停止服务
echo    - 首次启动需要初始化，可能需要几秒钟
echo.

REM 启动Streamlit应用
cd frontend
streamlit run app_standalone.py --server.port=8501 --server.address=localhost
