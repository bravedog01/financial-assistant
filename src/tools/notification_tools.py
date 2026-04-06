# pyright: reportOptionalMemberAccess=false, reportGeneralTypeIssues=false, reportAttributeAccessIssue=false, reportOptionalSubscript=false, reportOptionalCall=false, reportOptionalIterable=false, reportOptionalContextManager=false, reportOptionalOperand=false, reportIndexIssue=false, reportCallIssue=false, reportOperatorIssue=false, reportAssignmentType=false, reportArgumentType=false, reportReturnType=false
"""
通知工具
用于发送欠费催缴通知等
"""
from langchain.tools import tool, ToolRuntime
from typing import Optional, Dict, Any, List
from storage.database.supabase_client import get_supabase_client
from postgrest.exceptions import APIError
from cozeloop.decorator import observe
from datetime import datetime
import json
import smtplib
import ssl
from email.mime.text import MIMEText
from email.header import Header
from email.utils import formataddr, formatdate, make_msgid
from coze_workload_identity import Client


@tool
@observe
def send_arrear_notification(
    student_no: str,
    fee_type: Optional[str] = None,
    academic_year: Optional[str] = None,
    custom_message: Optional[str] = None,
    runtime: ToolRuntime = None
) -> str:
    """
    发送欠费催缴通知邮件
    
    Args:
        student_no: 学号
        fee_type: 费用类型（可选，不填则发送所有欠费通知）
        academic_year: 学年（可选）
        custom_message: 自定义消息（可选）
    
    Returns:
        发送结果
    """
    try:
        client = get_supabase_client()
        
        # 查询欠费记录
        query = client.table('fee_arrears').select('*, fee_collections!inner(*)').eq('student_no', student_no).eq('status', 'active')
        
        if fee_type:
            query = query.eq('fee_type', fee_type)
        if academic_year:
            query = query.eq('academic_year', academic_year)
        
        response = query.execute()
        
        if not response.data:
            return f"❌ 未找到学号 {student_no} 的欠费记录"
        
        # 汇总欠费信息
        total_arrear = 0
        fee_details = []
        student_name = response.data[0]['student_name']
        
        for record in response.data:
            arrear_amount = float(record['arrear_amount'])
            total_arrear += arrear_amount
            fee_details.append({
                'fee_type': record['fee_type'],
                'academic_year': record['academic_year'],
                'amount': arrear_amount
            })
        
        # 构建邮件内容
        subject = f"【缴费提醒】{student_name}同学欠费通知"
        
        email_content = f"""
        <html>
        <body>
        <h3>尊敬的{student_name}同学：</h3>
        
        <p>您好！</p>
        
        <p>根据学校财务系统记录，您目前有以下费用未缴纳：</p>
        
        <table style="width: 100%; border-collapse: collapse; margin: 20px 0;">
            <thead>
                <tr style="background-color: #f0f0f0;">
                    <th style="border: 1px solid #ddd; padding: 8px;">学年</th>
                    <th style="border: 1px solid #ddd; padding: 8px;">费用类型</th>
                    <th style="border: 1px solid #ddd; padding: 8px;">欠费金额</th>
                </tr>
            </thead>
            <tbody>
"""
        
        fee_type_map = {'tuition': '学费', 'accommodation': '住宿费', 'other': '其他'}
        
        for detail in fee_details:
            email_content += f"""
                <tr>
                    <td style="border: 1px solid #ddd; padding: 8px; text-align: center;">{detail['academic_year']}</td>
                    <td style="border: 1px solid #ddd; padding: 8px; text-align: center;">{fee_type_map.get(detail['fee_type'], detail['fee_type'])}</td>
                    <td style="border: 1px solid #ddd; padding: 8px; text-align: right;">¥{detail['amount']:,.2f}</td>
                </tr>
"""
        
        email_content += f"""
            </tbody>
            <tfoot>
                <tr style="font-weight: bold; background-color: #e8f4f8;">
                    <td colspan="2" style="border: 1px solid #ddd; padding: 8px; text-align: right;">欠费总计：</td>
                    <td style="border: 1px solid #ddd; padding: 8px; text-align: right; color: #d9534f;">¥{total_arrear:,.2f}</td>
                </tr>
            </tfoot>
        </table>
"""
        
        if custom_message:
            email_content += f"""
        <div style="background-color: #fff3cd; border-left: 4px solid #ffc107; padding: 10px; margin: 20px 0;">
            <p><strong>特别说明：</strong></p>
            <p>{custom_message}</p>
        </div>
"""
        
        email_content += f"""
        <h4>缴费方式：</h4>
        <ol>
            <li>银行转账：户名XXX大学，账号XXXXXXXXXXX，开户行XXX银行</li>
            <li>现场缴费：携带学生证至财务处缴费窗口办理</li>
            <li>在线缴费：登录学校官网→学生服务→在线缴费</li>
        </ol>
        
        <h4>注意事项：</h4>
        <ul>
            <li>请务必在规定时间内完成缴费</li>
            <li>缴费后请保留缴费凭证</li>
            <li>如有疑问，请联系财务处：XXX-XXXXXXXX</li>
        </ul>
        
        <p style="margin-top: 30px;">此致</p>
        <p>XXX大学财务处</p>
        <p>{datetime.now().strftime('%Y年%m月%d日')}</p>
        
        <hr style="margin-top: 30px;">
        <p style="color: #999; font-size: 12px;">此邮件由财务系统自动发送，请勿直接回复</p>
        </body>
        </html>
"""
        
        # 发送邮件
        try:
            workload_client = Client()
            email_credential = workload_client.get_integration_credential("integration-email-imap-smtp")
            email_config = json.loads(email_credential)
            
            # 获取学生邮箱（这里假设学号即为邮箱前缀，实际应用中应从数据库查询）
            student_email = f"{student_no}@school.edu.cn"
            
            msg = MIMEText(email_content, "html", "utf-8")
            msg["From"] = formataddr(("学校财务处", email_config["account"]))
            msg["To"] = student_email
            msg["Subject"] = Header(subject, "utf-8")
            msg["Date"] = formatdate(localtime=True)
            msg["Message-ID"] = make_msgid()
            
            ctx = ssl.create_default_context()
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            
            with smtplib.SMTP_SSL(email_config["smtp_server"], email_config["smtp_port"], context=ctx, timeout=30) as server:
                server.ehlo()
                server.login(email_config["account"], email_config["auth_code"])
                server.sendmail(email_config["account"], [student_email], msg.as_string())
                server.quit()
            
            # 更新催缴记录
            for record in response.data:
                client.table('fee_arrears').update({
                    'contact_count': record['contact_count'] + 1,
                    'last_contact_date': datetime.now().isoformat()
                }).eq('id', record['id']).execute()
            
            result = f"✅ 催缴通知发送成功\n\n"
            result += f"**学生信息**\n"
            result += f"- 学号：{student_no}\n"
            result += f"- 姓名：{student_name}\n"
            result += f"- 邮箱：{student_email}\n\n"
            result += f"**欠费信息**\n"
            result += f"- 欠费笔数：{len(fee_details)}笔\n"
            result += f"- 欠费总额：¥{total_arrear:,.2f}\n\n"
            result += f"📧 催缴邮件已发送至学生邮箱"
            
            return result
            
        except Exception as e:
            return f"❌ 邮件发送失败: {str(e)}\n\n欠费金额：¥{total_arrear:,.2f}，请通过其他方式联系学生"
        
    except APIError as e:
        return f"发送催缴通知失败: {e.message}"
    except Exception as e:
        return f"发送催缴通知时发生错误: {str(e)}"


@tool
@observe
def send_batch_arrear_notifications(
    academic_year: Optional[str] = None,
    min_arrear_amount: float = 0,
    limit: int = 10,
    runtime: ToolRuntime = None
) -> str:
    """
    批量发送欠费催缴通知
    
    Args:
        academic_year: 学年（可选）
        min_arrear_amount: 最低欠费金额（可选，默认0）
        limit: 发送数量限制（默认10，最多20）
    
    Returns:
        批量发送结果
    """
    try:
        # 限制最大发送数量
        limit = min(limit, 20)
        
        client = get_supabase_client()
        
        # 查询欠费学生
        query = client.table('fee_arrears').select('*').eq('status', 'active').order('arrear_amount', desc=True).limit(limit)
        
        if academic_year:
            query = query.eq('academic_year', academic_year)
        
        response = query.execute()
        
        if not response.data:
            return "✅ 未发现需要催缴的欠费记录"
        
        # 按学生分组
        students = {}
        for record in response.data:
            student_no = record['student_no']
            if student_no not in students:
                students[student_no] = {
                    'name': record['student_name'],
                    'total_arrear': 0,
                    'records': []
                }
            
            arrear_amount = float(record['arrear_amount'])
            if arrear_amount >= min_arrear_amount:
                students[student_no]['total_arrear'] += arrear_amount
                students[student_no]['records'].append(record)
        
        # 过滤掉欠费金额不足的学生
        students = {k: v for k, v in students.items() if v['total_arrear'] >= min_arrear_amount}
        
        if not students:
            return f"✅ 未发现欠费金额超过¥{min_arrear_amount:,.2f}的学生"
        
        # 批量发送（实际应用中应使用异步任务队列）
        results = []
        success_count = 0
        fail_count = 0
        
        for student_no, data in students.items():
            try:
                # 调用单个发送方法
                # 注意：这里简化处理，实际应该异步执行
                result = send_arrear_notification(
                    student_no=student_no,
                    academic_year=academic_year,
                    runtime=runtime
                )
                
                if "✅" in result:
                    success_count += 1
                    results.append(f"✅ {student_no} - {data['name']}：发送成功")
                else:
                    fail_count += 1
                    results.append(f"❌ {student_no} - {data['name']}：发送失败")
            except Exception as e:
                fail_count += 1
                results.append(f"❌ {student_no} - {data['name']}：{str(e)}")
        
        # 格式化返回结果
        summary = f"## 批量催缴通知发送结果\n\n"
        summary += f"**统计信息**\n"
        summary += f"- 目标学生数：{len(students)}人\n"
        summary += f"- 发送成功：{success_count}人\n"
        summary += f"- 发送失败：{fail_count}人\n\n"
        summary += f"**详细结果**\n"
        summary += "\n".join(results)
        
        return summary
        
    except APIError as e:
        return f"批量发送催缴通知失败: {e.message}"
    except Exception as e:
        return f"批量发送催缴通知时发生错误: {str(e)}"
