import time
import streamlit as st
from core import Store, answer, APIError
import public_demo

st.set_page_config(page_title='KnowledgePilot',layout='wide')
from pathlib import Path
st.markdown('<style>'+Path(__file__).with_name('theme.css').read_text(encoding='utf-8')+'</style>',unsafe_allow_html=True)
st.sidebar.title('KnowledgePilot')
st.sidebar.caption('知识工作台　/　V1.4')
debug=st.sidebar.toggle('开发调试模式',value=False,key='kp_debug')

@st.cache_resource
def database():
    if not public_demo.enabled(): return Store()
    db=Store(Path(__file__).parent/'work'/'public_demo_index')
    for file in (Path(__file__).parent/'examples').glob('*.md'):
        db.ingest(file.name,file.read_bytes())
    return db
try: db=database()
except Exception as e:
    st.error(f'索引初始化失败：{e}'); st.stop()
page=st.sidebar.radio('工作区',['知识问答','文档管理','检索调试','评测实验'],format_func=lambda x:{'知识问答':'◯  知识问答','文档管理':'▱  文档管理','检索调试':'⌕  检索调试','评测实验':'▥  评测实验'}[x],label_visibility='collapsed')
with st.sidebar.expander('高级检索设置',expanded=False):
    mode=st.selectbox('检索策略',['hybrid','vector','bm25'])
    k=st.slider('Top-K（片段数量）',1,20,5)
def show(hits):
    for i,h in enumerate(hits,1):
        m=h['metadata']
        with st.expander(f"[{i}] {m['name']} · 页码 {m['page'] or '不适用'} · 分数 {h['score']:.4f}"):
            st.text(h['text']); st.caption(f"字符起点：{m['start']}；策略：{mode}")
    st.caption('向量分数为余弦相似度；BM25 为词项相关度；混合分数为 RRF（常数60），不同策略分数不可直接比较。')
if page=='文档管理':
    if public_demo.enabled():
        st.info('公开演示仅使用预置虚构资料，不接受访客上传或删除，避免跨访客数据泄露。')
        for file in (Path(__file__).parent/'examples').glob('*.md'):
            with st.expander(file.name): st.text(file.read_text(encoding='utf-8'))
        st.stop()
    size=st.number_input('Chunk Size（Unicode 字符）',100,4000,500)
    overlap=st.number_input('Chunk Overlap（Unicode 字符；PDF 不跨页）',0,1000,80)
    uploads=st.file_uploader('上传 UTF-8 文本或文本型 PDF',type=['pdf','txt','md'],accept_multiple_files=True)
    if st.button('建立或更新索引'):
        for f in uploads:
            try: st.success(f'{f.name}：写入 {db.ingest(f.name,f.getvalue(),size,overlap)} 个片段（0 表示已存在）')
            except Exception as e: st.error(str(e))
    docs={m['hash']:m['name'] for m in db.c.get()['metadatas']}
    for digest,name in docs.items():
        a,b=st.columns([5,1]); a.write(name)
        if b.button('删除',key=digest): db.c.delete(where={'hash':digest}); st.rerun()
elif page=='知识问答':
    st.header('知识问答')
    st.caption('从文档中查找信息，展开编号证据核对原文，遇到冲突时请回到来源确认。')
    if public_demo.enabled(): public_demo.render(db,mode,k)
    else:
        from chat_ui import chat
        st.info('本地问答 · 检索后请求真实模型生成，可能产生费用。引用校验完成后可核对原文。')
        chat(db,mode,k,debug)
elif page=='检索调试':
    q=st.text_input('检索问题')
    if st.button('检索') and q:
        t=time.perf_counter()
        show(db.search(q,k,mode))
        st.caption(f'检索耗时 {time.perf_counter()-t:.3f} 秒')

else:
    from evaluation_ui import render
    render(debug)
