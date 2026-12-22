# KnowledgePilot V1.4

[产品架构](portfolio/product.svg) · [技术架构](portfolio/technical.svg) · [业务流程](portfolio/flow.svg) · [评测](portfolio/evaluation.md) · [选型与成本](portfolio/cost.md) · [安全](portfolio/security.md) · [复盘](portfolio/review.md)

私有问答对指代和省略类追问补充上一条用户问题，记录原文、实际检索文本和耗时，无新增模型 Token。该规则不保证能消解复杂指代。公开演示保留实时免费检索，不开放上传和付费生成。

[24 道候选题](portfolio/candidates.json) 覆盖八类场景，均为 AI 生成、待人工审核。历史 252 次检索与新候选集分开统计。[脱敏逐题结果](public_data/retrieval_results.json) 可用于复核策略与参数组合。前后版本没有同条件提升数据。

个人 RAG 知识库助手 · AI 产品经理作品集

[在线 Demo](https://knowledgepilot-ai.streamlit.app) · [GitHub](https://github.com/Hery123zxcs/KnowledgePilot)

## 产品体验

四个模块：知识问答、文档管理、检索调试、评测实验。支持文档来源追溯、Vector/BM25/Hybrid对照、参数筛选和真实调用指标导出。

公开 Demo 首次访问自动索引虚构资料，支持免费实时检索与单独标注的历史模型回答回放。禁止访客上传、删除和付费生成。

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
  F --> G[公开模式：原文检索展示]
  F --> H[私有模式：DeepSeek流式回答与引用校验]
```

## 真实检索实验

21题 × 3策略 × Chunk Size 200/500字符 × Top-K 2/5 = 252次；Overlap 40字符。

在线评测读取public_data/retrieval_results.json，数据由真实evaluation_results.json字段白名单投影生成，没有修改数值。来源文件SHA256记录于public_data/provenance.json；原始实验文件不公开且不覆盖。

两份历史记录核验得出平均文档级召回率 Vector 98.68%、BM25 94.08%、Hybrid 96.05%。无答案题不参与均值。召回率不代表答案准确率。[验收报告](portfolio/delivery.md)

## 部署与本地运行

建议Python 3.11，Streamlit入口app.py。云端会下载Embedding模型，首次启动可能较慢。公开索引存储于work/public_demo_index，云端重启丢失后可重建。请不要在公开实例配置KNOWLEDGEPILOT_PRIVATE_MODE=true。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

仅在可信单用户本地环境使用完整上传及模型功能：设置KNOWLEDGEPILOT_PRIVATE_MODE=true，并通过环境变量配置DEEPSEEK_API_KEY、DEEPSEEK_MODEL。不要提交.env或Streamlit secrets。私有模式没有多租户鉴权与全局付费配额，不适合公开开放。

## 复现与局限

evaluate.py运行252次本地检索，使用独立子进程释放Windows索引句柄。不要未经预算运行--llm。公开结果不自动触发任何付费评测。

基础测试：python -m unittest test_evaluate test_public；原私有界面测试需设置KNOWLEDGEPILOT_PRIVATE_MODE=true。

扫描PDF需先OCR；引用编号校验不等于语义引用准确性；提示词防御不能保证完全抵抗注入；检索阈值未校准。Git历史扫描覆盖常见密钥格式，不是绝对无泄漏证明。云端四页交互与当前截图验收状态见RELEASE_CHECK.md。
