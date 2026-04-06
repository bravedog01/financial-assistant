"""
学校财务智能助手 - 本地前端界面（独立版）
无需API服务，直接调用Agent

运行方式：
streamlit run app_standalone.py
"""
import streamlit as st
import sys
import os
import json
import tempfile
from datetime import datetime
from typing import Optional, Dict, Any, List
import pandas as pd

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(project_root, "src"))

# 导入Agent
from agents.agent import build_agent
from langchain_core.messages import HumanMessage, AIMessage

# 页面配置
st.set_page_config(
    page_title="学校财务智能助手",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 配置
SESSION_ID = "default_session"

# 初始化session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "agent" not in st.session_state:
    # 构建Agent（只构建一次）
    with st.spinner("初始化助手..."):
        st.session_state.agent = build_agent()
if "config" not in st.session_state:
    st.session_state.config = {"configurable": {"thread_id": SESSION_ID}}


def save_uploaded_file(uploaded_file) -> str:
    """
    保存上传的文件到临时目录
    
    Args:
        uploaded_file: Streamlit上传的文件对象
    
    Returns:
        文件路径
    """
    # 创建临时文件
    temp_dir = tempfile.gettempdir()
    file_path = os.path.join(temp_dir, uploaded_file.name)
    
    # 写入文件
    with open(file_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    
    return file_path


def call_agent(message: str, files: Optional[List] = None) -> Dict[str, Any]:
    """
    调用Agent处理消息
    
    Args:
        message: 用户消息
        files: 上传的文件列表
    
    Returns:
        Agent响应
    """
    try:
        agent = st.session_state.agent
        config = st.session_state.config
        
        # 构建完整消息
        full_message = message
        
        if files:
            file_info = []
            for file in files:
                file_path = save_uploaded_file(file)
                file_info.append(f"文件：{file.name}，路径：{file_path}")
            
            full_message = f"{message}\n\n上传的文件：\n" + "\n".join(file_info)
        
        # 调用Agent
        inputs = {"messages": [HumanMessage(content=full_message)]}
        
        # 流式处理
        response_text = ""
        for output in agent.stream(inputs, config=config):
            # 获取最后一条AI消息
            if "agent" in output:
                messages = output["agent"]["messages"]
                if messages:
                    last_message = messages[-1]
                    if hasattr(last_message, "content"):
                        response_text = last_message.content
        
        # 提取下载链接
        download_url = None
        if "download_url" in response_text or "下载" in response_text:
            # 尝试从响应中提取URL
            import re
            url_pattern = r'https?://[^\s\)]+\.(?:xlsx|pdf|csv)'
            urls = re.findall(url_pattern, response_text)
            if urls:
                download_url = urls[0]
        
        return {
            "status": "success",
            "message": response_text,
            "download_url": download_url
        }
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            "status": "error",
            "message": f"处理失败: {str(e)}"
        }


def render_message(message: Dict[str, Any]):
    """
    渲染消息
    
    Args:
        message: 消息内容
    """
    role = message.get("role", "user")
    content = message.get("content", "")
    
    if role == "user":
        with st.chat_message("user", avatar="👤"):
            st.markdown(content)
    else:
        with st.chat_message("assistant", avatar="💰"):
            st.markdown(content)
            
            # 如果有文件下载链接
            if "download_url" in message and message["download_url"]:
                st.markdown(f"📥 [下载文件]({message['download_url']})")


def show_quick_action_form(action: str):
    """显示快捷操作表单"""
    
    if action == "query_class":
        st.markdown("### 📊 查询班级缴费情况")
        col1, col2 = st.columns([2, 1])
        with col1:
            class_name = st.text_input("班级名称", placeholder="例如：一年级三班", key="query_class_name")
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("查询", key="query_class_btn", use_container_width=True):
                if class_name:
                    return f"查询{class_name}的缴费情况"
                else:
                    st.error("请输入班级名称")
    
    elif action == "reconciliation":
        st.markdown("### 📈 生成对账报告")
        st.info("请在左侧上传电子支付和人工缴费文件，然后在下方输入消息发送")
        col1, col2 = st.columns(2)
        with col1:
            electronic_file = st.text_input("电子支付文件名", placeholder="例如：班级收费汇总.xlsx", key="recon_electronic")
        with col2:
            manual_file = st.text_input("人工缴费文件名（可选）", placeholder="例如：人工缴费记录.xlsx", key="recon_manual")
        
        if st.button("生成报告", key="recon_btn"):
            if electronic_file:
                msg = f"生成对账报告，电子支付文件是{electronic_file}"
                if manual_file:
                    msg += f"，人工缴费文件是{manual_file}"
                return msg
            else:
                st.error("请输入电子支付文件名")
    
    elif action == "add_payment":
        st.markdown("### 💰 录入人工缴费")
        col1, col2 = st.columns(2)
        with col1:
            class_name = st.text_input("班级名称", placeholder="一年级三班", key="add_class")
            fee_type = st.selectbox("费用类型", ["学费", "住宿费", "餐费", "教材费"], key="add_fee")
        with col2:
            student_name = st.text_input("学生姓名", placeholder="张三", key="add_name")
            amount = st.number_input("缴费金额（元）", min_value=0.0, step=100.0, key="add_amount")
        
        col3, col4 = st.columns(2)
        with col3:
            payment_method = st.selectbox("缴费方式", ["现金", "微信", "支付宝", "银行转账"], key="add_method")
        with col4:
            payment_date = st.date_input("缴费日期", key="add_date")
        
        if st.button("提交", key="add_btn"):
            if student_name and amount > 0:
                return f"{class_name}{student_name}人工缴费{fee_type}{amount}元，缴费方式：{payment_method}，日期：{payment_date}"
            else:
                st.error("请填写学生姓名和缴费金额")
    
    elif action == "export_unpaid":
        st.markdown("### 📤 导出未缴费学生清单")
        col1, col2 = st.columns([2, 1])
        with col1:
            grade = st.selectbox("选择年级", ["全部年级", "一年级", "二年级", "三年级", "四年级", "五年级", "六年级"], key="export_grade")
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("导出", key="export_btn"):
                grade_text = grade if grade != "全部年级" else ""
                return f"导出{grade_text}未缴费学生清单"
    
    elif action == "update_student_no":
        st.markdown("### 🔄 更新学号")
        st.info("此功能会自动更新缴费记录中的学号，并将不在学生表中的学生添加到学生表")
        col1, col2 = st.columns([2, 1])
        with col1:
            class_name = st.text_input("班级名称", placeholder="一年级三班", key="update_class")
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("更新", key="update_btn"):
                if class_name:
                    return f"更新{class_name}的学号，确保缴费记录和学生信息一致。如果有不在学生表中的缴费学生，请将他们添加到学生表中。"
                else:
                    st.error("请输入班级名称")
    
    return None


def main():
    """主函数"""
    # 标题
    st.title("🏫 学校财务智能助手")
    st.markdown("---")
    
    # 侧边栏
    with st.sidebar:
        st.header("📋 功能导航")
        
        # 快捷操作
        st.subheader("快捷操作")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("📊 班级查询", use_container_width=True):
                st.session_state.quick_action = "query_class"
            if st.button("💰 录入缴费", use_container_width=True):
                st.session_state.quick_action = "add_payment"
        with col2:
            if st.button("📈 对账报告", use_container_width=True):
                st.session_state.quick_action = "reconciliation"
            if st.button("📤 导出欠费", use_container_width=True):
                st.session_state.quick_action = "export_unpaid"
        
        if st.button("🔄 更新学号", use_container_width=True):
            st.session_state.quick_action = "update_student_no"
        
        st.markdown("---")
        
        # 文件上传区
        st.subheader("📁 文件上传")
        uploaded_files = st.file_uploader(
            "上传缴费文件或发票图片",
            type=["xlsx", "xls", "csv", "jpg", "jpeg", "png", "pdf"],
            accept_multiple_files=True,
            help="支持Excel、CSV、图片格式"
        )
        
        if uploaded_files:
            st.success(f"已上传 {len(uploaded_files)} 个文件")
            with st.expander("查看文件列表"):
                for file in uploaded_files:
                    st.text(f"📎 {file.name}")
        
        st.markdown("---")
        
        # 帮助信息
        st.subheader("❓ 使用帮助")
        with st.expander("查看帮助"):
            st.markdown("""
            **支持的功能：**
            - ✅ 发票审核：上传发票图片，自动识别和验真
            - ✅ 缴费查询：查询班级或学生的缴费情况
            - ✅ 对账报告：生成完整的对账分析报告
            - ✅ 文件上传：上传Excel/CSV缴费文件
            - ✅ 学号更新：自动更新学号格式
            
            **示例对话：**
            - "查询一年级三班的缴费情况"
            - "生成对账报告"
            - "张三人工缴费学费5000元"
            """)
        
        # 清空对话
        if st.button("🗑️ 清空对话", use_container_width=True):
            st.session_state.messages = []
            st.rerun()
    
    # 主内容区
    # 创建标签页
    tab1, tab2 = st.tabs(["💬 智能对话", "⚡ 快捷操作"])
    
    with tab1:
        # 显示历史消息
        for message in st.session_state.messages:
            render_message(message)
        
        # 聊天输入
        if prompt := st.chat_input("输入消息..."):
            # 显示用户消息
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user", avatar="👤"):
                st.markdown(prompt)
            
            # 调用Agent
            with st.chat_message("assistant", avatar="💰"):
                with st.spinner("处理中..."):
                    response = call_agent(prompt, uploaded_files)
                    
                    # 显示响应
                    content = response.get("message", "抱歉，处理失败")
                    st.markdown(content)
                    
                    # 如果有下载链接
                    if response.get("download_url"):
                        st.markdown(f"📥 [下载文件]({response['download_url']})")
                    
                    # 保存到消息历史
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": content,
                        "download_url": response.get("download_url")
                    })
    
    with tab2:
        # 显示快捷操作表单
        if "quick_action" not in st.session_state:
            st.info("👈 请在左侧选择一个快捷操作")
        else:
            action = st.session_state.quick_action
            message = show_quick_action_form(action)
            
            if message:
                # 清除快捷操作状态
                del st.session_state.quick_action
                
                # 切换到对话标签页并执行
                st.session_state.messages.append({"role": "user", "content": message})
                
                with st.spinner("处理中..."):
                    response = call_agent(message, uploaded_files)
                    
                    # 保存响应
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response.get("message", "处理失败"),
                        "download_url": response.get("download_url")
                    })
                
                st.rerun()


if __name__ == "__main__":
    main()
