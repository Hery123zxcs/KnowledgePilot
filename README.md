# KnowledgePilot V3.1 · AI 知识库助手

[统一产品说明](UNIFIED_PRODUCT_REPORT.md) · [启动和备份](KNOWLEDGEPILOT_FEATURE_IMPLEMENTATION_REPORT.md)

默认按浏览器会话分配临时工作区，示例资料按会话复制。刷新或断开可能丢失数据，请勿上传敏感资料。没有账号系统。作品集实验与图表保留历史版本。

[产品架构](portfolio/product.svg) · [技术架构](portfolio/technical.svg) · [业务流程](portfolio/flow.svg) · [评测](portfolio/evaluation.md) · [选型与成本](portfolio/cost.md) · [安全](portfolio/security.md) · [复盘](portfolio/review.md)

问答对指代和省略类追问补充上一条用户问题，记录原文、实际检索文本和耗时，无新增模型 Token。该规则不保证能消解复杂指代。

[24 道候选题](portfolio/candidates.json) 覆盖八类场景，均为 AI 生成、待人工审核。历史 252 次检索与新候选集分开统计。[脱敏逐题结果](public_data/retrieval_results.json) 可用于复核策略与参数组合。前后版本没有同条件提升数据。

个人 RAG 知识库助手 · AI 产品经理作品集

[在线 Demo](https://knowledgepilot-ai.streamlit.app) · [GitHub](https://github.com/Hery123zxcs/KnowledgePilot)

## 产品体验

工作区包含知识问答、知识库、问答历史、我的收藏和系统设置。文档在库内管理。研发工具由 KP_DEVELOPER 独立控制。

同一 deepseek-flash 的 [六次真实调用](portfolio/paired.json) 中，普通与推理模式平均生成耗时分别为 0.752 秒和 0.911 秒。每模式仅三题，不能外推。价格未核实，保留 Token 和成本公式。

## 界面截图

尚未完成当前线上版本截图核验，暂不使用设计稿冒充运行截图。直接访问上方Demo查看实际界面。

## 技术架构

```mermaid
flowchart LR
  A[PDF / TXT / Markdown] --> B[PyMuPDF与字符切分]
  B --> C[多语言Sentence Transformers]
  C --> D[Chroma持久化索引]
  B --> E[BM25]
  D --> F[Vector / BM25 / RRF Hybrid]
  E --> F
  F --> G[库范围与预算检查] --> H[DeepSeek 流式回答与引用校验]
```

## 真实检索实验

21题 × 3策略 × Chunk Size 200/500字符 × Top-K 2/5 = 252次；Overlap 40字符。

在线评测读取public_data/retrieval_results.json，数据由真实evaluation_results.json字段白名单投影生成，没有修改数值。来源文件SHA256记录于public_data/provenance.json；原始实验文件不公开且不覆盖。

两份历史记录核验得出平均文档级召回率 Vector 98.68%、BM25 94.08%、Hybrid 96.05%。无答案题不参与均值。召回率不代表答案准确率。[验收报告](portfolio/delivery.md)

## 部署与本地运行

建议 Python 3.11，从项目目录运行。默认使用临时目录。本机原有资料请按照[启动指南](KNOWLEDGEPILOT_FEATURE_IMPLEMENTATION_REPORT.md)显式开启本地持久化。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

服务端配置 DEEPSEEK_API_KEY、DEEPSEEK_MODEL 和 KP_DAILY_CALLS。请勿提交 .env 或密钥，本地持久化入口不得对外开放。

## 复现与局限

evaluate.py运行252次本地检索，使用独立子进程释放Windows索引句柄。不要未经预算运行--llm。公开结果不自动触发任何付费评测。

回归测试使用 python -m unittest discover。

扫描PDF需先OCR；引用编号校验不等于语义引用准确性；提示词防御不能保证完全抵抗注入；检索阈值未校准。Git历史扫描覆盖常见密钥格式，不是绝对无泄漏证明。云端四页交互与当前截图验收状态见RELEASE_CHECK.md。
