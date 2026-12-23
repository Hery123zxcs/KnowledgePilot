import os
import time
import streamlit as st
from core import APIError
from streaming import generate, retrieval_question
from experiment_metrics import record, redact
import json

def render_message(message, debug):
    with st.chat_message(message['role']):
        if message['role']=='assistant' and not message.get('failed'):
            st.caption('模型生成 · 已保存的对话内容，请展开下方引用核对')
        st.markdown(message['content'])
        for number in message.get('citations',[]):
            h=message['hits'][number-1]; m=h['metadata']
            with st.expander(f"[{number}] {m['name']} · {('第'+str(m['page'])+'页') if m['page'] else '文本'}"):
                st.text(h['text'])
        if debug and message.get('metrics'):
            with st.expander('开发诊断'):
                st.json(message['metrics'])
                for h in message.get('hits',[]):
                    st.caption(f"{h['metadata']['name']} · {h['score']:.4f}")
                    st.text(h['text'])

def chat(db, mode, k, debug):
    if 'experiments' not in st.session_state: st.session_state.experiments=[]
    if debug:
        st.sidebar.caption('费用仅在 pricing.json 有已核实且未过期的模型价格时估算；缺失Token保持未知。记录保留至会话结束。')
        st.sidebar.download_button('导出问答实验记录',json.dumps(redact(st.session_state.experiments),ensure_ascii=False,indent=2),file_name='knowledgepilot_qa_experiments.json',mime='application/json',disabled=not st.session_state.experiments)
    if 'messages' not in st.session_state: st.session_state.messages=[]
    if 'pending' not in st.session_state: st.session_state.pending=None
    if st.sidebar.button('新建对话',icon=':material/add:',disabled=st.session_state.pending is not None):
        st.session_state.messages=[]
        st.rerun()
    reasoning=st.sidebar.toggle('深度推理',value=False)
    model=os.getenv('DEEPSEEK_REASONING_MODEL' if reasoning else 'DEEPSEEK_MODEL','deepseek-flash').strip()
    if debug: model=st.sidebar.text_input('模型名称',model)
    docs={m['hash']:m['name'] for m in db.c.get()['metadatas']}
    scope=st.sidebar.multiselect('文档范围（留空为全部）',list(docs),format_func=lambda h:docs[h]+' · '+h[:6])
    for message in st.session_state.messages: render_message(message,debug)
    if not st.session_state.messages:
        st.subheader('可以这样提问')
        st.write('这份文档的主要结论是什么？　·　哪些条款存在冲突？　·　有哪些办理时限？')
    q=st.chat_input('向知识库提问，或继续追问…',disabled=st.session_state.pending is not None,max_chars=4000)
    if q and st.session_state.pending is None:
        st.session_state.pending={'q':q,'mode':mode,'k':k,'model':model,'reasoning':reasoning,'scope':scope}
        st.rerun()
    if st.session_state.pending:
        task=st.session_state.pending
        q=task['q']; history=[m for m in st.session_state.messages if not m.get('failed')]
        st.session_state.messages.append({'role':'user','content':q})
        render_message(st.session_state.messages[-1],debug)
        with st.chat_message('assistant'):
            state=st.empty(); preview=st.empty()
            started=time.perf_counter(); retrieval_seconds=None; generation_start=None
            try:
                state.caption('正在检索…')
                started=time.perf_counter()
                query=retrieval_question(q,history)
                rewrite_seconds=time.perf_counter()-started
                hits=db.search(query,task['k'],task['mode'],task['scope'])
                retrieval_seconds=time.perf_counter()-started
                state.caption('正在生成…（流式预览，完成后校验引用）')
                generation_start=time.perf_counter()
                result=generate(q,hits,lambda s:preview.markdown(s+' ▌'),task['reasoning'],task['model'],history)
                metrics=record(task,result,retrieval_seconds,time.perf_counter()-started)
                metrics.update(original_query=redact(q),retrieval_query=redact(query),rewrite_seconds=rewrite_seconds,rewrite_tokens=0)
                st.session_state.experiments.append(metrics)
                st.session_state.messages.append(dict(role='assistant',content=result['text'],hits=hits,citations=result['citations'],metrics=metrics))
                state.empty(); preview.empty()
            except Exception as exc:
                preview.empty(); state.empty()
                message=str(exc) if isinstance(exc,APIError) else '请求失败，请检查配置或网络后重试。'
                metrics=record(task,{'seconds':time.perf_counter()-generation_start if generation_start else None},retrieval_seconds,time.perf_counter()-started,'failed')
                st.session_state.experiments.append(metrics)
                st.session_state.messages.append({'role':'assistant','content':message,'failed':True,'metrics':metrics})
            finally:
                st.session_state.pending=None
        st.rerun()
