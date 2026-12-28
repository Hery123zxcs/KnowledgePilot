import json
from pathlib import Path
import pandas as pd
import streamlit as st
import altair as alt

PALETTE = dict(steel='#526A8D', indigo='#7889B5', violet='#9485AB',
               amber='#C18B62', slate='#7896A0', neutral='#A7ADB7')
SERIES = dict(vector=PALETTE['steel'], bm25=PALETTE['indigo'], hybrid=PALETTE['violet'])

def comparison(summary,metric):
    labels=summary['策略'].tolist()
    dark=st.context.theme.type=='dark'
    colors=dict(vector='#91AED6',bm25='#A5B5E0',hybrid='#C2ABD9') if dark else SERIES
    base=alt.Chart(summary).encode(
        x=alt.X('策略:N',sort=labels,title=None,axis=alt.Axis(labelAngle=0)),
        y=alt.Y(metric+':Q',title=None,scale=alt.Scale(zero=True)),
        tooltip=['策略:N',alt.Tooltip(metric+':Q',format='.3f')])
    bars=base.mark_bar(size=36,cornerRadiusTopLeft=4,cornerRadiusTopRight=4).encode(
        color=alt.Color('策略:N',scale=alt.Scale(domain=labels,range=[colors.get(m.lower(),'#A7ADB7') for m in labels]),legend=None))
    values=base.mark_text(dy=-12,font='Consolas',color='#F5F6F8' if dark else '#171A21').encode(text=alt.Text(metric+':Q',format='.2f'))
    chart=(bars+values).properties(height=180,padding={'top':20,'bottom':8,'left':4,'right':4}).configure_axis(gridColor='#494949' if dark else '#E9EDF4',labelColor='#C1C6CE' if dark else '#5B6472',domainColor='#888888' if dark else '#D8DCE2').configure_view(stroke=None)
    st.altair_chart(chart,width='stretch',theme=None)

def normalize(rows):
    df=pd.DataFrame(rows)
    if 'retrieval_seconds' not in df and 'seconds' in df: df['retrieval_seconds']=df['seconds']
    required={'mode','size','k','document_recall','retrieval_seconds'}
    if not required.issubset(df.columns): raise ValueError('结果缺少逐题参数或指标，无法筛选分析。')
    return df

def aggregate(df):
    grouped=df.groupby('mode').agg(runs=('mode','size'),recall_count=('document_recall','count'),recall=('document_recall','mean'),latency=('retrieval_seconds','mean')).reset_index()
    grouped['召回率（%）']=grouped.pop('recall')*100
    grouped['平均检索耗时（ms）']=grouped.pop('latency')*1000
    return grouped.rename(columns={'mode':'策略','runs':'检索次数','recall_count':'召回有效样本数'})

def render(debug):
    st.caption('历史实验对照 · 只读')
    st.caption('文档级召回率不代表答案准确率。无答案题不计入召回均值；耗时包含所有实际检索。')
    base=Path(__file__).resolve().parent
    files=[p for p in [base/'public_data'/'retrieval_results.json',base/'evaluation_results.json',*sorted((base/'reports').glob('v13_*/retrieval.json'))] if p.exists()]
    if not files: st.info('尚无逐题实验结果。'); return
    selected=st.selectbox('结果文件',files,format_func=lambda p:str(p.relative_to(base)) if debug else '历史检索实验记录'+(f' {files.index(p)+1}' if files.index(p) else ''))
    try:
        with st.spinner('正在加载实验记录…'):
            df=normalize(json.loads(selected.read_text(encoding='utf-8')))
    except (ValueError,OSError) as exc: st.error("历史记录读取失败，请检查文件及字段。"); return
    a,b,c=st.columns(3)
    modes=a.multiselect('检索策略',sorted(df['mode'].unique()),default=sorted(df['mode'].unique()))
    sizes=b.multiselect('Chunk Size（字符）',sorted(df['size'].unique()),default=sorted(df['size'].unique()))
    ks=c.multiselect('Top-K',sorted(df['k'].unique()),default=sorted(df['k'].unique()))
    filtered=df[df['mode'].isin(modes)&df['size'].isin(sizes)&df['k'].isin(ks)]
    if filtered.empty: st.info('当前筛选没有实际记录。'); return
    summary=aggregate(filtered)
    summary['策略']=summary['策略'].replace({'vector':'Vector','bm25':'BM25','hybrid':'Hybrid'})
    st.caption(f'已选择 {len(filtered)} 条实际记录；均值按选中参数与题目聚合。')
    st.dataframe(summary,hide_index=True,column_config={'召回率（%）':st.column_config.NumberColumn(format='%.2f%%'),'平均检索耗时（ms）':st.column_config.NumberColumn(format='%.3f')})
    for (runs,valid),group in summary.groupby(['检索次数','召回有效样本数']):
        names=group['策略'].tolist()
        excluded=filtered[filtered['mode'].str.lower().isin([s.lower() for s in names]) & filtered.document_recall.isna()]
        reason='无答案题' if 'category' in excluded and excluded.category.eq('无答案').all() else '统计口径待核验'
        note=f'，排除 {runs-valid} 条（{reason}）' if runs!=valid else '，排除 0 条'
        st.caption(f'{" / ".join(names)} 每种策略检索 {runs} 次{note}，召回率为 {valid} 条有效样本的文档级召回率均值。' if valid else f'{" / ".join(names)} 检索 {runs} 次{note}，无有效召回样本。')
    st.caption('文档级召回率（%）')
    comparison(summary,'召回率（%）')
    if debug:
        with st.expander('筛选后的原始记录'): st.json(json.loads(filtered.to_json(orient='records',force_ascii=False)))
