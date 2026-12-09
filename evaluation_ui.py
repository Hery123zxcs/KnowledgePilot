import json
from pathlib import Path
import pandas as pd
import streamlit as st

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
    st.write('检索实验分析')
    st.caption('文档级召回率不代表答案准确率。无答案题不计入召回均值；耗时包含所有实际检索。')
    base=Path(__file__).resolve().parent
    files=[p for p in [base/'public_data'/'retrieval_results.json',base/'evaluation_results.json',*sorted((base/'reports').glob('v13_*/retrieval.json'))] if p.exists()]
    if not files: st.info('尚无逐题实验结果。'); return
    selected=st.selectbox('结果文件',files,format_func=lambda p:str(p.relative_to(base)))
    try: df=normalize(json.loads(selected.read_text(encoding='utf-8')))
    except (ValueError,OSError) as exc: st.error(str(exc)); return
    a,b,c=st.columns(3)
    modes=a.multiselect('检索策略',sorted(df['mode'].unique()),default=sorted(df['mode'].unique()))
    sizes=b.multiselect('Chunk Size（字符）',sorted(df['size'].unique()),default=sorted(df['size'].unique()))
    ks=c.multiselect('Top-K',sorted(df['k'].unique()),default=sorted(df['k'].unique()))
    filtered=df[df['mode'].isin(modes)&df['size'].isin(sizes)&df['k'].isin(ks)]
    if filtered.empty: st.info('当前筛选没有实际记录。'); return
    summary=aggregate(filtered)
    st.caption(f'已选择 {len(filtered)} 条实际记录；均值按选中参数与题目聚合。')
    st.dataframe(summary,hide_index=True,column_config={'召回率（%）':st.column_config.NumberColumn(format='%.2f%%'),'平均检索耗时（ms）':st.column_config.NumberColumn(format='%.3f')})
    left,right=st.columns(2)
    with left:
        st.caption('文档级召回率（%）'); st.bar_chart(summary,x='策略',y='召回率（%）',color='#23966c')
    with right:
        st.caption('平均检索耗时（ms）'); st.bar_chart(summary,x='策略',y='平均检索耗时（ms）',color='#718096')
    if debug:
        with st.expander('筛选后的原始记录'): st.json(json.loads(filtered.to_json(orient='records',force_ascii=False)))
