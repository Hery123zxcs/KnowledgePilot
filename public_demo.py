"""Public deployment: no provider credentials or mutable visitor database."""
import os
from pathlib import Path
import streamlit as st

def enabled():
    return os.getenv('KNOWLEDGEPILOT_PRIVATE_MODE','').lower() != 'true'

def render(db, mode, k):
    st.caption('公开演示 · 实时检索原文，不调用生成模型，不消耗 API 费用。')
    st.info('选择示例问题或在下方输入问题。这里展示实时检索证据，不是模型回答或历史回答回放。')
    options=['该产品支持哪些文件格式？','个人版和团队版价格分别是多少？','上传大小限制是否存在冲突？']
    selected=st.selectbox('示例问题',options)
    example=st.button('检索示例问题')
    question=st.chat_input('无需 API Key，输入问题体验检索')
    question=question or (selected if example else None)
    if question:
        with st.chat_message('user'): st.write(question)
        with st.chat_message('assistant'):
            with st.spinner('正在检索示例知识库…'): hits=db.search(question,k,mode)
            st.caption('实时检索原文 · 未生成答案；结果可能包含与问题无关的内容。')
            if not hits: st.write('未检索到证据。')
            for i,h in enumerate(hits,1):
                with st.expander(f"[{i}] {h['metadata']['name']}",expanded=i==1): st.text(h['text'])
    st.caption('历史回答回放：尚无经核实的公开回答记录。普通／深度推理的真实 Token、耗时与费用对照尚未收集齐全，不展示模拟指标。')
