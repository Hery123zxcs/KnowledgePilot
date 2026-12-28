# KnowledgePilot 统一工作区实施记录

[功能及权限清单](UNIFIED_PRODUCT_REPORT.md) · [信息架构](KNOWLEDGEPILOT_PRODUCT_IA_MAP.md) · [文档流程](DOCUMENT_MANAGEMENT_REPORT.md) · [检索隔离](MULTI_KB_RETRIEVAL_REPORT.md)

## 云端默认运行

入口 app.py。每条会话拥有独立临时目录、SQLite 目录库和独立 Chroma 集合，共享本地编码器与全站调用预算。会话资源释放时清理对应集合和目录。刷新可能开启新工作区，旧浏览器收藏不自动合并。进程异常退出不保证即时清理。禁止上传敏感资料。不得在云端启用本地持久化。

## 本机持久化运行

在 KnowledgePilot 根目录执行以下命令。首次检查可将预算设为零。正式使用时设置合适的每日上限并配置服务端 DEEPSEEK_API_KEY，重启生效。不要并行启动多个进程写同一目录。

~~~powershell
$env:KP_LOCAL_WORKSPACE='1'
$env:KP_DAILY_CALLS='0'
$env:KP_DEVELOPER='false'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8542
~~~

原库已登记，重复启动不导入。请同时备份 data、work/private_catalog、examples，保留 work/public_usage.sqlite3 账本。不要清空 work。其他机器迁移前先核实旧目录和原件，见 [迁移说明](KNOWLEDGE_BASE_MIGRATION_REPORT.md)。

研发使用 KP_DEVELOPER=true 重启同一入口。
