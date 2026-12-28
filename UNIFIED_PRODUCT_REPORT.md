# KnowledgePilot V3.0 历史清理报告

此文件保留 V3.0 验收记录。V3.1 运行配置与临时访客隔离见 [当前启动说明](KNOWLEDGEPILOT_FEATURE_IMPLEMENTATION_REPORT.md)。

## 统一产品功能清单

|入口|保留的操作|本地实拍|
|---|---|---|
|知识问答|选择库与文档范围、多轮提问、普通或深度推理、原文引用、手动重试、新建对话|[首页](feature_ui/unified-home.png)|
|知识库|创建、编辑、查看数量及状态、搜索、删除空库；PDF/TXT/MD 上传、预览、重处理、筛选、删除确认|[默认库](feature_ui/unified-library.png)|
|问答历史|回看本次会话、已有历史答案与引用，不重新生成|[历史](feature_ui/unified-history.png)|
|我的收藏|回答复制、赞踩互斥、收藏快照、详情及取消收藏|[收藏](feature_ui/unified-favorites.png)|
|系统设置|查看运行范围、使用深度推理开关、外观和历史说明|[设置](feature_ui/unified-settings.png)|

## 清理结果

应用不再读取 KNOWLEDGEPILOT_PRIVATE_MODE。删除按版本分配的页面、只读文档入口和两条提交路径。旧入口模块重命名为 conversation_ui.py 与 model_gateway.py。library_ui.py 仅指向统一管理页。旧目录名保留以避免中断历史数据及预算连续性。

KP_DEVELOPER 只控制独立研发入口，产品能力不随其切换。开启后保留检索测试、高级调试、评测实验与记录、失败案例、内部配置。开发功能仍受知识库作用域约束。

## 数据与权限边界

- 本机已登记的默认库与新库走同一个 Catalog。原 data 与 work/public_demo_index 的文档哈希集合、examples 原件及目录内登记的 3 个 SHA-256 全部一致。目录 3 个片段，SQLite 完整性 ok。旧示例索引保留在磁盘，应用不再加载它。没有重建向量、删除文档或改写历史实验。
- 当前服务端只绑定一个工作区。知识库 ID 确定集合，文件按库 ID 与文档 ID 联合查询，服务端限定原件路径并校验内容哈希。检索仅接受就绪集合，模型调用前再次核实所有证据的库 ID。文档使用 10 MiB 上限。删除文件需确认，删除空库前也需确认。
- 统一逻辑关联为工作区、库、文档、片段、回答及引用。实时回答保存库 ID、回答 ID 与命中元数据。历史回放读取同一消息，收藏引用同一回答 ID 并保留当时快照。旧示例未记录的原始片段不补造。存储介质仍有区别，知识目录使用 SQLite 与 Chroma，当前历史只在会话，收藏和评价保存在浏览器。旧同源记录首次加载时按键复制，不删除原记录。同源含协议、主机及端口，其他端口的浏览器数据无法自动读取。
- 没有登录认证、账户同步、RBAC 或多租户授权。工作区标识由服务端目录派生，只用于命名空间，不能充当用户身份。应用检查监听地址，只支持本机回环。禁止通过代理或隧道共享，其他本机使用者仍可能访问同一资料。未来应由服务端验证身份、绑定所有者，逐项授权文件、库、历史、收藏及控制台。
- 模型密钥仅在服务端处理。所有界面问答共用限额，KP_DAILY_CALLS 优先，未配置时兼容旧预算变量 KP_PUBLIC_DAILY_CALLS，默认 20 次/UTC 日。每分钟单会话 5 次、同账本 10 次，同时 2 次。缓存按库、实际证据、历史、模型和推理选项区分。用量账本 work/public_usage.sqlite3 不清空。仅覆盖同一账本，不是跨实例金额上限。独立命令行实验不属于产品问答入口。

## 验证

测试从上轮 36 项扩展至 40 项，最终全部通过（9.531 秒）。包括旧开关两种取值的相同入口、跨库拒绝、零预算阻断两种推理、缓存隔离、限频、引用、错误重试、开发入口与 252 条检索记录。浏览器访问 http://127.0.0.1:8542 ，逐页检查五个入口，未在原库执行写入测试。此次未向付费服务发送真实请求。未推送、未部署。

## 本轮修改文件

- 运行配置与入口：.streamlit/config.toml、.env.example、app.py。
- 知识与页面：knowledge.py、workspace_ui.py、library_ui.py、chat_ui.py、answer_tools.py、conversation_ui.py（原 public_demo.py）。
- 模型：model_gateway.py（原 public_generation.py）、streaming.py。
- 测试：test_public.py、test_public_safety.py、test_layout_metrics.py、test_v13.py。浏览器脚本 work/unified_view.py 和 feature_ui/unified-*.png。
- 产品设计：KNOWLEDGEPILOT_PRODUCT_IA_MAP.md、KNOWLEDGEPILOT_PRODUCTIZATION_REPORT.md、KNOWLEDGEPILOT_FEATURE_IMPLEMENTATION_REPORT.md、KNOWLEDGEPILOT_FULL_UI_MAP.md、KNOWLEDGEPILOT_UI_IMPLEMENTATION_MAP.md、KNOWLEDGEPILOT_PAGE_DESIGN_PLAN.md、KNOWLEDGEPILOT_DESIGN_SYSTEM.md。
- 说明与验收：README.md、KNOWLEDGE_BASE_MANAGEMENT_REPORT.md、KNOWLEDGE_BASE_DATA_MODEL.md、KNOWLEDGE_BASE_MIGRATION_REPORT.md、FAVORITES_FEATURE_REPORT.md、CHAT_UX_REPORT.md、MODEL_COST_CONTROL_REPORT.md、PUBLIC_LLM_GENERATION_REPORT.md、KNOWLEDGEPILOT_FEATURE_ACCEPTANCE.md、AUTOMATED_TEST_REPORT.md、本报告。旧实验报告与旧截图作为历史资料保留。
