"""Public deployment: no provider credentials or mutable visitor database."""
import os
from pathlib import Path
import streamlit as st

def enabled():
    return os.getenv('KNOWLEDGEPILOT_PRIVATE_MODE','').lower() != 'true'

def render(db, mode, k):
    st.caption('公开演示 · 实时检索原文，不调用生成模型，不消耗 API 费用。')
    st.info('选择示例问题或输入问题查看实时证据。下方另有历史模型回答可供对照。')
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
    import json
    archive=Path(__file__).parent/'portfolio'/'paired.json'
    if archive.exists():
        with st.expander('历史模型回答回放 · 3 题 × 2 种模式，无实时生成'):
            rows=json.loads(archive.read_text(encoding='utf8'))
            topic=st.selectbox('历史问题',list(dict.fromkeys(r['question'] for r in rows)))
            for r in rows:
                if r['question']!=topic: continue
                st.write('深度推理' if r['reasoning'] else '普通模式')
                st.text(r['answer'])
                st.caption(' · '.join(f'[{i}] {name}' for i,name in enumerate(r['sources'],1) if f'[{i}]' in r['answer']))
                st.caption(f"{r['model']} · 首字 {r['first_token_seconds']:.3f} 秒 · 生成 {r['seconds']:.3f} 秒 · 输入 / 输出 / 缓存命中 Token {r['input_tokens']} / {r['output_tokens']} / {r['cache_hit_tokens']}")
            st.caption('固定 Hybrid、Top-K 5、切分 500 字符。单次观测，未核实价格。')
