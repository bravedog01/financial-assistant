"""
学校财务智能助手 Agent
核心功能：缴费对账、支出管理、收支分析
"""
import os
import json
from typing import Annotated
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from langgraph.graph import MessagesState
from langgraph.graph.message import add_messages
from langchain_core.messages import AnyMessage
from coze_coding_utils.runtime_ctx.context import default_headers
from storage.memory.memory_saver import get_memory_saver

# 导入支出管理工具
from tools.expense_tools import (
    add_expense_record,
    query_expenses,
    get_monthly_expense_summary,
    compare_expenses_by_period,
    export_expense_report
)

# 导入缴费管理工具
from tools.payment_tools import (
    parse_class_payment_excel,
    parse_bank_transaction_excel,
    query_student_database,
    query_unpaid_students,
    reconcile_payments,
    generate_payment_report,
    generate_collection_notice,
    add_manual_payment_record,
    batch_import_manual_payments,
    query_manual_payments,
    merge_all_payments,
    update_payment_student_numbers
)

# 导入文件上传工具
from tools.file_upload_tools import (
    upload_payment_file,
    upload_and_reconcile
)

# 导入模拟数据生成工具
from tools.demo_data_generator import (
    generate_demo_students,
    generate_demo_payments,
    generate_demo_payment_files,
    generate_demo_csv_files,
    clear_demo_data
)

# 导入统一对账工具
from tools.unified_reconciliation_tools import (
    import_bank_statements,
    upload_alipay_screenshot,
    import_system_payment_records,
    record_pos_payment,
    record_cash_payment,
    execute_reconciliation,
    query_reconciliation_status,
    export_reconciliation_report
)

# 导入演示专用工具（核心功能）
from tools.demo_tools import (
    recognize_alipay_screenshot,
    query_alipay_records,
    analyze_income_expense,
    add_expense_record,
    import_expense_excel,
    execute_reconciliation_v2,
    export_reminder_notices,
    send_feishu_reminder,
    batch_send_feishu_reminders,
    search_and_record_payment,
    confirm_student_and_record,
    upload_and_recognize_file
)

LLM_CONFIG = "config/agent_llm_config.json"

# 默认保留最近 20 轮对话 (40 条消息)
MAX_MESSAGES = 40


def _windowed_messages(old, new):
    """滑动窗口: 只保留最近 MAX_MESSAGES 条消息"""
    return add_messages(old, new)[-MAX_MESSAGES:]  # type: ignore


class AgentState(MessagesState):
    messages: Annotated[list[AnyMessage], _windowed_messages]


def build_agent(ctx=None):
    """构建学校财务智能助手 Agent"""
    
    workspace_path = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    config_path = os.path.join(workspace_path, LLM_CONFIG)

    with open(config_path, 'r', encoding='utf-8') as f:
        cfg = json.load(f)

    # 从配置文件读取模型配置
    model_config = cfg.get('config', {})
    model_name = model_config.get('model')
    
    # 使用 Coze 集成 API
    api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
    base_url = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL", "https://integration.coze.cn/api/v3")

    llm = ChatOpenAI(
        model=model_name,
        api_key=api_key,
        base_url=base_url,
        temperature=model_config.get('temperature', 0.7),
        streaming=True,
        timeout=model_config.get('timeout', 600),
        extra_body={
            "thinking": {
                "type": model_config.get('thinking', 'disabled')
            }
        } if 'thinking' in model_config else {},
        default_headers=default_headers(ctx) if ctx else {}
    )

    # 准备工具列表（核心演示功能）
    tools = [
        # 支出管理工具
        add_expense_record,
        query_expenses,
        get_monthly_expense_summary,
        compare_expenses_by_period,
        export_expense_report,
        # 缴费管理工具
        parse_class_payment_excel,
        parse_bank_transaction_excel,
        query_student_database,
        query_unpaid_students,
        reconcile_payments,
        generate_payment_report,
        generate_collection_notice,
        # 人工缴费管理工具
        add_manual_payment_record,
        batch_import_manual_payments,
        query_manual_payments,
        merge_all_payments,
        update_payment_student_numbers,
        # 文件上传工具
        upload_payment_file,
        upload_and_reconcile,
        # 模拟数据生成工具
        generate_demo_students,
        generate_demo_payments,
        generate_demo_payment_files,
        generate_demo_csv_files,
        clear_demo_data,
        # 统一对账工具（银行流水为基准）
        import_bank_statements,
        upload_alipay_screenshot,
        import_system_payment_records,
        record_pos_payment,
        record_cash_payment,
        execute_reconciliation,
        query_reconciliation_status,
        export_reconciliation_report,
        # 演示专用工具（核心功能）
        recognize_alipay_screenshot,
        query_alipay_records,
        analyze_income_expense,
        import_expense_excel,
        execute_reconciliation_v2,
        export_reminder_notices,
        send_feishu_reminder,
        batch_send_feishu_reminders,
        # 智能缴费录入工具（从备注提取姓名匹配数据库）
        search_and_record_payment,
        confirm_student_and_record,
        # 统一文件上传识别入口
        upload_and_recognize_file,
    ]
    
    return create_agent(
        model=llm,
        system_prompt=cfg.get("sp"),
        tools=tools,
        checkpointer=get_memory_saver(),
        state_schema=AgentState,
    )


if __name__ == "__main__":
    # 测试Agent
    agent = build_agent()
    
    from langchain_core.messages import HumanMessage
    
    # 测试查询城市分级
    result = agent.invoke({
        "messages": [HumanMessage(content="查询北京的城市分级")]
    })
    
    print(result["messages"][-1].content)
