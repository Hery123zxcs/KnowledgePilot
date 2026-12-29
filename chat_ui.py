import os
import time
import streamlit as st
from core import APIError
from streaming import retrieval_question
from model_gateway import answer, Blocked
from experiment_metrics import record, redact
import json
from conversation_ui import sources,bubble,answer_text
import conversations as cv
from conversation_ui import choose

def render_message(message, debug):
    if message['role']=='user':
        bubble(message['content'])
        return
    with st.container(key='kp_answer_'+str(message.get('answer_id') or id(message))):
        answer_text(message['content'])
        sources(message)
        if message.get('answer_id'):
            from answer_tools import actions
            actions(message)
    if debug and message.get('metrics'):
        with st.expander('开发诊断'):
            st.json(message['metrics'])
            for h in message.get('hits',[]):
                if not h: continue
                st.text(h['metadata']['name'])
                st.text(h['text'])

def chat(c, mode, k, debug):
    if 'experiments' not in st.session_state: st.session_state.experiments=[]
    if debug:
        st.sidebar.caption('费用仅在 pricing.json 有已核实且未过期的模型价格时估算；缺失Token保持未知。记录保留至会话结束。')
        st.sidebar.download_button('导出问答实验记录',json.dumps(redact(st.session_state.experiments),ensure_ascii=False,indent=2),file_name='knowledgepilot_qa_experiments.json',mime='application/json',disabled=not st.session_state.experiments)
    s=st.session_state
    cid=s.get('cid')
    task=s.pop('pending',None)
    messages=[]
    q=None
    if not cid:
        bases={b['id']:b for b in c.bases()}
        if not bases:
            st.info('暂无知识库，请先创建。')
            st.button('创建知识库',on_click=lambda:s.update(kp_product='知识库',edit_base='new',detail=None))
            return
        with st.container(key='chat_start'):
            st.html('<div class="kp-hero">向你的知识库提问</div>')
            with st.container(key='kp_composer'):
                draft=st.text_area('向知识库提问',placeholder='向知识库提问，或继续追问…',max_chars=1200,
                                   label_visibility='collapsed',key='kp_draft')
                a,b,d=st.columns([2,3,1],vertical_alignment='center')
                base=a.selectbox('知识库',list(bases),format_func=lambda x:bases[x]['name'],label_visibility='collapsed')
                docs={d['id']:d for d in c.docs(base) if d['index_status']=='ready'}
                if not docs:
                    st.info('暂无已完成索引的文档。')
                    st.button('查看知识库',on_click=lambda:s.update(kp_product='知识库',detail=base))
                    return
                def display(i):
                    name=docs[i]['file_name']
                    return name+(' · '+i[:6] if sum(d['file_name']==name for d in docs.values())>1 else '')
                ids=b.multiselect('文档范围',list(docs),format_func=display,placeholder='全部文档',key='scope_'+base,label_visibility='collapsed')
                with d.container(key='kp_send'):
                    if st.button('发送',icon=':material/arrow_upward:',type='primary',help='发送') and draft.strip():
                        q=draft.strip()
            st.html('<div class="kp-examples-label">可以这样问</div>')
            with st.container(key='kp_examples'):
                cols=st.columns(3)
                for col,(tag,choice) in zip(cols,(('导流','在小红书上发微信号可以吗？'),('宣传','笔记里写全网最低价违规吗？'),('处置','哪些内容会被限制展示？'))):
                    if col.button(tag+'  \n'+choice,key='example_'+tag,width='stretch'): q=choice
            from html import escape
            chips=''.join(f'<span class="kp-chip"><b>{escape(d["file_type"].upper())}</b>{escape(d["file_name"])}</span>' for d in docs.values())
            st.html(f'<div class="kp-source-strip"><span>文档来源</span>{chips}</div>')
    else:
        try:
            thread=cv.get(c,cid)
            messages=cv.messages(c,cid)
        except ValueError as exc:
            st.warning(str(exc))
            st.button('新建对话',on_click=choose)
            return
        with st.container(key='kp_thread'):
            base=thread['knowledge_base_id']
            name=c.base(base)['name'] if base else thread['base_name']
            a,b=st.columns([5,1])
            from html import escape as _esc
            a.html(f'<span class="kp-chip">{_esc(name)} · {_esc("、".join(json.loads(thread["names"])) or "全部文档")}</span>')
            if b.button('删除对话'): s.confirm_chat=cid
            if s.get('confirm_chat')==cid:
                st.warning('将删除本对话的消息和引用，已收藏的快照不受影响。')
                if st.button('确认删除对话'):
                    cv.remove(c,cid)
                    choose()
                    st.rerun()
                if st.button('取消删除'): s.confirm_chat=None;st.rerun()
            for message in messages: render_message(message,debug)
            try: cv.scope(c,cid)
            except ValueError as exc:
                st.info(str(exc))
                return
            if messages and not messages[-1]['failed'] and not task:
                with st.container(key='kp_followups',horizontal=True):
                    for choice in ('违反会怎么处罚？','有例外情况吗？','展开说明'):
                        if st.button(choice,key='followup_'+choice): q=choice
            if messages and messages[-1]['failed'] and not task and st.button('重试'):
                q=messages[-2]['content']
        # Root-level chat_input docks to Streamlit's fixed bottom bar;
        # inside kp_thread it would scroll away with the conversation.
        q=q or st.chat_input('向知识库提问，或继续追问…',disabled=bool(task),max_chars=1200)
    if q and not task:
        if not cid:
            try: cid=cv.create(c,base,ids,q)
            except ValueError as exc: st.warning(str(exc));return
            choose(cid)
        reasoning=s.get('prefer_reasoning',False)
        if s.get('prefer_provider')=='scnet':
            reasoning=False
            model=os.getenv('SCNET_MODEL','SCNet-Max').strip() or 'SCNet-Max'
        else:
            var='DEEPSEEK_REASONING_MODEL' if reasoning else 'DEEPSEEK_MODEL'
            model=os.getenv(var,'deepseek-flash').strip()
            if debug: model=s.get('override_'+var,model)
        s.pending=dict(cid=cid,q=q,mode=mode,k=k,model=model,reasoning=reasoning,
                       scope=json.loads(cv.get(c,cid)['selected_document_ids']))
        st.rerun()
    if task and cid==task['cid']:
        q=task['q']
        history=[]
        for question,reply in zip(messages[::2],messages[1::2]):
            if reply['failed'] or any(h and h.get('unavailable') for h in reply.get('hits',[])):
                continue
            history.extend((question,reply))
        with st.container(key='kp_thread_live'):
            render_message(dict(role='user',content=q),debug)
            with st.container(key='kp_answer_streaming'):
                # Reserve space so streaming text growth doesn't shift layout.
                st.html('<style>.st-key-kp_answer_streaming{min-height:160px}</style>')
                state=st.empty(); preview=st.empty()
                started=time.perf_counter(); retrieval_seconds=None; generation_start=None
                try:
                    state.caption('正在检索…')
                    started=time.perf_counter()
                    query=retrieval_question(q,history)
                    rewrite_seconds=time.perf_counter()-started
                    hits=cv.search(c,cid,query,task['k'],task['mode'])
                    retrieval_seconds=time.perf_counter()-started
                    if not hits: raise APIError('知识库中没有足够证据。')
                    state.caption('正在生成…（流式预览，完成后校验引用）')
                    generation_start=time.perf_counter()
                    result=answer(q,hits,st.session_state,lambda s:preview.text(s+' ▌'),task['reasoning'],task['model'],history,base_id=base)
                    metrics=record(task,result,retrieval_seconds,time.perf_counter()-started)
                    metrics.update(original_query=redact(q),retrieval_query=redact(query),rewrite_seconds=rewrite_seconds,rewrite_tokens=0)
                    st.session_state.experiments.append(metrics)
                    reply=dict(content=result['text'],hits=hits,citations=result['citations'],metrics=metrics)
                    state.empty(); preview.empty()
                except Exception as exc:
                    preview.empty(); state.empty()
                    message=str(exc) if isinstance(exc,(APIError,Blocked)) else '请求失败，请检查配置或网络后重试。'
                    metrics=record(task,{'seconds':time.perf_counter()-generation_start if generation_start else None},retrieval_seconds,time.perf_counter()-started,'failed')
                    st.session_state.experiments.append(metrics)
                    reply=dict(content=message,failed=True,metrics=metrics)
        try: cv.save(c,cid,q,reply)
        except ValueError as exc:
            st.error(str(exc));return
        st.rerun()
