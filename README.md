# KnowledgePilot

个人 RAG 知识库助手 · AI 产品经理作品集

[在线 Demo](https://knowledgepilot-ai.streamlit.app) · [GitHub](https://github.com/Hery123zxcs/KnowledgePilot)

## 产品体验

四个模块：知识问答、文档管理、检索调试、评测实验。支持文档来源追溯、Vector/BM25/Hybrid对照、参数筛选和真实调用指标导出。

公开Demo默认无需API Key：首次访问自动索引仓库中的虚构示例资料，提供实时检索原文。**这不是实时模型回答，也不是历史回答回放。** 尚无核实后的公开历史回答资料，因此不伪造回放。公开模式不接受上传或删除，不提供付费模型调用；访客不会共享私人上传文件或使用作者密钥。

普通/深度推理的真实Token、耗时及成本对照尚未收集齐全，不展示模拟比较。私有模式可导出逐轮实际实验记录，缺失Token或可靠价格时保持null。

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

页面按选定参数计算文档级召回百分比与平均检索毫秒。**文档级召回率不是答案准确率**；无答案题不参与召回均值。人工质量、安全性评分及模型对照尚未完成，不声称准确率或性能提升。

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
