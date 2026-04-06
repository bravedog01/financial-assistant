"""
测试Agent输出格式
"""
import sys
sys.path.insert(0, 'src')

from agents.agent import build_agent
from langchain_core.messages import HumanMessage

def test_agent():
    # 构建agent
    print("构建Agent...")
    agent = build_agent()
    
    # 测试消息
    test_message = "一年级三班傅梓萱人工缴费学费1000元，缴费方式：现金，日期：2025-01-15"
    print(f"\n测试消息: {test_message}\n")
    
    inputs = {'messages': [HumanMessage(content=test_message)]}
    
    # 运行
    print("Agent回复:")
    print("="*60)
    for output in agent.stream(inputs, config={'configurable': {'thread_id': 'test_format'}}):
        if 'agent' in output:
            messages = output['agent']['messages']
            if messages:
                last_message = messages[-1]
                content = last_message.content
                
                # 检查是否以代码块开始
                if content.strip().startswith('```'):
                    print("❌ 错误: 回复以代码块开始!")
                    print(f"前100字符: {content[:100]}")
                else:
                    print("✅ 正确: 回复不是代码块格式")
                    print(f"前100字符: {content[:100]}")
                
                print("\n完整回复:")
                print(content)
    print("="*60)

if __name__ == "__main__":
    test_agent()
