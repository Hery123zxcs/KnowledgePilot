# API 诊断修复

新增侧栏独立连接测试、配置检查、请求阶段提示、HTTP 状态码、非空回答解析检查和生成加载提示。检索结果在 API 调用前展示。连接超时10秒，读取超时45秒（读取超时不是整个请求的绝对时限）。异常使用固定中文说明，不输出原始请求头或响应正文。未删除或重建知识库。

当前官方模型名称为 deepseek-flash；已有环境变量或 .env 中的旧名称不会自动覆盖，需要自行更新 DEEPSEEK_MODEL。DEEPSEEK_BASE_URL 支持 https://api.deepseek.com 和其 /v1 路径。

PyMuPDF 导入改为 pymupdf。Chroma 关闭匿名遥测，并约束 posthog<6，避免旧 Chroma 调用新版 capture 签名导致异常。不升级 Chroma 主版本或迁移数据。

本轮本地执行入口仍返回 CreateProcessWithLogonW failed: 1920，未能验证安装依赖版本、发起真实请求或运行语法检查。请在本机运行 py_compile、pip check 和侧栏连接测试。不要将 API Key 或完整请求头粘贴到日志或反馈中。
