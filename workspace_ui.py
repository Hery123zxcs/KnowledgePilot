from pathlib import Path
import streamlit as st
import sqlite3
from knowledge import MAX
from html import escape
from conversation_ui import fmt_time

def badge(status):
    cls={'ready':'ok','empty':'','partial_failure':'warn','processing':'warn','failed':'bad'}.get(status,'')
    return f'<span class="kp-badge {cls}">{STATUS.get(status,status)}</span>'

def fmt_size(n):
    return f'{n/1048576:.1f} MB' if n>=1048576 else f'{n/1024:.1f} KB' if n>=1024 else f'{n} 字节'

STATUS={'ready':'已就绪','empty':'空知识库','partial_failure':'部分处理失败','processing':'正在处理','failed':'处理失败'}
def phase(d):
    if d['parse_status']=='failed': return '解析失败'
    return {'ready':'已完成','failed':'索引失败','indexing':'索引中','deleting':'删除中'}.get(d['index_status'],
        '解析中' if d['parse_status']=='parsing' else '已上传')

def action(fn):
    try: fn()
    except ValueError as e: st.error(str(e));return
    except (OSError,sqlite3.Error): st.error('存储操作失败，请检查磁盘空间及目录权限。');return
    except Exception: st.error('索引操作失败，请刷新后重试。');return
    st.rerun()

def open_base(k):
    st.session_state.detail=k
    st.session_state.active=k
    st.session_state.pop('preview',None)

def row(widths,values,headers=None):
    with st.container(key=None if headers else 'head_'+values[0]):
        cols=st.columns(widths,vertical_alignment='center')
    for i,(col,v) in enumerate(zip(cols,values)):
        if headers:
            col.html('<small class="mobile-field">'+headers[i]+'</small>')
            col.text(str(v))
        else: col.caption(v)
    return cols[-1]

def page(c):
    s=st.session_state
    bases=c.bases()
    if s.get('detail') in {b['id'] for b in bases}:
        if st.button('返回知识库列表',icon=':material/arrow_back:'):
            s.detail=None
            st.rerun()
        detail(c,s.detail)
        return
    edit=s.get('edit_base')
    editing=bool(edit and edit!='new')
    if editing:
        if st.button('返回知识库列表',icon=':material/arrow_back:'):
            s.edit_base=None
            st.rerun()
    else:
        a,b=st.columns([4,1],vertical_alignment='bottom')
        query=a.text_input('搜索知识库',placeholder='搜索知识库…',label_visibility='collapsed')
        if b.button('创建知识库',type='primary',icon=':material/add:'): s.edit_base=edit='new'
    if edit:
        old=next((x for x in bases if x['id']==edit),{})
        if editing and not old:
            st.warning('知识库不存在，请返回列表。')
            return
        with st.form('base_'+edit):
            st.subheader('创建知识库' if not old else '编辑知识库')
            name=st.text_input('知识库名称',old.get('name',''),max_chars=64)
            desc=st.text_area('描述（选填）',old.get('description',''),max_chars=500)
            a,b=st.columns(2)
            if a.form_submit_button('保存',type='primary'):
                def save():
                    saved=c.save(name,desc,old.get('id'))
                    if not editing: open_base(saved)
                    s.pop('edit_base',None)
                action(save)
            if b.form_submit_button('取消'):
                s.pop('edit_base',None);st.rerun()
        if editing: return
    if not bases:
        st.info('暂无知识库，请先创建。');return
    matches=[x for x in bases if query.casefold() in (x['name']+' '+(x['description'] or '')).casefold()]
    if not matches: st.caption('没有匹配的知识库。')
    icon='<img alt="" width="20" height="20" src="data:image/svg+xml,%3Csvg%20xmlns%3D%27http%3A//www.w3.org/2000/svg%27%20viewBox%3D%270%200%2024%2024%27%20fill%3D%27none%27%20stroke%3D%27%235B6472%27%20stroke-width%3D%271.8%27%3E%3Cellipse%20cx%3D%2712%27%20cy%3D%275%27%20rx%3D%278%27%20ry%3D%273%27/%3E%3Cpath%20d%3D%27M4%205v14c0%201.7%203.6%203%208%203s8-1.3%208-3V5%27/%3E%3Cpath%20d%3D%27M4%2012c0%201.7%203.6%203%208%203s8-1.3%208-3%27/%3E%3C/svg%3E">'
    with st.container(key='kb_rows'):
        for x in matches:
            k=x['id']
            with st.container(key='kb_row_'+k):
                cols=st.columns([2.2,1.7,1.1,2.4,1.7],vertical_alignment='center')
                cols[0].html(f'<div class="kb-row-name"><span class="kb-row-icon">{icon}</span>'
                             f'<strong>{escape(x["name"])}</strong></div>')
                cols[1].html(f'<span class="kb-row-desc">{escape(x["description"] or "暂无描述")}</span>')
                cols[2].html(badge(x['status']))
                cols[3].html(f'<span class="meta">{x["document_count"]} 个文档 · 更新于 {escape(fmt_time(x["updated_at"]))}</span>')
                with cols[4].container(horizontal=True,gap='xsmall',key='kb_actions_'+k):
                    st.button('查看',key='view_'+k,on_click=open_base,args=(k,))
                    st.button('编辑',key='edit_'+k,on_click=lambda i=k:s.update(edit_base=i,confirm_base=None))
                    if st.button('删除',key='remove_'+k): s.confirm_base=k
                if s.get('confirm_base')==k:
                    if x['document_count']:
                        st.warning('库中仍有文档，请逐份确认删除后再删除知识库。')
                    else:
                        st.warning('删除后无法恢复该库。关联对话将仅可回看，收藏快照保留。')
                        if st.button('确认删除知识库'): action(lambda:c.remove_base(k))
                    if st.button('取消删除'): s.confirm_base=None;st.rerun()

def detail(c,k):
    s=st.session_state
    base=c.base(k)
    docs=c.docs(k)
    with st.container(key='kp_detail_head'):
        st.text(base['name'])
        st.caption(base['description'] or '暂无描述')
        st.html(badge(base['status'])+f' <span class="meta">{len(docs)} 份文档 · 创建于 {escape(fmt_time(base["created_at"]))} · 更新于 {escape(fmt_time(base["updated_at"]))}</span>')
    with st.container(key='kp_upload_panel'):
        st.subheader('上传文档')
        if s.get('temporary'): st.caption('临时空间最多 16 份、共 12 MiB，单份最多 200 页、250 个片段。请勿上传敏感资料。')
        upload_version=s.get('upload_version',0)
        files=st.file_uploader('PDF、UTF-8 TXT、Markdown · 每份最多 10 MiB',type=['pdf','md','txt'],accept_multiple_files=True,key=f'files_{k}_{upload_version}')
        size,overlap=200,40  # mirrors core.DEFAULT_CHUNK_*
        if s.kp_debug:
            with st.expander('高级设置'):
                size=st.number_input('Chunk Size（字符）',100,4000,200)
                overlap=st.number_input('Chunk Overlap（字符）',0,int(size)-1,40)
        if st.button('上传并建立索引',disabled=not files,type='primary'):
            errors=[]
            for f in files:
                progress=st.empty()
                try:
                    if f.size>MAX: raise ValueError('超过 10 MiB。')
                    c.upload(k,f.name,f.getvalue(),progress.text,size,overlap)
                except ValueError as e: errors.append(f.name+' · '+str(e))
                except Exception: errors.append(f.name+' · 文件保存失败，请检查存储。')
            s.upload_version=upload_version+1
            s.upload_result=(k,errors)
            s.pop('last_answer',None)
            s.pop('kp_run',None)
            st.rerun()
    result=s.pop('upload_result',None)
    if result and result[0]==k:
        if not result[1]: st.success('处理完成')
        for msg in result[1]: st.text(msg)
    if not docs: st.caption('暂无文档。');return
    a,b,d=st.columns([3,2,2])
    word=a.text_input('搜索文件名',key='word_'+k)
    ext=b.selectbox('文件类型',['全部','pdf','txt','md'],key='ext_'+k)
    state=d.selectbox('处理状态',['全部',*sorted(set(map(phase,docs)))],key='phase_'+k)
    filtered=[x for x in docs if word.casefold() in x['file_name'].casefold() and ext in ('全部',x['file_type']) and state in ('全部',phase(x))]
    if not filtered: st.caption('没有匹配的文档。');return
    pages=(len(filtered)+9)//10
    page=st.number_input('页码',1,pages,1,key=f'page_{k}_{pages}') if pages>1 else 1
    st.caption(f'共 {len(filtered)} 份 · 第 {page}/{pages} 页')
    portion=filtered[(page-1)*10:page*10]
    with c.tx() as db:
        chunks={r[0]:r[1] for r in db.execute('SELECT document_id,count(*) FROM chunks WHERE knowledge_base_id=? GROUP BY document_id',(k,))}
    with st.container(key='doc_rows'):
        head=st.columns([4,1,1.4,1.2,2,2,1])
        for col,label in zip(head,('文件名','类型','大小','分块数','状态','更新时间','操作')): col.caption(label)
        for x in portion:
            ident=x['id']
            cols=st.columns([4,1,1.4,1.2,2,2,1],vertical_alignment='center')
            cols[0].text(x['file_name'])
            cols[1].caption(x['file_type'].upper())
            cols[2].caption(fmt_size(x['file_size']))
            cols[3].caption(str(chunks.get(ident,0)))
            cls='ok' if phase(x)=='已完成' else 'bad' if '失败' in phase(x) else 'warn'
            cols[4].html(f'<span class="kp-badge {cls}">{phase(x)}</span>')
            cols[5].caption(fmt_time(x['updated_at'] or x['created_at']))
            with cols[6].popover('⋯'):
                if st.button('预览',key='show_'+ident): s.preview=ident
                if st.button('重新处理',key='retry_'+ident): action(lambda:c.process(k,ident,st.empty().text))
                if st.button('删除',key='del_'+ident): s.confirm_doc=ident
            if x['error']: st.caption(x['error'])
            if s.get('confirm_doc')==ident:
                st.warning('将删除原件和索引。历史引用和收藏仅保留快照，指定此文档的聊天将暂停追问。')
                if st.button('确认删除文件',key='yes_'+ident):
                    s.pop('last_answer',None)
                    s.pop('kp_run',None)
                    action(lambda:c.remove_doc(k,ident))
                if st.button('取消',key='no_'+ident): s.confirm_doc=None;st.rerun()
    item=next((x for x in portion if x['id']==s.get('preview')),None)
    if not item:return
    ident=item['id']
    st.divider()
    st.text(base['name']+' / '+item['file_name']+' · '+phase(item))
    if item['error']: st.text(item['error'])
    try:
        raw=c.original(k,ident)
        if item['file_type']=='pdf':
            import pymupdf
            with pymupdf.open(stream=raw,filetype='pdf') as pdf:
                for i,p in enumerate(pdf):
                    st.caption(f'第 {i+1} 页')
                    st.text(p.get_text())
        else: st.text(raw.decode('utf-8-sig'))
    except Exception: st.warning('无法读取原文。')
    if s.kp_debug:
        with st.expander('索引片段'):
            with c.tx() as db:
                for chunk in db.execute('SELECT content FROM chunks WHERE knowledge_base_id=? AND document_id=? ORDER BY chunk_index',(k,ident)): st.text(chunk[0])

