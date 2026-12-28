# V3.1 多对话架构

## 数据与迁移

原 catalog.sqlite3 有 knowledge_bases、documents、chunks 三张表。先在内存副本重复执行迁移两次，再在正式入口初始化时使用 BEGIN IMMEDIATE 与 IF NOT EXISTS 增表，未重建旧表或向量。按工作区备份整个目录，恢复时使用同一时点的 data 和 work/private_catalog。

|表|职责|
|---|---|
|conversations|UUID、首问压缩空白后前 36 字符标题、库外键、原库 ID 与名称、all / selected、指定文档 UUID 和名称、UTC 时间|
|messages|独立 UUID、对话外键、角色、正文、失败标志、指标及时间。按插入顺序回放|
|citations|以回答 ID 和原始编号唯一定位引用，保存文档和片段 ID、来源元数据、原文快照|

首次提交才建会话，标题不消耗模型调用。每轮结束用同一事务写入提问、回答和引用。失败保留问题并允许重试。生成期间强制断电可能留下空标题会话或丢失尚未提交的一轮。新建对话和切换历史清空待处理状态。最近对话按更新时间排列，历史支持搜标题和正文。恢复仅加载已保存消息和引用，不运行模型或重新搜索。未提供重命名。

删除对话需确认，数据库级联范围仅包括对应消息与引用。浏览器收藏持有 conversation_id、message_id、文档 ID 和快照，独立于对话删除。旧收藏没有文档 ID 时显示状态未核验。原有历史示例保留，旧版仅存在已断开连接内存里的临时消息无法追溯。

本机单用户，无登录隔离。消息、引用和调试指标以明文保存在当前工作区，注意限制磁盘及备份权限。文档删除不会擦除已保存的对话和收藏。

[初始页](feature_ui/31-start.png) · [最近对话](feature_ui/31-threads.png) · [重启恢复](feature_ui/31-restart.png) · [历史查询](feature_ui/31-history.png) · [收藏快照](feature_ui/31-snapshot.png)
