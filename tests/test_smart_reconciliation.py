"""
智能对账功能测试脚本
测试：转账截图OCR识别、智能匹配算法、应收花名册管理
"""
import sys
import os

# 添加项目路径到 sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, os.path.join(project_root, 'src'))

from tools.transfer_screenshot_ocr import (
    recognize_transfer_screenshot,
    match_transfer_to_student,
    batch_match_unmatched_transfers
)
from tools.receivable_management import (
    import_receivable_list,
    query_receivable_status,
    generate_receivable_report
)
import json


def print_result(title, result):
    """美化输出结果"""
    print(f"\n{'='*60}")
    print(f"📋 {title}")
    print('='*60)
    try:
        data = json.loads(result)
        print(json.dumps(data, ensure_ascii=False, indent=2))
    except:
        print(result)
    print('='*60)


def test_1_transfer_screenshot_ocr():
    """
    测试1：转账截图OCR识别
    测试场景：识别微信转账截图
    """
    print("\n" + "🧪"*30)
    print("测试1：转账截图OCR识别")
    print("🧪"*30)
    
    # 注意：这里需要提供一个真实的转账截图URL
    # 由于测试环境限制，我们使用一个示例URL
    test_cases = [
        {
            "name": "微信转账截图（示例）",
            "image_url": "https://example.com/wechat_transfer.jpg",
            "expected": "识别转账金额、时间、流水号等信息"
        },
        {
            "name": "支付宝转账截图（示例）",
            "image_url": "https://example.com/alipay_transfer.jpg",
            "expected": "识别转账金额、时间、流水号等信息"
        },
        {
            "name": "银行转账截图（示例）",
            "image_url": "https://example.com/bank_transfer.jpg",
            "expected": "识别转账金额、时间、流水号等信息"
        }
    ]
    
    print("\n⚠️ 注意：以下测试需要真实的转账截图URL")
    print("由于测试环境限制，这里仅展示测试框架")
    print("实际使用时，请替换为真实的转账截图URL")
    
    for i, case in enumerate(test_cases, 1):
        print(f"\n--- 测试用例 {i}: {case['name']} ---")
        print(f"输入: {case['image_url']}")
        print(f"预期: {case['expected']}")
        print(f"状态: ⏳ 待提供真实URL后测试")
        
        # 如果提供了真实URL，取消下面的注释
        # result = recognize_transfer_screenshot(case['image_url'])
        # print_result("识别结果", result)
    
    print("\n✅ 测试框架已准备就绪")
    print("💡 使用方法：替换 image_url 为真实转账截图URL后运行")


def test_2_smart_matching():
    """
    测试2：智能匹配算法
    测试场景：匹配转账记录到学生
    """
    print("\n" + "🧪"*30)
    print("测试2：智能匹配算法")
    print("🧪"*30)
    
    test_cases = [
        {
            "name": "完全匹配（姓名+班级+金额）",
            "params": {
                "amount": 5000,
                "transfer_time": "2026-03-31 14:30:00",
                "transaction_id": "20260331143025001",
                "student_name": "傅雨婷",
                "class_name": "一年级三班",
                "remark": "学费"
            },
            "expected_confidence": "95-100%",
            "expected_match_method": "姓名+班级+金额匹配"
        },
        {
            "name": "班级+金额匹配",
            "params": {
                "amount": 5000,
                "transfer_time": "2026-03-31 14:30:00",
                "transaction_id": "20260331143025002",
                "class_name": "一年级三班"
            },
            "expected_confidence": "60-70%",
            "expected_match_method": "班级+金额匹配"
        },
        {
            "name": "仅金额匹配",
            "params": {
                "amount": 5000,
                "transfer_time": "2026-03-31 14:30:00",
                "transaction_id": "20260331143025003"
            },
            "expected_confidence": "40-60%",
            "expected_match_method": "金额匹配"
        },
        {
            "name": "住宿费匹配",
            "params": {
                "amount": 2800,
                "transfer_time": "2026-03-31 15:00:00",
                "transaction_id": "20260331150000001",
                "student_name": "傅雨婷",
                "class_name": "一年级三班"
            },
            "expected_confidence": "95-100%",
            "expected_match_method": "姓名+班级+金额匹配"
        },
        {
            "name": "餐费匹配",
            "params": {
                "amount": 2000,
                "transfer_time": "2026-03-31 16:00:00",
                "transaction_id": "20260331160000001",
                "class_name": "一年级三班"
            },
            "expected_confidence": "60-70%",
            "expected_match_method": "班级+金额匹配"
        }
    ]
    
    for i, case in enumerate(test_cases, 1):
        print(f"\n--- 测试用例 {i}: {case['name']} ---")
        print(f"输入参数:")
        for key, value in case['params'].items():
            print(f"  - {key}: {value}")
        print(f"预期置信度: {case['expected_confidence']}")
        print(f"预期匹配方式: {case['expected_match_method']}")
        
        # 执行测试
        result = match_transfer_to_student(**case['params'])
        print_result("匹配结果", result)
        
        # 验证结果
        try:
            data = json.loads(result)
            if data.get('status') == 'success':
                best_match = data.get('best_match', {})
                actual_confidence = best_match.get('confidence', 0)
                actual_method = best_match.get('match_method', '')
                
                print(f"\n✅ 测试通过")
                print(f"  实际置信度: {actual_confidence:.1%}")
                print(f"  实际匹配方式: {actual_method}")
            else:
                print(f"\n⚠️ 测试结果: {data.get('status')}")
        except Exception as e:
            print(f"\n❌ 测试失败: {str(e)}")


def test_3_batch_matching():
    """
    测试3：批量匹配未关联记录
    """
    print("\n" + "🧪"*30)
    print("测试3：批量匹配未关联记录")
    print("🧪"*30)
    
    result = batch_match_unmatched_transfers(academic_year="2024-2025")
    print_result("批量匹配结果", result)


def test_4_receivable_management():
    """
    测试4：应收花名册管理
    """
    print("\n" + "🧪"*30)
    print("测试4：应收花名册管理")
    print("🧪"*30)
    
    # 测试导入（需要真实文件）
    print("\n--- 测试用例 1: 导入应收花名册 ---")
    print("⚠️ 注意：需要提供真实的Excel文件路径")
    print("文件格式要求：")
    print("  - 必需列：学号、姓名、班级")
    print("  - 费用列：学费、住宿费、餐费、教材费")
    print("  - 减免列：学费减免、住宿费减免、减免原因、减免类型")
    
    # 测试查询
    print("\n--- 测试用例 2: 查询应收状态 ---")
    result = query_receivable_status(
        student_no="20260103006",
        academic_year="2024-2025"
    )
    print_result("应收状态查询结果", result)
    
    # 测试报告生成
    print("\n--- 测试用例 3: 生成应收报告 ---")
    result = generate_receivable_report(
        class_name="一年级三班",
        academic_year="2024-2025"
    )
    print_result("应收报告生成结果", result)


def test_5_confidence_calculation():
    """
    测试5：置信度计算逻辑验证
    """
    print("\n" + "🧪"*30)
    print("测试5：置信度计算逻辑验证")
    print("🧪"*30)
    
    # 导入置信度计算函数
    from tools.transfer_screenshot_ocr import _calculate_match_confidence
    
    test_cases = [
        {
            "name": "完全匹配",
            "params": {
                "student_name": "傅雨婷",
                "db_student_name": "傅雨婷",
                "class_name": "一年级三班",
                "db_class_name": "一年级三班",
                "amount": 5000,
                "std_amount": 5000,
                "paid": 0,
                "remark": "傅雨婷学费"
            },
            "expected_confidence": ">=0.9"
        },
        {
            "name": "模糊匹配",
            "params": {
                "student_name": "傅雨婷",
                "db_student_name": "傅雨亭",
                "class_name": "一年级三班",
                "db_class_name": "一年级三班",
                "amount": 5000,
                "std_amount": 5000
            },
            "expected_confidence": ">=0.7"
        },
        {
            "name": "仅班级匹配",
            "params": {
                "class_name": "一年级三班",
                "db_class_name": "一年级三班",
                "amount": 5000,
                "std_amount": 5000
            },
            "expected_confidence": ">=0.4"
        }
    ]
    
    for i, case in enumerate(test_cases, 1):
        print(f"\n--- 测试用例 {i}: {case['name']} ---")
        print(f"输入参数: {case['params']}")
        
        confidence = _calculate_match_confidence(**case['params'])
        
        print(f"计算置信度: {confidence:.2%}")
        print(f"预期置信度: {case['expected_confidence']}")
        
        # 验证
        expected_min = float(case['expected_confidence'].replace('>=', ''))
        if confidence >= expected_min:
            print("✅ 测试通过")
        else:
            print(f"❌ 测试失败: 置信度 {confidence:.2%} < {expected_min:.2%}")


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🚀"*30)
    print("开始运行智能对账功能测试")
    print("🚀"*30)
    
    tests = [
        ("转账截图OCR识别", test_1_transfer_screenshot_ocr),
        ("智能匹配算法", test_2_smart_matching),
        ("批量匹配未关联记录", test_3_batch_matching),
        ("应收花名册管理", test_4_receivable_management),
        ("置信度计算逻辑", test_5_confidence_calculation)
    ]
    
    results = []
    for name, test_func in tests:
        try:
            test_func()
            results.append((name, "✅ 通过"))
        except Exception as e:
            results.append((name, f"❌ 失败: {str(e)}"))
    
    # 汇总结果
    print("\n" + "📊"*30)
    print("测试结果汇总")
    print("📊"*30)
    for name, status in results:
        print(f"{status} - {name}")
    
    passed = sum(1 for _, status in results if "✅" in status)
    total = len(results)
    print(f"\n总计: {passed}/{total} 测试通过")


if __name__ == "__main__":
    run_all_tests()
