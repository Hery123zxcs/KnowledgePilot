# KnowledgePilot

面向 AI 产品经理作品集的个人 RAG 工作台原型。包含文档管理、问答、检索调试和评测实验。当前代码尚未完成环境运行验证，见 TEST_REPORT.md。

## 启动

建议 Python 3.11。在项目目录执行：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# 编辑 .env，填写 DEEPSEEK_API_KEY
streamlit run app.py
```

首次启动会下载多语言 Embedding 模型，需要网络与足够磁盘空间。将 examples 下三个 Markdown 文件上传即可试用。没有密钥仍能检索，但问答会明确报错。默认 Chroma 数据保存在项目 data 目录；请勿提交个人数据和密钥。

## 设计与边界

PDF 逐页提取，字符窗口不跨页；页码从1开始，文本文件不显示页码。Chunk Size/Overlap 单位为 Unicode 字符，不是 Token。扫描件需要先 OCR。UTF-8 文本支持中文。内容 SHA256 去重；同内容修改切分参数会更新片段。同名不同内容作为独立文档保留，需要删除旧版本。向量持久化；BM25 每次检索从持久化片段重建，适用于小型个人库。

混合检索使用候选池至少20条的 RRF，常数60。不同检索器分数不在同一量纲。模型只能引用实际检索片段，界面展示对应原文。代码验证引用编号存在，但不证明事实与引用语义一致；提示词隔离不能保证完全阻断注入，需要人工复核。无证据拒答由模型判断，尚未校准相似度阈值。所有引用原文均由索引提供，不由模型伪造。

## 对照实验

```powershell
python evaluate.py
python evaluate.py --llm
```

固定21题、三种策略、Chunk Size 200/500、Top-K 2/5，共252次检索。Overlap固定40字符。--llm 会执行最多252次付费真实调用。结果逐条保存到 evaluation_results.json，并在评测页面显示。指标为参考文档集合召回率；无答案题召回记为null。原文片段、耗时、真实生成及可获取Token均保存，回答准确率、冲突处理和注入抵抗需人工根据标准答案复核，不用字符串相等伪装语义评分。

生产使用前应增加上传大小限制、并发写锁、索引更新事务、权限隔离和评测集独立性验证。当前示例是虚构规则，不能作为实际产品政策。依赖采用有上界的兼容区间，尚未生成经验证的锁定文件。
