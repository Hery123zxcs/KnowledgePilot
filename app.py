import os
import streamlit as st
import conversation_ui

st.set_page_config(page_title='KnowledgePilot',layout='wide')
from pathlib import Path
dark=st.context.theme.type=='dark'
palette='color-scheme:dark;--ink:#F5F6F8;--sub:#C1C6CE;--line:#3D3D3D;--soft:#303030;--paper:#2A2A2A;--side:#171717;--chip:#2E3A52;--ok:#86EFAC;--bg:#212121;--accent:#8AB4FF;--warn:#FBBF24;--bad:#FCA5A5' if dark else 'color-scheme:light;--ink:#171A21;--sub:#5B6472;--line:#E5E5E5;--soft:#F0F0F0;--paper:#F9F9F9;--side:#F9F9F9;--chip:#EAF0FE;--ok:#15803D;--bg:#FFFFFF;--accent:#145FE0;--warn:#B45309;--bad:#B91C1C'
st.html('<style>:root{'+palette+'}'+Path(__file__).with_name('theme.css').read_text(encoding='utf-8')+'</style>')
with st.sidebar.container(key='sidebar_head'):
    st.title('KnowledgePilot')
    st.caption('知识助手')


@st.cache_resource
def database(root):
    from knowledge import Catalog
    import conversations as cv
    catalog=Catalog(Store(Path(root)/'vectors'),Path(root)/'catalog') if root else Catalog(Store(),Path(__file__).parent/'work/private_catalog')
    cv.migrate(catalog)
    return catalog

import visitor_workspace
from visitor_workspace import acquire, is_temporary
temporary=is_temporary()
try:
    with st.spinner('正在初始化知识库…'):
        from core import Store
        db=acquire() if temporary else database(os.getenv('KP_WORKSPACE_ROOT'))
except OverflowError:
    st.error('临时工作区已满，请稍后重试。')
    st.stop()
except ValueError as exc:
    if '未登记的旧库' in str(exc): st.error('检测到未登记的旧库，请管理员先运行 kb_catalog.py。')
    else: st.error('索引配置不匹配，请检查模型和目录。')
    st.stop()
except Exception:
    st.error('索引初始化失败，请检查知识库目录和模型资源。'); st.stop()
# Session-cached workspaces created before the rules seeds existed do
# not re-run create(); clean the old example seed and backfill the rules
# bases once per session (flag also lets a user delete a seeded base
# without it resurrecting on the next rerun).
if temporary and not st.session_state.get('kp_rule_seeds_checked'):
    st.session_state['kp_rule_seeds_checked']=True
    _ensure=getattr(visitor_workspace,'ensure_rule_seeds',None)
    if _ensure is not None:
        try: _ensure(db)
        except Exception: pass
if temporary and not st.session_state.get('kp_seed_reindex_200_checked'):
    st.session_state['kp_seed_reindex_200_checked']=True
    _reindex=getattr(visitor_workspace,'reindex_rule_seeds',None)
    if _reindex is not None:
        try: _reindex(db)
        except Exception: pass
developer=not temporary and os.getenv('KP_DEVELOPER','').lower()=='true'
console=developer and st.sidebar.toggle('Developer Console',value=True,key='kp_console')
products=['知识问答','知识库','问答历史','我的收藏','系统设置']
tools=['检索调试','评测实验','评测记录','失败案例','模型配置','系统调试配置']
allowed=tools if console else products
label=lambda n: '检索测试' if n=='检索调试' else n
nav='kp_nav' if console else 'kp_product'
if st.session_state.get(nav) not in [None,*allowed]:
    st.session_state.pop(nav)
if console:
    with st.sidebar.container(key='sidebar_scroll'):
        page=st.sidebar.radio('开发管理',allowed,format_func=label,key=nav)
else:
    foot='临时工作区 · 刷新或断开后资料可能丢失，请勿上传敏感信息。' if temporary else None
    # Streamlit Cloud hot-reload can briefly pair a new app.py with a cached
    # older conversation_ui module during deployment. Pick the call by
    # signature up front: catching TypeError instead would also mask real
    # errors inside navigation and re-render widgets already on the page.
    # theme.css pins the settings row in both layouts.
    import inspect
    if len(inspect.signature(conversation_ui.navigation).parameters)>=3:
        page=conversation_ui.navigation(db,products,foot)
    else:
        page=conversation_ui.navigation(db,products)
if page not in allowed or (page in tools and not developer):
    st.error('当前模式不可访问此页面。')
    st.stop()
state=st.session_state
import hashlib
workspace_id=hashlib.sha256(str(db.root.resolve()).encode()).hexdigest()[:24]
if state.get('workspace_id',workspace_id)!=workspace_id:
    state.clear()
    st.rerun()
state.workspace_id=workspace_id
state.temporary=temporary
mode,k='bm25',5  # core.DEFAULT_MODE; hybrid/vector stay selectable in dev settings
debug=False
if developer:
    debug=state.get('dev_debug',False)
    if console:
        with st.sidebar.expander('高级检索设置',expanded=page=='检索调试'):
            options=['bm25','hybrid','vector']
            state.dev_mode=st.selectbox('检索策略',options,index=options.index(state.get('dev_mode','bm25')))
            if page!='检索调试':
                state.dev_k=st.slider('Top-K（片段数量）',1,20,state.get('dev_k',5))
    mode,k=state.get('dev_mode','bm25'),state.get('dev_k',5)
state.kp_debug=debug
layout='reading' if page in ('知识问答','问答历史','系统设置') else 'management'
subtitles={'知识库':'管理知识库、文档与索引状态。','问答历史':'查看、搜索和管理历史对话。','我的收藏':'收藏的重要回答会显示在这里。','系统设置':'调整模型与回答偏好，设置会自动保存。'}
if page=='知识问答':
    st.html('<span class="kp_title reading" hidden></span>')
else:
    sub=f'<span>{subtitles[page]}</span>' if page in subtitles else ''
    st.html(f'<div class="kp_title {layout}"><strong>{label(page)}</strong>{sub}</div>')
if page=='检索调试':
    from workspace_ui import STATUS
    bases={b['id']:b for b in db.bases()}
    if not bases:
        st.info('暂无知识库，请先创建。')
        st.stop()
    ids=list(bases)
    current=state.get('active')
    selected=st.selectbox('知识库',ids,index=ids.index(current) if current in bases else 0,
                          format_func=lambda x:bases[x]['name'],key='choose_'+page)
    state.active=selected
    db=db.scope(selected)
    ready=db.ready()
    version=(selected,tuple(sorted(d['id'] for d in ready.values())))
    if state.get('active_scope')!=version:
        state.active_scope=version
        state.pending=None
        state.pop('kp_run',None)

    if bases[selected]['status']!='ready': st.caption(STATUS[bases[selected]['status']])
if page=='知识问答':
    from chat_ui import chat
    chat(db,mode,k,debug)
elif page=='知识库':
    from workspace_ui import page as workspace
    workspace(db)
elif page=='我的收藏':
    from answer_tools import favorites
    favorites(db)
elif page=='问答历史':
    conversation_ui.history(db)
elif page=='系统设置':
    def setting(title,description):
        with st.container(key='setting_'+title):
            st.subheader(title)
            st.text(description)
    with st.container(key='settings_panel'):
        setting('运行环境','独立临时工作区 · 提问和相关片段会发送至模型服务商。' if temporary else '本机单用户工作区 · 请勿共享访问地址或浏览器配置。')
        with st.container(key='setting_回答模型'):
            st.subheader('回答模型')
            st.text('仅影响之后的提问。')
            _provider_labels={'deepseek':'DeepSeek','scnet':'SCNet-Max'}
            _current=state.get('prefer_provider','deepseek')
            _choice=st.selectbox('回答模型',list(_provider_labels.values()),
                index=list(_provider_labels).index(_current) if _current in _provider_labels else 0,
                label_visibility='collapsed')
            state.prefer_provider='scnet' if _choice=='SCNet-Max' else 'deepseek'
        with st.container(key='setting_深度推理'):
            st.subheader('深度推理')
            st.text('仅影响之后的提问。')
            state.prefer_reasoning=st.toggle('深度推理',value=state.get('prefer_reasoning',False),label_visibility='collapsed')
        setting('外观','通过右上角菜单中的 Settings 切换浅色或深色主题。')
        setting('问答历史','刷新或断开后会话资料可能丢失。' if temporary else '对话和引用保存在本机工作区。删除对话不会删除收藏。')
        import time as _time
        import usage_limit
        _used,_limit,_calls,_vlimit=usage_limit.today_usage(_time.time(),state.get('model_session'))
        setting('今日演示额度',f'今日已用 {_used:,} / {_limit:,} token；每位访客每天最多提问 {_vlimit} 次，额度次日恢复。')
elif console:
    if page=='评测记录':
        from retrieval_ui import history
        with st.container(key='kp_history'): history()
    elif page=='失败案例':
        st.html('<div class="notice"><b>暂无已判定的失败案例</b><br>当前仅记录文档级召回，缺少回答判定和失败原因。可在评测记录中检查未命中的问题。</div>')
    elif page=='检索调试':
        from retrieval_ui import render
        render(db,mode)
    elif page=='评测实验':
        from evaluation_ui import render
        render(debug)
    elif page=='模型配置':
        st.subheader('DeepSeek')
        for flag,var in [(False,'DEEPSEEK_MODEL'),(True,'DEEPSEEK_REASONING_MODEL')]:
            default=os.getenv(var,'deepseek-flash').strip()
            name='override_'+var
            state[name]=st.text_input('推理模型' if flag else '普通模型',state.get(name,default))
        st.caption('仅在开发调试模式开启时应用于当前私有会话。')
    elif page=='系统调试配置':
        state.dev_debug=st.toggle('开发调试模式',value=debug)
        st.caption('开启后，私有问答可查看检索诊断与导出实验记录，文档管理可配置高级索引参数。')
        st.caption('默认切分 200 字符 · 重叠 40 字符')
        st.caption('默认 BM25 · Top-K 5')
