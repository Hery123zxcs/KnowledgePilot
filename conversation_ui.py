"""Conversation and archive presentation shared by the workspace."""
from pathlib import Path
import streamlit as st
import re
from html import escape

def bubble(text):
    st.html(f'<div class="question">{escape(text)}</div>')

def show_turn(turn,show_question=True):
    if show_question: bubble(turn['q'])
    if turn.get('error'):
        st.error(turn['error'])
        return
    if turn.get('cached'): st.caption('本次会话已生成的回答')
    st.text(turn['text'])
    sources(turn)
    from answer_tools import actions
    actions(turn)

def sources(turn):
    if turn.get('citations'): st.caption('引用来源 · 回答时原文')
    for number in turn.get('citations',[]):
        hit=turn['hits'][number-1]
        m=hit['metadata']
        with st.expander(f"[{number}] {m['name']}"):
            if hit.get('unavailable'): st.warning('来源文档已删除或不可访问，仅展示历史快照。')
            if m.get('page'): st.caption(f"第 {m['page']} 页")
            st.text(hit['text'])

def choose(cid=None):
    st.session_state.update(cid=cid,kp_product='知识问答',pending=None,confirm_chat=None)
    st.session_state.pop('last_answer',None)

def navigation(c,products):
    import conversations as cv
    s=st.session_state
    page=s.setdefault('kp_product',products[0])
    with st.sidebar.container(key='workspace_nav'):
        def link(name):
            st.button(name,key='nav_'+name,width='stretch',type='primary' if page==name else 'secondary',
                      icon=':material/settings:' if name=='系统设置' else None,on_click=lambda:s.update(kp_product=name,detail=None,edit_base=None))
        link(products[0])
        a,b=st.columns([4,1],vertical_alignment='center')
        a.caption('最近对话')
        b.button('＋',help='新建对话',on_click=choose)
        with st.container(key='recent_threads'):
            for t in cv.recent(c):
                title=t['title']
                short=re.sub(r'([\\`*_{}\[\]()#+!|<>])',r'\\\1',title[:14])
                st.button(short+('…' if len(title)>14 else ''),key='recent_'+t['id'],width='stretch',
                          type='primary' if page==products[0] and t['id']==s.get('cid') else 'secondary',on_click=choose,args=(t['id'],))
        for name in products[1:]: link(name)
    return page

def history(c):
    import json,conversations as cv
    query=st.text_input('搜索对话',placeholder='标题、问题或回答')
    rows=cv.recent(c,query.strip())
    if not rows: st.caption('暂无匹配的对话。')
    for t in rows:
        a,b=st.columns([5,1])
        a.text(t['title'])
        a.caption(t['base_name']+' · '+t['updated_at']+' UTC')
        b.button('打开',key='open_'+t['id'],on_click=choose,args=(t['id'],))
    archive=Path(__file__).parent/'portfolio'/'paired.json'
    st.subheader('示例问答')
    st.caption('历史模型回答 · 示例知识库。来源展示当前文档，未保存当时的原文快照。')
    try:
        rows=json.loads(archive.read_text(encoding='utf8'))
    except (OSError,ValueError):
        st.error('历史回答读取失败。')
        return
    for topic in dict.fromkeys(r['question'] for r in rows):
        with st.expander(topic):
            for r in rows:
                if r['question']!=topic: continue
                if r['reasoning']: st.divider()
                st.markdown('#### '+('深度推理' if r['reasoning'] else '普通模式'))
                st.text(r['answer'])
                refs=[]
                for i,name in enumerate(r['sources'],1):
                    if f'[{i}]' not in r['answer']: continue
                    with st.expander(f'[{i}] {name} · 当前文档'):
                        path=archive.parent.parent/'examples'/Path(name).name
                        try: excerpt=path.read_text(encoding='utf8')
                        except (OSError,UnicodeError): excerpt='原文未记录'
                        st.text(excerpt)
                        refs.append([f'[{i}] {name} · 当前文档',excerpt])
                from answer_tools import actions
                actions(dict(q=topic,text=r['answer'],refs=refs,base='示例知识库'))
