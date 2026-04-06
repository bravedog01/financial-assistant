"""
学校财务智能助手 - 前端界面
基于 Streamlit 构建
"""
import streamlit as st
import requests
import json
import os
from datetime import datetime
from typing import Optional, Dict, Any
import pandas as pd

# 页面配置
st.set_page_config(
    page_title="学校财务智能助手",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 配置
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
SESSION_ID = "default_session"

# 初始化session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "uploaded_files" not in st.session_state:
    st.session_state.uploaded_files = []


def call_agent_api(message: str, files: Optional[list] = None) -> Dict[str, Any]:
    """
    调用Agent API
    
    Args:
        message: 用户消息
        files: 上传的文件列表
    
    Returns:
        API响应
    """
    try:
        # 构建请求
        url = f"{API_BASE_URL}/chat"
        
        data = {
            "message": message,
            "session_id": SESSION_ID
        }
        
        # 如果有文件，先上传文件
        file_urls = []
        if files:
            for file in files:
                # 上传文件到服务器
                upload_url = f"{API_BASE_URL}/upload"
                files_data = {"file": (file.name, file.getvalue(), file.type)}
                upload_response = requests.post(upload_url, files=files_data)
                
                if upload_response.status_code == 200:
                    file_info = upload_response.json()
                    file_urls.append({
                        "url": file_info.get("url"),
                        "filename": file.name,
                        "file_type": file.type
                    })
        
        if file_urls:
            data["files"] = file_urls
        
        # 发送消息
        response = requests.post(url, json=data, timeout=300)
        
        if response.status_code == 200:
            return response.json()
        else:
            return {
                "status": "error",
                "message": f"请求失败: {response.status_code} - {response.text}"
            }
    
    except requests.exceptions.Timeout:
        return {
            "status": "error",
            "message": "请求超时，请稍后重试"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"系统错误: {str(e)}"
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
            if "download_url" in message:
                st.markdown(f"📥 [下载文件]({message['download_url']})")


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
        if st.button("📊 查询班级缴费情况", use_container_width=True):
            st.session_state.quick_action = "query_class"
        
        if st.button("📈 生成对账报告", use_container_width=True):
            st.session_state.quick_action = "reconciliation"
        
        if st.button("💰 录入人工缴费", use_container_width=True):
            st.session_state.quick_action = "add_payment"
        
        if st.button("📤 导出未缴费学生", use_container_width=True):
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
            - "生成对账报告，电子支付文件是xxx.xlsx"
            - "张三人工缴费学费5000元"
            """)
        
        # 清空对话
        if st.button("🗑️ 清空对话", use_container_width=True):
            st.session_state.messages = []
            st.rerun()
    
    # 主内容区
    # 显示历史消息
    for message in st.session_state.messages:
        render_message(message)
    
    # 处理快捷操作
    if "quick_action" in st.session_state:
        action = st.session_state.quick_action
        del st.session_state.quick_action
        
        if action == "query_class":
            with st.chat_message("user", avatar="👤"):
                st.markdown("请输入班级名称查询缴费情况")
            with st.chat_message("assistant", avatar="💰"):
                class_name = st.text_input("班级名称", placeholder="例如：一年级三班")
                if st.button("查询") and class_name:
                    response = call_agent_api(f"查询{class_name}的缴费情况")
                    st.markdown(response.get("message", response.get("response", "查询失败")))
        
        elif action == "reconciliation":
            with st.chat_message("user", avatar="👤"):
                st.markdown("生成对账报告")
            with st.chat_message("assistant", avatar="💰"):
                st.info("请上传电子支付和人工缴费文件，然后发送消息：生成对账报告")
        
        elif action == "add_payment":
            with st.chat_message("user", avatar="👤"):
                st.markdown("录入人工缴费")
            with st.chat_message("assistant", avatar="💰"):
                col1, col2 = st.columns(2)
                with col1:
                    student_name = st.text_input("学生姓名")
                    amount = st.number_input("缴费金额", min_value=0.0)
                with col2:
                    class_name = st.text_input("班级名称")
                    fee_type = st.selectbox("费用类型", ["学费", "住宿费", "餐费", "教材费"])
                
                payment_method = st.selectbox("缴费方式", ["现金", "微信", "支付宝", "银行转账"])
                payment_date = st.date_input("缴费日期")
                
                if st.button("提交") and student_name and amount > 0:
                    message = f"{class_name}{student_name}人工缴费{fee_type}{amount}元，缴费方式：{payment_method}，日期：{payment_date}"
                    response = call_agent_api(message)
                    st.markdown(response.get("message", response.get("response", "提交失败")))
        
        elif action == "export_unpaid":
            with st.chat_message("user", avatar="👤"):
                st.markdown("导出未缴费学生清单")
            with st.chat_message("assistant", avatar="💰"):
                grade = st.selectbox("选择年级", ["全部", "一年级", "二年级", "三年级", "四年级", "五年级", "六年级"])
                if st.button("导出"):
                    grade_text = grade if grade != "全部" else ""
                    response = call_agent_api(f"导出{grade_text}未缴费学生清单")
                    st.markdown(response.get("message", response.get("response", "导出失败")))
                    
                    if "download_url" in response:
                        st.markdown(f"📥 [下载未缴费学生清单]({response['download_url']})")
        
        elif action == "update_student_no":
            with st.chat_message("user", avatar="👤"):
                st.markdown("更新学号")
            with st.chat_message("assistant", avatar="💰"):
                class_name = st.text_input("班级名称", placeholder="例如：一年级三班")
                if st.button("更新") and class_name:
                    response = call_agent_api(f"更新{class_name}的学号，确保缴费记录和学生信息一致。如果有不在学生表中的缴费学生，请将他们添加到学生表中。")
                    st.markdown(response.get("message", response.get("response", "更新失败")))
    
    # 聊天输入
    if prompt := st.chat_input("输入消息..."):
        # 显示用户消息
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="👤"):
            st.markdown(prompt)
        
        # 调用API
        with st.chat_message("assistant", avatar="💰"):
            with st.spinner("处理中..."):
                response = call_agent_api(prompt, uploaded_files)
                
                # 显示响应
                content = response.get("message", response.get("response", "抱歉，处理失败"))
                st.markdown(content)
                
                # 如果有下载链接
                if "download_url" in response:
                    st.markdown(f"📥 [下载文件]({response['download_url']})")
                
                # 保存到消息历史
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": content,
                    "download_url": response.get("download_url")
                })


if __name__ == "__main__":
    main()
