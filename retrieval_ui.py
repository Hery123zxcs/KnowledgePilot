import csv, io, json, time
from html import escape
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).parent
SCORES = {'vector':'余弦相似度','bm25':'BM25 分值','hybrid':'RRF 融合分'}
def safe(value):
    return escape(str(value))

def position(m):
    return (f"第 {m['page']} 页 · " if m.get('page') else '') + ('字符起点 '+str(m['start']) if 'start' in m else '位置未记录')

def detail(h):
    st.markdown('#### 引用详情')
    if not h:
        st.caption('选择召回结果后查看引用详情')
        return
    m=h['metadata']
    st.html(f"<b>{safe(m.get('name','未记录'))}</b><div class='meta'>{safe(position(m))} · 章节 {safe(m.get('chapter') or '未记录')}</div>")
    st.html('<div class="meta">更新日期　'+safe(m.get('updated_at') or '未记录')+'</div>')
    if not h.get('text'):
        st.error('无法定位 · 索引中缺少原文片段')
        return
    st.html('<div class="quote">'+safe(h['text'])+'</div>')
    st.html('<div class="meta">来源　'+safe(m.get('name','未记录'))+' · 索引原文</div>')
    st.html('<span class="dot">未评测</span>')

def move(delta):
    st.session_state.kp_page+=delta

def history():
    st.markdown('#### 历史评测记录')
    st.caption('文档级召回仅表示命中参考来源，不代表回答正确或引用已核验。')
    try:
        with st.spinner('正在读取历史记录…'):
            rows=json.loads((ROOT/'public_data/retrieval_results.json').read_text(encoding='utf8'))
            if not rows:
                st.caption('暂无评测记录')
                return
            strategy=st.selectbox('历史策略',['全部策略',*sorted({r['mode'] for r in rows})],key='kp_filter',on_change=lambda:st.session_state.update(kp_page=0))
            rows=[r for r in rows if strategy=='全部策略' or r['mode']==strategy]
            columns=['记录编号','检索策略','Chunk Size','Top-K','问题类型','召回结果','判定','时间']
            st.caption('编号沿用原始题目 ID，同一题在不同策略和参数下重复出现。')
            values=[]
            for r in rows:
                recall=r['document_recall']
                strategy_name={'bm25':'BM25','hybrid':'Hybrid','vector':'Vector'}.get(r['mode'],r['mode'])
                values.append([r.get('id','未记录'),strategy_name,r['size'],r['k'],r['category'],'不适用' if recall is None else f'{recall:.0%}',r.get('verdict','未记录'),r.get('timestamp','未记录')])
    except (OSError,ValueError,KeyError,TypeError):
        st.error('历史评测记录读取失败，请检查结果文件及字段。')
        return
    pages=(len(values)+9)//10
    s=st.session_state
    s.kp_page=min(s.get('kp_page',0),max(0,pages-1))
    p=s.kp_page
    table='<div class="records"><table><thead><tr>'+''.join('<th>'+c+'</th>' for c in columns)+'</tr></thead><tbody>'
    for row in values[10*p:10*p+10]:
        table+='<tr>'+''.join('<td>'+safe(v)+'</td>' for v in row)+'</tr>'
    st.html(table+'</tbody></table></div>')
    stream=io.StringIO()
    writer=csv.writer(stream)
    writer.writerow(columns)
    writer.writerows(values)
    with st.container(horizontal=True,key='kp_pages'):
        st.caption(f'共 {len(values)} 条 · 第 {p+1} / {pages} 页')
        st.button('上一页',disabled=p==0,on_click=move,args=(-1,),help='已到第一页' if not p else None)
        st.button('下一页',disabled=p+1>=pages,on_click=move,args=(1,),help='已到最后一页' if p+1>=pages else None)
        st.download_button('导出 CSV',stream.getvalue().encode('utf-8-sig'),'retrieval.csv','text/csv',on_click='ignore')

def render(db,mode):
    s=st.session_state
    with st.container(key='kp_search'):
        a,b,c=st.columns([6,1.6,2],vertical_alignment='center')
        q=a.text_input('检索问题',placeholder='输入要检索的问题，按 Enter 确认输入',label_visibility='collapsed').strip()
        submit=b.button('执行检索',type='primary',width='stretch',disabled=not q,help='请先输入检索问题' if not q else None)
        if not q: c.caption('输入问题后可执行')
        a,b,c,d=st.columns([3,2,3,4])
        a.caption('当前知识库')
        a.text(db.catalog.base(db.k)['name'])
        k=b.number_input('Top-K',1,20,5,key='kp_top')
        c.text_input('相似度阈值',value='当前版本未实现',disabled=True)
        d.toggle('重排序',value=False,disabled=True)
        d.caption('当前版本未实现 Cross-Encoder Rerank')
    if submit and q:
        s.pop('kp_run',None)
        try:
            if mode not in SCORES or not 1<=k<=20: raise ValueError()
            with st.spinner('正在检索知识库…'):
                t=time.perf_counter()
                hits=db.search(q,k,mode)
                s.kp_run=(hits,mode,k,q,(time.perf_counter()-t)*1000)
                s.kp_selected=0
        except ValueError: st.error('检索参数异常，请检查策略和 Top-K。')
        except Exception: st.error('检索索引不可用，请检查索引后重试。')
    run=s.get('kp_run')
    hits=run[0] if run else []
    left,right=st.columns([3,2])
    with left,st.container(key='kp_results'):
        st.markdown(f'#### 召回结果　{len(hits)}' if run else '#### 召回结果')
        if run:
            st.caption(f'{run[1]} · Top-K {run[2]} · {run[4]:.1f} ms · {SCORES[run[1]]}')
            if (q,k,mode)!=(run[3],run[2],run[1]): st.caption('条件已变更，当前仍显示上一次检索结果。')
        if not hits: st.caption('没有召回结果' if run else '输入问题后执行检索')
        for i,h in enumerate(hits):
            m=h['metadata']
            with st.container(key=('kp_active_' if i==s.kp_selected else 'kp_row_')+str(i)):
                a,b=st.columns([4,1])
                name=str(m.get('name','未记录'))
                import re
                label=re.sub(r'([\\`*_{}\[\]()#+!|<>])',r'\\\1',name)
                a.button(f'{i+1:02d}　{label}',key=f'pick_{i}',on_click=lambda j=i:s.update(kp_selected=j),width='stretch')
                b.html(f'<div class="score">{h["score"]:.6f}</div>')
                st.html('<div class="meta">'+safe(position(m))+'</div><div class="snippet">'+safe((h.get('text') or '')[:105])+'</div>')
    with right,st.container(key='kp_detail'):
        detail(hits[s.kp_selected] if hits else None)
    if run and s.get('kp_debug'):
        with st.expander('检索调试 · 实际参数与排序'):
            st.text(run[3])
            st.caption(f'{run[1]} · K={run[2]} · {run[4]:.2f} ms')
            for i,h in enumerate(hits,1):
                m=h['metadata']
                st.text(f"{i:02d}  {m['name']}  {h['score']:.6f}  切分 {m.get('size','未记录')} / 重叠 {m.get('overlap','未记录')}")
    st.divider()
    st.button('历史评测记录',on_click=lambda:st.session_state.update(kp_nav='评测记录'))
