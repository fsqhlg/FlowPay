# 单轮文档检索对照实验

**问题**　当多段相似文本来自同一篇文档时，如何在保留 10 个片段的前提下让更多目标文档进入结果？

**设置**　使用项目自带的开发集 24 题观察问题并确定策略，随后在独立测试集 96 题上比较。知识库包含 100 篇文档和 712 个向量，嵌入模型为 `qwen3-embedding:0.6b`，向量维度 1024。两种策略共享同一份候选排序。

- 基线直接截取前 10 个片段。
- 对照策略按相似度遍历前 30 段，每篇优先取至多 2 段。若无法凑齐 10 段，再按原始排名从暂时跳过的片段补齐。筛选函数只接收片段 ID 及排名，不读取题型和标准答案。
- 每题先去重目标文档，再累加命中数和目标数计算召回率。完整命中率按题计，要求结果覆盖该题的所有目标。小节沿用[上游证据对齐规则](../../scripts/benchmark/evidence.py)，无法映射的目标保留在分母中。

## 复现

合成测试只需 Python 标准库。在仓库根目录运行 `python -m unittest discover -s experiments/retrieval -v`。

要复算真实题库的结果，先按[启动说明](../../README.md)准备数据包并启动本地 Compose 服务。在仓库根目录执行以下命令。若使用压缩包，请先把 `.env` 中的 `FLOWPAY_DATASET_ROOT` 指向已解压的数据目录，以便 Compose 解析挂载路径。

```bash
mkdir -p var
docker compose exec -T backend python - < experiments/retrieval/collect.py > var/candidates.jsonl
python3 experiments/retrieval/compare.py var/candidates.jsonl
```

Windows PowerShell 也可以在仓库根目录执行以下命令。

```powershell
New-Item -ItemType Directory -Force -Path var | Out-Null
Get-Content -Raw -Encoding utf8 experiments/retrieval/collect.py | docker compose exec -T backend python - | Set-Content -Encoding utf8 var/candidates.jsonl
python experiments/retrieval/compare.py var/candidates.jsonl
```

[采集脚本](collect.py)访问 Compose 内的 Ollama 与 PostgreSQL，不调用聊天模型。候选文件记录排名、片段编号和证据对齐结果，保存在 Git 忽略的 `var/` 目录。已生成该文件时可单独运行[评分脚本](compare.py)。

## 汇总结果

| 分组 | 策略 | 文档召回率 | 小节召回率 | 文档全部命中 | 小节全部命中 |
|---|---|---|---|---|---|
| 开发集 | Top-10 | 22/34 (64.7%) | 14/34 (41.2%) | 13/24 (54.2%) | 6/24 (25.0%) |
| 开发集 | 按文档筛选 | 26/34 (76.5%) | 14/34 (41.2%) | 17/24 (70.8%) | 7/24 (29.2%) |
| 测试集 | Top-10 | 90/136 (66.2%) | 60/136 (44.1%) | 54/96 (56.3%) | 35/96 (36.5%) |
| 测试集 | 按文档筛选 | 110/136 (80.9%) | 60/136 (44.1%) | 71/96 (74.0%) | 32/96 (33.3%) |
| 简单检索 | Top-10 | 39/56 (69.6%) | 31/56 (55.4%) | 39/56 (69.6%) | 31/56 (55.4%) |
| 简单检索 | 按文档筛选 | 47/56 (83.9%) | 26/56 (46.4%) | 47/56 (83.9%) | 26/56 (46.4%) |
| 跨文档 | Top-10 | 51/80 (63.8%) | 29/80 (36.3%) | 15/40 (37.5%) | 4/40 (10.0%) |
| 跨文档 | 按文档筛选 | 63/80 (78.8%) | 34/80 (42.5%) | 24/40 (60.0%) | 6/40 (15.0%) |

跨文档题中，按文档筛选后找齐所有目标文档的题数从 15 增至 24。简单检索题中，目标小节命中从 31 降至 26。限制单篇文档的名额可能挤掉同一文档内真正相关的小节，因此这项实验未改动在线查询策略。

实验未控制每个片段的长度，也未评估回答准确率、延迟或 Token 成本。数据包、候选文件和逐题标准答案均不随仓库发布。
