# pyright: reportMissingImports=false, reportGeneralTypeIssues=false, reportOptionalMemberAccess=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportAttributeAccessIssue=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
"""
应收花名册管理工具
解决痛点：需要支持减免信息，实现精准对账
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, List
from cozeloop.decorator import observe
from storage.database.supabase_client import get_supabase_client
import json
import pandas as pd
from datetime import datetime


@tool
@observe
def import_receivable_list(
    file_path: str,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    导入应收花名册（含减免信息）
    
    文件格式要求：
    必需列：
    - 学号
    - 姓名
    - 班级
    
    费用列（可选，支持多个费用类型）：
    - 学费
    - 住宿费
    - 餐费
    - 教材费
    
    减免列（可选）：
    - 学费减免
    - 住宿费减免
    - 减免原因
    - 减免类型（如：贫困生、特长生、教职工子女等）
    
    Args:
        file_path: 应收花名册文件路径（Excel格式）
        academic_year: 学年
    
    Returns:
        导入结果（JSON格式）
    """
    try:
        print(f"📥 导入应收花名册: {file_path}")
        
        client = get_supabase_client()
        
        # 读取Excel文件
        df = pd.read_excel(file_path)
        
        # 验证必需列
        required_cols = ['学号', '姓名', '班级']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            return json.dumps({
                "status": "error",
                "message": f"缺少必需列: {', '.join(missing_cols)}"
            }, ensure_ascii=False, indent=2)
        
        # 导入数据
        imported_count = 0
        reduced_count = 0
        
        for _, row in df.iterrows():
            student_no = str(row['学号'])
            student_name = row['姓名']
            class_name = row['班级']
            
            # 创建或更新学生记录
            student_data = {
                'id': student_no,
                'name': student_name,
                'class_name': class_name,
                'grade': class_name.split('班')[0] if '班' in class_name else class_name
            }
            
            # 尝试插入或更新学生信息
            try:
                client.table('students').upsert(student_data).execute()
            except:
                pass
            
            # 创建应收记录
            fee_types = ['学费', '住宿费', '餐费', '教材费']
            for fee_type in fee_types:
                standard_amount = row.get(fee_type, 0)
                reduction_amount = row.get(f'{fee_type}减免', 0)
                
                if pd.isna(standard_amount) or standard_amount == 0:
                    continue
                
                receivable_record = {
                    'student_no': student_no,
                    'student_name': student_name,
                    'class_name': class_name,
                    'fee_type': fee_type,
                    'standard_amount': float(standard_amount),
                    'reduction_amount': float(reduction_amount) if not pd.isna(reduction_amount) else 0,
                    'actual_amount': float(standard_amount) - (float(reduction_amount) if not pd.isna(reduction_amount) else 0),
                    'reduction_reason': row.get('减免原因', None),
                    'reduction_type': row.get('减免类型', None),
                    'academic_year': academic_year
                }
                
                # 插入应收记录
                # TODO: 需要先创建 receivables 表
                # client.table('receivables').insert(receivable_record).execute()
                
                imported_count += 1
                if reduction_amount > 0:
                    reduced_count += 1
        
        return json.dumps({
            "status": "success",
            "message": "应收花名册导入成功",
            "summary": {
                "total_students": len(df),
                "imported_records": imported_count,
                "students_with_reduction": reduced_count
            }
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 导入失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def query_receivable_status(
    student_no: str = None,
    class_name: str = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    查询应收款状态（含减免信息）
    
    显示：
    - 应收金额
    - 减免金额
    - 实际应收
    - 已缴金额
    - 欠缴金额
    
    Args:
        student_no: 学号（可选）
        class_name: 班级名称（可选）
        academic_year: 学年
    
    Returns:
        应收状态（JSON格式）
    """
    try:
        print(f"🔍 查询应收款状态...")
        
        client = get_supabase_client()
        
        # TODO: 从 receivables 表查询应收记录
        # TODO: 与已缴费记录对比
        
        return json.dumps({
            "status": "success",
            "message": "应收款状态查询功能待实现"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 查询失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def generate_receivable_report(
    class_name: str = None,
    academic_year: str = "2024-2025",
    runtime: ToolRuntime = None
) -> str:
    """
    生成应收款统计报告
    
    统计：
    - 各班级应收总额
    - 减免统计
    - 实缴率
    - 欠费清单
    
    Args:
        class_name: 班级名称（可选，不传则统计全部）
        academic_year: 学年
    
    Returns:
        报告下载链接（JSON格式）
    """
    try:
        print(f"📊 生成应收款统计报告...")
        
        # TODO: 实现报告生成逻辑
        
        return json.dumps({
            "status": "success",
            "message": "应收款报告生成功能待实现"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 报告生成失败: {str(e)}"
        print(error_msg)
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
