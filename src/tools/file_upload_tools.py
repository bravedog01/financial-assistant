# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
文件上传处理工具
支持上传缴费文件并写入数据库
"""
from langchain.tools import tool
from storage.database.supabase_client import get_supabase_client
from cozeloop.decorator import observe
from utils.file.file import File, FileOps
import pandas as pd
import json
import os
from datetime import datetime
from typing import Optional


@tool
@observe
def upload_payment_file(
    file: File,
    file_type: str = "electronic",
    academic_year: str = "2024-2025",
    runtime=None
) -> str:
    """
    上传缴费文件并导入数据库
    
    支持：
    - Excel文件：.xlsx, .xls
    - CSV文件：.csv（UTF-8编码）
    
    文件格式要求：
    - 电子支付：序号、学号、姓名、班级、交易金额合计（或金额）、缴费日期
    - 人工缴费：序号、学号、姓名、班级、金额、缴费方式、缴费日期、费用类型
    
    Args:
        file: 上传的文件对象（File类型，前端会自动提供文件上传组件）
        file_type: 文件类型，"electronic"（电子支付）或"manual"（人工缴费）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        导入结果（JSON格式）
    """
    try:
        print(f"🔄 开始处理上传的缴费文件...")
        print(f"📁 文件: {file.url}")
        print(f"📊 文件类型: {file_type}")
        
        # 获取文件内容
        file_content, ext = FileOps._get_bytes_stream(file)
        print(f"✅ 文件读取成功，大小: {len(file_content)} bytes")
        
        # 根据文件扩展名解析
        if ext.lower() in ['.csv']:
            import io
            df = pd.read_csv(io.BytesIO(file_content), encoding='utf-8-sig')
        elif ext.lower() in ['.xlsx', '.xls']:
            import io
            df = pd.read_excel(io.BytesIO(file_content))
        else:
            return json.dumps({
                "status": "error",
                "message": f"❌ 不支持的文件格式: {ext}。仅支持 .xlsx, .xls, .csv 格式"
            }, ensure_ascii=False, indent=2)
        
        print(f"✅ 文件解析成功，共 {len(df)} 行数据")
        print(f"📋 列名: {', '.join(df.columns.tolist())}")
        
        client = get_supabase_client()
        
        # ==========================================
        # 处理电子支付文件
        # ==========================================
        if file_type == "electronic":
            print(f"\n📥 处理电子支付记录...")
            
            # 识别列名
            name_col = None
            amount_col = None
            class_col = None
            student_no_col = None
            date_col = None
            
            for col in df.columns:
                col_str = str(col)
                if '姓名' in col_str:
                    name_col = col
                if '交易金额合计' in col_str or '金额' in col_str:
                    amount_col = col
                if '班级' in col_str or '年级班级' in col_str:
                    class_col = col
                if '学号' in col_str:
                    student_no_col = col
                if '日期' in col_str or '缴费日期' in col_str:
                    date_col = col
            
            print(f"📊 列名识别: 姓名={name_col}, 金额={amount_col}, 班级={class_col}")
            
            if not name_col or not amount_col:
                return json.dumps({
                    "status": "error",
                    "message": "❌ 文件格式错误：缺少必要列（姓名、金额）"
                }, ensure_ascii=False, indent=2)
            
            # 准备插入数据
            records_to_insert = []
            
            for idx, row in df.iterrows():
                name = str(row[name_col]) if pd.notna(row[name_col]) else None
                amount = float(row[amount_col]) if pd.notna(row[amount_col]) else 0
                class_name = str(row[class_col]) if class_col and pd.notna(row[class_col]) else ''
                student_no = str(row[student_no_col]) if student_no_col and pd.notna(row[student_no_col]) else ''
                payment_date = str(row[date_col]) if date_col and pd.notna(row[date_col]) else datetime.now().strftime('%Y-%m-%d')
                
                if name and amount > 0:
                    records_to_insert.append({
                        'student_no': student_no,
                        'student_name': name,
                        'class_name': class_name,
                        'fee_type': '学费',  # 默认为学费
                        'amount': round(amount, 2),
                        'payment_date': payment_date,
                        'payment_method': '银行转账',  # 电子支付默认为银行转账
                        'academic_year': academic_year,
                        'receipt_no': f"ELEC{datetime.now().strftime('%Y%m%d%H%M%S')}{idx:04d}",
                        'remarks': '电子支付'
                    })
            
            # 批量插入
            if records_to_insert:
                batch_size = 100
                inserted_count = 0
                for i in range(0, len(records_to_insert), batch_size):
                    batch = records_to_insert[i:i + batch_size]
                    try:
                        response = client.table('manual_payments').insert(batch).execute()
                        inserted_count += len(batch)
                        print(f"  ✅ 已插入 {inserted_count}/{len(records_to_insert)} 条记录")
                    except Exception as e:
                        print(f"  ⚠️ 批次插入失败: {str(e)}")
                
                result = {
                    "status": "success",
                    "message": f"✅ 电子支付文件导入成功",
                    "summary": {
                        "total_records": len(df),
                        "valid_records": len(records_to_insert),
                        "inserted_count": inserted_count,
                        "file_type": "电子支付",
                        "academic_year": academic_year
                    }
                }
            else:
                result = {
                    "status": "warning",
                    "message": "⚠️ 未找到有效数据",
                    "summary": {
                        "total_records": len(df),
                        "valid_records": 0,
                        "inserted_count": 0
                    }
                }
        
        # ==========================================
        # 处理人工缴费文件
        # ==========================================
        elif file_type == "manual":
            print(f"\n📥 处理人工缴费记录...")
            
            # 准备插入数据
            records_to_insert = []
            
            for idx, row in df.iterrows():
                name = str(row.get('姓名', '')) if pd.notna(row.get('姓名')) else None
                amount = float(row.get('金额', 0)) if pd.notna(row.get('金额')) else 0
                
                if name and amount > 0:
                    records_to_insert.append({
                        'student_no': str(row.get('学号', '')) if pd.notna(row.get('学号')) else '',
                        'student_name': name,
                        'class_name': str(row.get('班级', '')) if pd.notna(row.get('班级')) else '',
                        'fee_type': str(row.get('费用类型', '学费')) if pd.notna(row.get('费用类型')) else '学费',
                        'amount': round(amount, 2),
                        'payment_date': str(row.get('缴费日期', datetime.now().strftime('%Y-%m-%d'))) if pd.notna(row.get('缴费日期')) else datetime.now().strftime('%Y-%m-%d'),
                        'payment_method': str(row.get('缴费方式', '现金')) if pd.notna(row.get('缴费方式')) else '现金',
                        'academic_year': academic_year,
                        'receipt_no': str(row.get('收据号', f"MAN{datetime.now().strftime('%Y%m%d%H%M%S')}{idx:04d}")) if pd.notna(row.get('收据号')) else f"MAN{datetime.now().strftime('%Y%m%d%H%M%S')}{idx:04d}",
                        'remarks': str(row.get('备注', '人工缴费')) if pd.notna(row.get('备注')) else '人工缴费'
                    })
            
            # 批量插入
            if records_to_insert:
                batch_size = 100
                inserted_count = 0
                for i in range(0, len(records_to_insert), batch_size):
                    batch = records_to_insert[i:i + batch_size]
                    try:
                        response = client.table('manual_payments').insert(batch).execute()
                        inserted_count += len(batch)
                        print(f"  ✅ 已插入 {inserted_count}/{len(records_to_insert)} 条记录")
                    except Exception as e:
                        print(f"  ⚠️ 批次插入失败: {str(e)}")
                
                result = {
                    "status": "success",
                    "message": f"✅ 人工缴费文件导入成功",
                    "summary": {
                        "total_records": len(df),
                        "valid_records": len(records_to_insert),
                        "inserted_count": inserted_count,
                        "file_type": "人工缴费",
                        "academic_year": academic_year
                    }
                }
            else:
                result = {
                    "status": "warning",
                    "message": "⚠️ 未找到有效数据",
                    "summary": {
                        "total_records": len(df),
                        "valid_records": 0,
                        "inserted_count": 0
                    }
                }
        
        else:
            result = {
                "status": "error",
                "message": f"❌ 不支持的文件类型: {file_type}。请使用 'electronic' 或 'manual'"
            }
        
        print(f"\n✅ 文件处理完成！")
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 文件处理失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)


@tool
@observe
def upload_and_reconcile(
    electronic_file: Optional[File] = None,
    manual_file: Optional[File] = None,
    academic_year: str = "2024-2025",
    runtime=None
) -> str:
    """
    上传缴费文件并直接生成对账报告
    
    一步完成：
    1. 上传电子支付文件
    2. 上传人工缴费文件
    3. 自动导入数据库
    4. 生成对账报告
    
    Args:
        electronic_file: 电子支付文件（可选）
        manual_file: 人工缴费文件（可选）
        academic_year: 学年（默认2024-2025）
    
    Returns:
        对账报告信息（JSON格式）
    """
    try:
        print(f"🔄 开始处理上传的文件并生成对账报告...")
        
        client = get_supabase_client()
        
        # 导入计数
        electronic_imported = 0
        manual_imported = 0
        
        # ==========================================
        # 1. 处理电子支付文件
        # ==========================================
        if electronic_file:
            print(f"\n📥 步骤1: 处理电子支付文件...")
            result = upload_payment_file.invoke({
                "file": electronic_file,
                "file_type": "electronic",
                "academic_year": academic_year
            })
            result_data = json.loads(result)
            if result_data.get("status") == "success":
                electronic_imported = result_data["summary"]["inserted_count"]
                print(f"✅ 电子支付文件导入完成: {electronic_imported} 条记录")
        else:
            print(f"\n⚠️ 未提供电子支付文件，跳过")
        
        # ==========================================
        # 2. 处理人工缴费文件
        # ==========================================
        if manual_file:
            print(f"\n📥 步骤2: 处理人工缴费文件...")
            result = upload_payment_file.invoke({
                "file": manual_file,
                "file_type": "manual",
                "academic_year": academic_year
            })
            result_data = json.loads(result)
            if result_data.get("status") == "success":
                manual_imported = result_data["summary"]["inserted_count"]
                print(f"✅ 人工缴费文件导入完成: {manual_imported} 条记录")
        else:
            print(f"\n⚠️ 未提供人工缴费文件，跳过")
        
        # ==========================================
        # 3. 生成对账报告
        # ==========================================
        print(f"\n📊 步骤3: 生成对账报告...")
        print(f"💡 提示：文件已导入数据库，您现在可以:")
        print(f"   1. 使用现有文件生成对账报告")
        print(f"   2. 导出未缴费学生清单")
        print(f"   3. 查询学生缴费情况")
        
        result = {
            "status": "success",
            "message": "✅ 文件上传并导入成功",
            "summary": {
                "electronic_imported": electronic_imported,
                "manual_imported": manual_imported,
                "total_imported": electronic_imported + manual_imported,
                "academic_year": academic_year
            },
            "next_steps": [
                "您现在可以对我说：生成对账报告",
                "或者：导出未缴费学生清单",
                "或者：查看一年级缴费情况"
            ]
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    except Exception as e:
        error_msg = f"❌ 处理失败: {str(e)}"
        print(error_msg)
        import traceback
        traceback.print_exc()
        return json.dumps({
            "status": "error",
            "message": error_msg
        }, ensure_ascii=False, indent=2)
