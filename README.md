# 学校财务智能助手

面向学校财务人员的智能助手，集成数据库管理、OCR识别、收支分析、自动对账和消息通知功能。

## 核心功能

| 功能 | 说明 |
|------|------|
| **缴费截图识别** | OCR识别支付宝/微信截图，自动提取流水号、时间、备注等信息 |
| **收支分析** | 基于数据库进行当月收支统计，支持多渠道收入和分类支出分析 |
| **智能对账** | 自动对比银行流水与缴费记录，识别未缴/部分缴费/已缴清学生 |
| **催缴通知** | 生成催缴名单并支持导出，支持飞书/微信消息推送 |

## 技术栈

- **语言**: Python 3.11
- **框架**: LangGraph (LangChain 1.0)
- **数据库**: Supabase (PostgreSQL)
- **AI模型**: doubao-seed-1-6-251015
- **消息通知**: 飞书 Webhook、微信公众号

## 项目结构

```
.
├── config/                      # 配置文件
│   └── agent_llm_config.json     # LLM模型配置
├── src/
│   ├── agents/                   # Agent核心逻辑
│   │   └── agent.py             # 主Agent实现
│   ├── tools/                    # 工具函数
│   │   └── demo_tools.py        # 业务工具集
│   ├── storage/                  # 存储层
│   │   ├── database/            # 数据库客户端
│   │   ├── memory/              # 记忆组件
│   │   └── s3/                  # 对象存储
│   └── main.py                  # 运行入口
├── tests/                       # 单元测试
├── requirements.txt             # 依赖清单
└── .coze                        # Coze配置
```

## 快速开始

### 环境要求

- Python 3.11+
- Supabase 数据库实例
- 火山方舟 API 访问权限

### 安装依赖

```bash
uv sync
```

### 配置

1. 复制配置文件并填入实际参数：

```bash
cp config/agent_llm_config.json.example config/agent_llm_config.json
```

2. 设置环境变量（参考 `.coze` 文件）：

```bash
export COZE_WORKLOAD_IDENTITY_API_KEY="your-api-key"
export COZE_INTEGRATION_MODEL_BASE_URL="https://integration.coze.cn/api/v3"
```

### 运行

```bash
python src/main.py
```

## 数据库表结构

| 表名 | 说明 |
|------|------|
| `payment_roster` | 学生缴费名册（应缴金额） |
| `bank_transactions` | 银行流水记录 |
| `manual_payments` | 手动录入的缴费记录 |
| `expenses` | 支出记录 |

详见 `src/storage/database/` 目录下的数据库模型定义。

## 工具函数

| 函数 | 功能 |
|------|------|
| `recognize_payment_screenshot` | 识别缴费截图 |
| `analyze_income_expense` | 收支分析 |
| `execute_reconciliation_v2` | 银行流水对账 |
| `export_reminder_notices` | 导出催缴通知 |
| `send_feishu_notification` | 发送飞书通知 |
| `upload_student_payment_roster` | 导入缴费名册 |

## License

MIT
