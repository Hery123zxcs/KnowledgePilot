# Windows 评测索引清理修复

2026-12-07：evaluate.py 改为父进程负责目录和结果、独立Python子进程负责每种Chunk Size的Chroma索引。父进程不导入Chroma；每个子进程退出后由操作系统释放原生HNSW文件句柄，再清理对应临时目录。无需关闭浏览器或Streamlit。未使用Chroma私有关闭API，未删除用户data。

原问题：TemporaryDirectory退出时，当前进程的Chroma客户端及原生索引可能仍持有data_level0.bin；关闭其他应用不能释放该评测进程自己的句柄。

每题结果先原子写入worker的rows.json，父进程在子进程结束后合并到evaluation_results.json。旧结果预先备份到reports/evaluation_backup_*.json。子进程失败仍收集已完成结果，保留原始stderr/traceback并非零退出；清理失败单独报告，不能覆盖原始错误。无主异常时清理错误仍抛出，最多5次有界重试，不静默忽略。

实际验证：evaluate.py退出码0，完成252次本地检索；未使用--llm，未调用真实模型。test_evaluate三项测试通过：原子JSON写入、原始错误与部分结果在清理失败时保留、拒绝清理用户data。完整成功退出表示两个临时索引均完成清理。本次不能追溯之前失败运行中是否还存在其他原始异常；以后失败会直接保留相关错误。

运行：.\.venv\Scripts\python.exe evaluate.py

结果：evaluation_results.json。中途失败时该文件只包含实际完成的部分结果，应结合命令退出码判断是否完成。
