# API密钥来源说明

## 🔑 API密钥来源

当前系统使用的API密钥**全部由Coze平台自动提供**，您**无需手动配置或购买任何API密钥**。

---

## 📋 详细说明

### 1. LLM模型调用

**使用的API密钥**：
```
COZE_WORKLOAD_IDENTITY_API_KEY
```

**来源**：
- ✅ 由Coze平台自动注入
- ✅ 运行时环境变量
- ✅ 无需手动配置

**使用位置**：
- Agent主模型调用
- 工具中的LLM调用
- 多模态模型调用

**示例代码**（agent.py）：
```python
api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")
base_url = os.getenv("COZE_INTEGRATION_MODEL_BASE_URL")

llm = ChatOpenAI(
    model=cfg['config'].get("model"),
    api_key=api_key,  # 使用Coze提供的密钥
    base_url=base_url,
    ...
)
```

---

### 2. Supabase数据库

**使用的密钥**：
```
COZE_SUPABASE_URL
COZE_SUPABASE_ANON_KEY
```

**来源**：
- ✅ 由Coze平台自动提供
- ✅ 已配置的集成服务
- ✅ 无需手动配置

**使用位置**：
- 数据库CRUD操作
- 数据持久化

**示例代码**：
```python
supabase_url = os.getenv("COZE_SUPABASE_URL")
supabase_key = os.getenv("COZE_SUPABASE_ANON_KEY")

client = create_client(supabase_url, supabase_key)
```

---

### 3. 对象存储（S3）

**使用的密钥**：
```
COZE_BUCKET_ENDPOINT_URL
COZE_BUCKET_NAME
```

**来源**：
- ✅ 由Coze平台自动提供
- ✅ 内置对象存储服务
- ✅ 无需手动配置

**使用位置**：
- 文件上传
- 报表存储
- 图片存储

---

### 4. 飞书集成

**配置方式**：
```
本地配置文件：assets/config/feishu_config.json
```

**Webhook URL**：
- 由您在飞书群中创建机器人时获得
- 手动配置到本地文件
- 不需要API密钥（使用Webhook方式）

---

## 💰 费用说明

### ✅ 完全免费使用

| 服务 | 费用 | 说明 |
|------|------|------|
| LLM模型调用 | ✅ 免费 | Coze平台提供 |
| Supabase数据库 | ✅ 免费 | Coze平台提供 |
| 对象存储 | ✅ 免费 | Coze平台提供 |
| 飞书Webhook | ✅ 免费 | 飞书免费功能 |

### 📊 使用限制

**由Coze平台管理**：
- 请求频率限制
- Token使用量限制
- 存储空间限制

**您无需关心**：
- API密钥管理
- 费用监控
- 配额管理

---

## 🔐 安全说明

### API密钥安全

**Coze平台保障**：
- ✅ 密钥加密存储
- ✅ 自动轮换
- ✅ 权限隔离
- ✅ 访问审计

**您无需担心**：
- ❌ 密钥泄露风险
- ❌ 密钥过期问题
- ❌ 权限配置错误

### 最佳实践

**推荐做法**：
```python
# ✅ 正确：使用环境变量
api_key = os.getenv("COZE_WORKLOAD_IDENTITY_API_KEY")

# ❌ 错误：硬编码密钥
api_key = "hard-coded-api-key"  # 永远不要这样做！
```

---

## 🎯 总结

### 您需要做的
1. ✅ 专注于业务逻辑开发
2. ✅ 使用环境变量访问API
3. ✅ 遵循Coze平台规范

### 您不需要做的
1. ❌ 购买API密钥
2. ❌ 配置API密钥
3. ❌ 管理密钥轮换
4. ❌ 担心费用问题

---

## 📚 相关文档

- **Coze平台文档**: https://www.coze.cn/docs
- **环境变量说明**: `docs/ENVIRONMENT_VARIABLES.md`
- **集成服务**: `docs/INTEGRATION_SERVICES.md`

---

## 💡 常见问题

### Q1: API密钥会过期吗？
**A**: Coze平台会自动管理密钥轮换，您无需关心过期问题。

### Q2: 需要购买额外的API吗？
**A**: 不需要。所有API服务都由Coze平台免费提供。

### Q3: 如何查看API使用量？
**A**: 在Coze平台的控制台中可以查看使用统计。

### Q4: API调用失败怎么办？
**A**: 检查环境变量是否正确设置，或联系Coze平台支持。

### Q5: 可以使用自己的API密钥吗？
**A**: 可以，但不推荐。使用Coze提供的密钥更安全、更便捷。

---

## 🎉 优势总结

**使用Coze平台提供的API密钥**：
- ✅ 零成本
- ✅ 零配置
- ✅ 高安全
- ✅ 自动管理
- ✅ 无忧使用

这就是为什么您可以专注于开发，而不用担心API密钥和费用问题的原因！🚀
