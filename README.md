# FlowPay 智能技术支持助手

商户反馈“支付已经成功，为什么我的服务器没收到 Webhook？”时，需要同时查清平台规则、具体订单和回调日志。FlowPay 是面向模拟支付平台的 Agentic RAG 应用，支持规则咨询、故障调查和多轮追问。

**技术栈**　Python · FastAPI · Function Calling · PostgreSQL / pgvector · SQLite · React / TypeScript · SSE · Docker Compose

[多源调查](backend/src/flowpay/workflows/s3.py) · [多轮协作](backend/src/flowpay/workflows/s4.py) · [检索实验与复现](experiments/retrieval/) · [部署说明](docs/setup.md)

## 一次 Webhook 排查

1. 用户提供账户、环境和支付编号。助手核实支付状态，查询关联事件。
2. 根据返回的 `event_id` 查询投递记录，再用 `delivery_id` 查询尝试日志，用 `endpoint_id` 核对端点配置。
3. 根据实际的响应码和投递状态查阅产品文档，解释是否还会重试。缺少必要条件时，助手通过 `ask_user` 追问。

这是一个可能的查询顺序。每轮模型根据已有结果选择工具，程序检查参数、重复查询和调用次数。

| 关注点 | 实现与代码入口 |
| --- | --- |
| 调查范围 | [工具与数据源](backend/src/flowpay/core/data_sources/)提供只读访问。S3、S4 提供 2 个文档、4 个业务表和 3 个日志查询工具。 |
| 条件更正 | [S4 工作流](backend/src/flowpay/workflows/s4.py)在用户切换账户或环境时清理未重新提供的旧编号，基于已提交的检查点恢复调查。 |
| 重复提交与中断 | [运行管理](backend/src/flowpay/core/execution/)利用会话锁和请求标识处理重复提交。中断后可以显式重跑，外部调用可能再次执行。 |
| 结果追溯 | [事件日志](backend/src/flowpay/core/event_log/)记录模型与工具调用。[前端轨迹](frontend/src/components/run-trace.tsx)展示执行过程，断线后按序号补读已持久化的事件。 |

## 离线实验 · 给不同文档留出检索名额

相似度排名前十的片段有时来自同一篇文档，导致跨文档问题漏掉另一项依据。实验从前 30 个候选中按排名筛选，每篇优先保留至多 2 段，剩余名额按原始排名回填。两组最终均返回 10 个片段。

| 指标 | 原始 Top-10 | 按文档筛选 |
| --- | ---: | ---: |
| 96 道测试题的目标文档召回率 | 90/136（66.2%） | **110/136（80.9%）** |
| 40 道跨文档题中找齐目标文档的比例 | 15/40（37.5%） | **24/40（60.0%）** |
| 96 道测试题的目标小节召回率 | 60/136（44.1%） | 60/136（44.1%） |

文档覆盖有所增加，但找齐所有目标小节的题数由 35 道降至 32 道。实验保留在独立目录，默认工作流未变更。以上数据仅衡量单次检索，未测量最终回答准确率。

### 无需密钥即可验证

在仓库根目录使用 Python 3.12 运行以下命令。四个合成样例覆盖片段选择、名额回填和文档与小节的计分差异。

```bash
python -m unittest discover -s experiments/retrieval -v
```

### 运行完整应用

需要 Docker Compose、Python 3.12、兼容 OpenAI 接口的模型密钥及单独提供的教学数据包。复制 `.env.example` 为 `.env` 并填写 `FLOWPAY_MODEL_API_KEY`、`FLOWPAY_DATASET_ROOT`。数据包和密钥均未随仓库提供。

```powershell
# Windows PowerShell
$env:STAGE = "s4"
python scripts/start.py
```

```bash
# macOS / Linux
STAGE=s4 python3 scripts/start.py
```

打开 <http://127.0.0.1:5173/>。实际对话可能产生模型调用费用。更多启动方式见[部署说明](docs/setup.md)。

## 项目来源

基于程序员 Carl 的 [KamaAgenticRAG](https://github.com/youngyangyang04/KamaAgenticRAG/tree/fdeda6b7261cd6e03fbcab930b31f1a780372542)，保留上游代码和 [MIT 许可](LICENSE)。本仓库补充了 Windows 下 Docker 启动脚本的兼容性调整、离线检索对照实验和回归测试。
