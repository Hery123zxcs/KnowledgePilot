"""Conversation and archive presentation shared by the workspace."""
from pathlib import Path
import streamlit as st
import re
from html import escape

def fmt_time(value):
    """SQLite CURRENT_TIMESTAMP (UTC) -> Asia/Shanghai display, e.g. 12月28日 17:21."""
    from datetime import datetime,timezone,timedelta
    if not value: return '未记录'
    try: dt=datetime.fromisoformat(str(value).replace('Z','+00:00'))
    except ValueError: return str(value)
    if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
    dt=dt.astimezone(timezone(timedelta(hours=8)))
    now=datetime.now(timezone(timedelta(hours=8)))
    prefix=f'{dt.year}年' if dt.year!=now.year else ''
    return f'{prefix}{dt.month}月{dt.day}日 {dt:%H:%M}'

def bubble(text):
    # ChatGPT-style: user question is a right-aligned light bubble.
    st.html(f'<div class="kp-user-row"><div class="kp-user-q">{escape(text)}</div></div>')

def answer_text(text):
    # Assistant reply is plain document text (no card); [n] citations render
    # as small royal-blue superscripts. Escape first, then style markers.
    styled=re.sub(r'\[(\d+)\]',r'<sup class="kp-cite">[\1]</sup>',escape(text))
    st.html(f'<div class="kp-answer-text">{styled}</div>')

def show_turn(turn,show_question=True):
    if show_question: bubble(turn['q'])
    if turn.get('error'):
        st.error(turn['error'])
        return
    if turn.get('cached'): st.caption('本次会话已生成的回答')
    answer_text(turn['text'])
    sources(turn)
    from answer_tools import actions
    actions(turn)

def cited_hits(turn):
    # A source cited several times in the answer is still one source:
    # dedupe by number (also covers duplicates already saved in the DB).
    out=[];seen=set()
    for number in turn.get('citations',[]):
        if number in seen: continue
        seen.add(number)
        if 1<=number<=len(turn.get('hits',[])) and turn['hits'][number-1]:
            out.append((number,turn['hits'][number-1]))
    return out


def sources(turn):
    # One small source line under the answer (no 参考来源 heading, no cards):
    # document icon + file name per cited source, side by side; clicking a
    # source expands the original text in a hairline row below.
    cited=cited_hits(turn)
    if not cited: return
    parts=[]
    for number,hit in cited:
        m=hit['metadata']
        page=f" · 第 {m['page']} 页" if m.get('page') else ''
        warn='来源文档已删除或不可访问，仅展示历史快照。\n' if hit.get('unavailable') else ''
        parts.append(
            f'<details class="kp-src"><summary>'
            f'<span>[{number}] {escape(m["name"])}{escape(page)}</span></summary>'
            f'<div class="kp-src-body">{escape(warn+hit["text"])}</div></details>')
    st.html('<div class="kp-src-line">'+''.join(parts)+'</div>')

def choose(cid=None):
    st.session_state.update(cid=cid,kp_product='知识问答',pending=None,confirm_chat=None)
    st.session_state.pop('last_answer',None)

def navigation(c,products,foot_note=None):
    import conversations as cv
    s=st.session_state
    page=s.setdefault('kp_product',products[0])
    icons={'知识问答':':material/forum:','知识库':':material/database:','问答历史':':material/history:','我的收藏':':material/bookmark:','系统设置':':material/settings:'}
    def link(name):
        st.button(name,key='nav_'+name,width='stretch',type='primary' if page==name else 'secondary',
                  icon=icons.get(name),on_click=lambda:s.update(kp_product=name,detail=None,edit_base=None))
    # Middle of the sidebar scrolls as one area; recent conversations expand
    # naturally inside it instead of living in their own small scroll box.
    with st.sidebar.container(key='sidebar_scroll'):
        with st.container(key='workspace_nav'):
            # Primary nav as one group; recent conversations are their own
            # group below a hairline (mockup approved 2026-12-28).
            for name in products[:-1]: link(name)
            st.html('<div class="kp-nav-divider"></div>')
            head,add=st.columns([4,1],vertical_alignment='center')
            head.caption('最近对话')
            add.button('＋',help='新建对话',on_click=choose,width='stretch')
            with st.container(key='recent_threads'):
                # No empty-state sentence: with no threads the area stays blank.
                for t in cv.recent(c):
                    title=re.sub(r'([\\`*_{}\[\]()#+!|<>])',r'\\\1',t['title'])
                    st.button(title,key='recent_'+t['id'],width='stretch',
                              type='primary' if page==products[0] and t['id']==s.get('cid') else 'secondary',on_click=choose,args=(t['id'],))
    # Settings + workspace note stay pinned to the sidebar bottom.
    with st.sidebar.container(key='sidebar_foot'):
        link(products[-1])
        if foot_note: st.caption(foot_note)
    return page

def history(c):
    import json,conversations as cv
    query=st.text_input('搜索对话',placeholder='搜索对话内容…',label_visibility='collapsed')
    rows=cv.recent(c,query.strip())
    if not rows: st.caption('暂无匹配的对话。')
    from datetime import datetime,timezone,timedelta
    shanghai=timezone(timedelta(hours=8))
    today=datetime.now(shanghai).date()
    def group(t):
        try:
            dt=datetime.fromisoformat(str(t['updated_at']).replace('Z','+00:00'))
            if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
            day=dt.astimezone(shanghai).date()
        except (TypeError,ValueError): return '更早'
        return '今天' if day==today else '昨天' if day==today-timedelta(days=1) else '更早'
    for name in ('今天','昨天','更早'):
        part=[t for t in rows if group(t)==name]
        if not part: continue
        st.html(f'<div class="kp-group-label">{name}</div>')
        with st.container(key='kp_history_rows_'+name):
            for t in part:
                a,b=st.columns([5,1],vertical_alignment='center')
                a.text(t['title'])
                a.html(f'<span class="kp-chip">{escape(t["base_name"])}</span> <span class="meta">{escape(fmt_time(t["updated_at"]))}</span>')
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
