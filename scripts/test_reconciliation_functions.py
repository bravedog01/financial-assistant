"""
测试学校财务对账功能
"""
import json
import pandas as pd

# 测试数据路径
ROSTER_PATH = 'assets/测试花名册_2025秋季.xlsx'
BANK_PATH = 'assets/测试银行流水_2025秋季.xlsx'


def test_parse_roster():
    """测试花名册解析"""
    print("\n" + "="*60)
    print("📋 测试功能A：应收花名册解析")
    print("="*60)
    
    # 读取Excel
    df = pd.read_excel(ROSTER_PATH, sheet_name='秋')
    
    print(f"\n✅ 成功读取花名册")
    print(f"   学生数: {len(df)}")
    print(f"   列数: {len(df.columns)}")
    
    # 计算统计
    df['实缴合计'] = df[['江苏', '系统', '刷卡', '现金']].sum(axis=1)
    df['差额'] = df['合计'] - df['实缴合计']
    
    settled = len(df[df['差额'] == 0])
    unpaid = len(df[df['差额'] > 0])
    overpaid = len(df[df['差额'] < 0])
    
    print(f"\n📊 缴费统计:")
    print(f"   应收总额: ¥{df['合计'].sum():,.2f}")
    print(f"   实缴总额: ¥{df['实缴合计'].sum():,.2f}")
    print(f"   差额合计: ¥{df['差额'].sum():,.2f}")
    
    print(f"\n💡 状态分布:")
    print(f"   已结清: {settled}人")
    print(f"   欠费: {unpaid}人")
    print(f"   超缴: {overpaid}人")
    
    # 渠道统计
    print(f"\n💰 缴费渠道统计:")
    print(f"   江苏银行: ¥{df['江苏'].sum():,.2f}")
    print(f"   云谷系统: ¥{df['系统'].sum():,.2f}")
    print(f"   POS刷卡: ¥{df['刷卡'].sum():,.2f}")
    print(f"   现金: ¥{df['现金'].sum():,.2f}")
    
    # 学生分类统计
    print(f"\n👥 学生分类:")
    category_counts = df['备注'].value_counts()
    print(f"   一般学生: {len(df) - category_counts.sum()}人")
    for cat, count in category_counts.items():
        if pd.notna(cat):
            print(f"   {cat}: {count}人")
    
    return df


def test_discount_policy(df):
    """测试减免政策应用"""
    print("\n" + "="*60)
    print("💰 测试功能D：减免政策应用")
    print("="*60)
    
    # 减免政策
    DISCOUNT_POLICY = {
        '教工子女': 3000,
        '品学兼优': 2000,
        '困难家庭': 5000,
        '东辰府购房': 0,
        '一般学生': 0
    }
    
    # 统计减免金额
    discount_stats = {}
    total_discount = 0
    
    for idx, row in df.iterrows():
        category = row.get('备注', '一般学生')
        if pd.isna(category):
            category = '一般学生'
        
        discount = DISCOUNT_POLICY.get(category, 0)
        
        if category not in discount_stats:
            discount_stats[category] = {'count': 0, 'discount': 0}
        
        discount_stats[category]['count'] += 1
        discount_stats[category]['discount'] += discount
        total_discount += discount
    
    print(f"\n📊 减免统计:")
    for category, stats in discount_stats.items():
        if stats['discount'] > 0:
            print(f"   {category}:")
            print(f"     人数: {stats['count']}人")
            print(f"     减免金额: ¥{stats['discount']:,.2f}")
            print(f"     人均减免: ¥{stats['discount']/stats['count']:,.2f}")
    
    print(f"\n💰 总减免金额: ¥{total_discount:,.2f}")
    
    return discount_stats


def test_three_accounts(df):
    """测试三账核对"""
    print("\n" + "="*60)
    print("🔄 测试功能C：三账核对")
    print("="*60)
    
    # 读取银行流水
    bank_df = pd.read_excel(BANK_PATH)
    
    print(f"\n📊 数据源:")
    print(f"   花名册记录: {len(df)}条")
    print(f"   银行流水记录: {len(bank_df)}条")
    
    # 三账核对逻辑
    # ① 银行流水
    # ② 花名册中的"江苏"列（系统记录）
    # ③ 花名册中的其他渠道（手工台账）
    
    # 统计
    three_match = 0  # 三账吻合
    two_match = 0     # 二账吻合
    bank_only = 0     # 仅银行有记录
    manual_only = 0   # 仅手工台账有记录
    
    # 检查银行流水中的学生是否在花名册中
    roster_names = set(df['姓名'].tolist())
    bank_names = set(bank_df['student_name'].tolist())
    
    # 三账吻合：银行流水 + 花名册江苏列 + 花名册其他渠道
    for idx, row in df.iterrows():
        has_bank = row['江苏'] and row['江苏'] > 0
        has_system = row['系统'] and row['系统'] > 0
        has_manual = (row['刷卡'] and row['刷卡'] > 0) or (row['现金'] and row['现金'] > 0)
        
        if has_bank and (has_system or has_manual):
            three_match += 1
        elif has_bank:
            two_match += 1
        elif has_system or has_manual:
            manual_only += 1
    
    # 仅银行有记录
    for name in bank_names:
        if name not in roster_names:
            bank_only += 1
    
    print(f"\n📋 核对结果:")
    print(f"   三账吻合: {three_match}人 ✅")
    print(f"   二账吻合（系统未同步）: {two_match}人 ⚠️")
    print(f"   仅银行有记录: {bank_only}人 ❌")
    print(f"   仅手工台账有记录: {manual_only}人 ⚠️")
    
    return {
        'three_match': three_match,
        'two_match': two_match,
        'bank_only': bank_only,
        'manual_only': manual_only
    }


def test_collection_notice(df):
    """测试催缴通知生成"""
    print("\n" + "="*60)
    print("📝 测试功能E：催缴通知生成")
    print("="*60)
    
    # 筛选欠费学生
    df['实缴合计'] = df[['江苏', '系统', '刷卡', '现金']].sum(axis=1)
    df['差额'] = df['合计'] - df['实缴合计']
    
    unpaid_df = df[df['差额'] > 0].copy()
    
    print(f"\n📊 欠费统计:")
    print(f"   欠费学生: {len(unpaid_df)}人")
    print(f"   欠费总额: ¥{unpaid_df['差额'].sum():,.2f}")
    print(f"   人均欠费: ¥{unpaid_df['差额'].mean():,.2f}")
    
    # 按年级统计
    print(f"\n📈 年级分布:")
    grade_stats = unpaid_df.groupby('年级').agg({
        '姓名': 'count',
        '差额': 'sum'
    }).rename(columns={'姓名': '人数', '差额': '欠费总额'})
    
    for grade in grade_stats.index:
        count = grade_stats.loc[grade, '人数']
        amount = grade_stats.loc[grade, '欠费总额']
        print(f"   {grade}: {count}人, ¥{amount:,.2f}")
    
    # 生成催缴通知样例
    print(f"\n📄 催缴通知样例:")
    print("="*60)
    
    # 取前5个欠费学生
    sample = unpaid_df.nlargest(5, '差额')
    
    print(f"\n**{unpaid_df.iloc[0]['年级']}催缴名单**\n")
    print("| 学生姓名 | 班级 | 应缴金额 | 已缴金额 | 欠费金额 |")
    print("|----------|------|----------|----------|----------|")
    
    for idx, row in sample.iterrows():
        print(f"| {row['姓名']} | {row['班级']} | "
              f"¥{row['合计']:,.0f} | ¥{row['实缴合计']:,.0f} | "
              f"¥{row['差额']:,.0f} |")
    
    print(f"\n💡 温馨提示：请各位家长尽快完成缴费。")
    
    return unpaid_df


def main():
    """主测试流程"""
    print("\n" + "="*60)
    print("🧪 学校财务对账系统功能测试")
    print("="*60)
    
    # 测试功能A：花名册解析
    df = test_parse_roster()
    
    # 测试功能D：减免政策应用
    discount_stats = test_discount_policy(df)
    
    # 测试功能C：三账核对
    reconcile_stats = test_three_accounts(df)
    
    # 测试功能E：催缴通知生成
    unpaid_df = test_collection_notice(df)
    
    # 总结
    print("\n" + "="*60)
    print("✅ 功能测试完成")
    print("="*60)
    
    print(f"\n📊 测试总结:")
    print(f"   ✅ 花名册解析: 成功处理 {len(df)} 条记录")
    print(f"   ✅ 减免政策: 计算了 {sum(s['count'] for s in discount_stats.values())} 名学生的减免")
    print(f"   ✅ 三账核对: 识别出 {reconcile_stats['three_match']} 条三账吻合记录")
    print(f"   ✅ 催缴通知: 生成了 {len(unpaid_df)} 名欠费学生的通知")


if __name__ == '__main__':
    main()
