# KnowledgePilot 统一信息架构

一个工作区，一套入口。默认进入知识问答。所有操作以服务端配置的当前目录为边界。

|产品入口|用户任务|实际实现|
|---|---|---|
|知识问答|选库、限制文档范围、提问、追问、查看引用、新建对话|chat_ui → Scoped.search → model_gateway → streaming|
|知识库|创建、改名、搜索、查看计数、删除空库。在选中库下管理文档|workspace_ui → Catalog|
|问答历史|回看本次连接的问答与引用，阅读标注的历史示例|conversation_ui.history|
|我的收藏|查看回答快照、证据和收藏时间，取消收藏|answer_tools|
|系统设置|底部入口，选择深度推理、查看外观和存储提示|app.py|

开发控制台由服务端 KP_DEVELOPER 启用。检索测试、高级检索设置、评测实验、评测记录、失败案例、模型配置及系统调试配置沿用独立导航。URL 参数不能开启开发功能。该开关作用于整个进程，不能区分访问者身份。

[数据与权限](UNIFIED_PRODUCT_REPORT.md) · [页面计划](KNOWLEDGEPILOT_PAGE_DESIGN_PLAN.md)
