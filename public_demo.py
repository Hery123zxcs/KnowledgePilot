"""Public deployment: no provider credentials or mutable visitor database."""
import os
from pathlib import Path
import streamlit as st

def enabled():
    return os.getenv('KNOWLEDGEPILOT_PRIVATE_MODE','').lower() != 'true'

def render(db, mode, k):
    st.markdown('<span class="mode">公开演示 · 只读</span>　实时检索示例文档，不调用生成模型。',unsafe_allow_html=True)
    options=['该产品支持哪些文件格式？','个人版和团队版价格分别是多少？','上传大小限制是否存在冲突？','退款申请期限是多久？','客服开放时间是什么时候？']
    view=st.radio('查看内容',['实时文档检索','历史回答回放'],horizontal=True)
    if view=='实时文档检索':
        with st.container(border=True):
            st.subheader('从示例开始')
            cols=st.columns(2)
            selected=None
            for i,option in enumerate(options):
                if cols[i%2].button(option,width='stretch'):
                    selected=option
        question=st.chat_input('输入问题，查找文档中的原始证据',max_chars=4000) or selected
        if question:
            import time
            start=time.perf_counter()
            with st.spinner('正在检索示例知识库…'):
                hits=db.search(question,k,mode)
            st.session_state.retrieved=(question,hits,time.perf_counter()-start,mode,k)
        if 'retrieved' in st.session_state:
            q,hits,elapsed,strategy,limit=st.session_state.retrieved
            st.subheader('证据来源')
            st.text(q)
            st.caption(f'本次检索返回 {len(hits)} 个片段 · {elapsed:.3f} 秒 · 下方是原始文档，不是模型答案。')
            if (strategy,limit)!=(mode,k): st.info('高级设置已改变，请重新提问以更新结果。')
            if not hits: st.info('未找到证据，请缩短问题或更换关键词。')
            for i,h in enumerate(hits,1):
                m=h['metadata']
                with st.expander(f"[{i}] {m['name']}",expanded=i==1):
                    st.caption(f"原文字符偏移 {m['start']} · "+(f"第 {m['page']} 页" if m['page'] else '文本文档'))
                    st.text(h['text'])
                    if st.session_state.get('kp_debug'): st.caption(f"{strategy} · {h['score']:.4f}")
        return
    st.info('以下为存档模型回答，引用编号对应当时的检索来源。当前检索设置不会改变历史记录。')
    import json
    archive=Path(__file__).parent/'portfolio'/'paired.json'
    if archive.exists():
        with st.expander('历史模型回答回放 · 3 题 × 2 种模式，无实时生成',expanded=True):
            rows=json.loads(archive.read_text(encoding='utf8'))
            topic=st.selectbox('历史问题',list(dict.fromkeys(r['question'] for r in rows)))
            for r in rows:
                if r['question']!=topic: continue
                st.write('深度推理' if r['reasoning'] else '普通模式')
                st.text(r['answer'])
                st.caption(' · '.join(f'[{i}] {name}' for i,name in enumerate(r['sources'],1) if f'[{i}]' in r['answer']))
                st.caption(f"{r['model']} · 首字 {r['first_token_seconds']:.3f} 秒 · 生成 {r['seconds']:.3f} 秒 · 输入 / 输出 / 缓存命中 Token {r['input_tokens']} / {r['output_tokens']} / {r['cache_hit_tokens']}")
            if st.session_state.get('kp_debug'): st.caption('固定 Hybrid、Top-K 5、切分 500 字符。单次观测，未核实价格。')
    else: st.info('当前没有可用的回放记录。')
