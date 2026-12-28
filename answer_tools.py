"""Answer snapshots live in the visitor's browser, never a shared server list."""
import hashlib
import streamlit as st


widget=st.components.v2.component('kp_answer_tools',html='<div id="tools"></div>',js="""
export default function({parentElement,data:d}) {
 const root=parentElement.querySelector('#tools')
 root.replaceChildren()
 const el=(p,tag,text='')=>{
   const node=document.createElement(tag)
   node.textContent=text
   p.append(node)
   return node
 }
 const status=el(root,'small')
 status.setAttribute('role','status')
 const prefix='KnowledgePilot:'+d.space+':'
 const key=prefix+'favorite:'+d.id
 const vote=prefix+'vote:'+d.id
 const icons={
   copy:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
   up:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg>',
   bookmark:'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 21l-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>'
 }
 function button(p,label,icon,fn){
   const b=el(p,'button')
   if(icons[icon]){b.innerHTML=icons[icon];b.className='icon'}else b.textContent=icon
   b.title=label
   b.setAttribute('aria-label',label)
   b.onclick=async()=>{try{await fn(b)}catch{status.textContent='操作失败，请检查浏览器权限或可用存储。'}}
   return b
 }
 function copy(p,t){
   button(p,'复制回答','复制',async()=>{
     try{await navigator.clipboard.writeText(t);status.textContent='已复制'}
     catch{status.textContent='复制失败，请允许访问剪贴板或手动复制。'}
   })
 }
 try {
   const storage=d.space.startsWith("temporary:")?window.sessionStorage:window.localStorage
   // Copy legacy browser records once, without removing the originals.
   if(storage===window.localStorage && !storage.getItem('KnowledgePilot:migrated:v3')){
     for(const old of Object.keys(storage).filter(k=>/^KnowledgePilot:(public|private):(favorite|vote):/.test(k))){
       const dest=prefix+old.split(':').slice(2).join(':')
       if(!storage.getItem(dest))storage.setItem(dest,storage.getItem(old))
     }
     storage.setItem('KnowledgePilot:migrated:v3','1')
   }
   if(d.list){
     const rows=Object.keys(storage).filter(k=>k.startsWith(prefix+'favorite:'))
        .map(k=>[k,JSON.parse(storage.getItem(k))]).sort((a,b)=>b[1].created_at.localeCompare(a[1].created_at))
     if(!rows.length){const e=el(root,'article');e.className='empty';el(e,'strong','暂无收藏');el(e,'p','在回答下方点击收藏，即可保存重要内容，之后可在这里快速查看。收藏的回答会保留引用来源，方便回溯原文。')}
     for(const [k,r] of rows){
       const item=el(root,'article')
       el(item,'strong',r.q)
       if(r.doc_ids?.some(id=>!d.available.includes(id)))el(item,'p','来源文档已删除或不可访问，仅展示收藏快照。')
       else if(!r.doc_ids?.length)el(item,'small','历史快照 · 来源状态未核验')
       el(item,'p',r.text.slice(0,96)+(r.text.length>96?'…':''))
       el(item,'small',[r.base,...r.refs.map(x=>x[0]),new Date(r.created_at).toLocaleString()].join(' · '))
       const details=el(item,'details')
       el(details,'summary','查看详情')
       el(details,'p',r.text)
       for(const [title,text] of r.refs){el(details,'strong',title);el(details,'p',text)}
       copy(details,r.text)
       button(item,'取消收藏','取消收藏',()=>{storage.removeItem(k);item.remove();status.textContent='已取消收藏'})
     }
     return
   }
   const bar=el(root,'div')
   button(bar,'复制回答','copy',async()=>{
     try{await navigator.clipboard.writeText(d.text);status.textContent='已复制'}
     catch{status.textContent='复制失败，请允许访问剪贴板或手动复制。'}
   })
   const pressed=(b,value)=>b.setAttribute('aria-pressed',String(value))
   const up=button(bar,'点赞','up',()=>{
     const next=JSON.parse(storage.getItem(vote))?.feedback_type==='up'?null:'up'
     if(next)storage.setItem(vote,JSON.stringify({answer_id:d.id,feedback_type:next,created_at:new Date().toISOString()}))
     else storage.removeItem(vote)
     pressed(up,next==='up')
     status.textContent=next?'已点赞':'已取消点赞'
   })
   pressed(up,JSON.parse(storage.getItem(vote))?.feedback_type==='up')
   const star=button(bar,'收藏','bookmark',b=>{
      const add=!storage.getItem(key)
      if(add)storage.setItem(key,JSON.stringify({...d,answer_id:d.id,favorite_id:crypto.randomUUID(),created_at:new Date().toISOString()}))
      else storage.removeItem(key)
      pressed(b,add)
      status.textContent=add?'已收藏':'已取消收藏'
   })
   pressed(star,!!storage.getItem(key))
 }catch{status.textContent='无法读取本地记录，请检查浏览器存储权限。'}
}
""",css="""
#tools {color:inherit;overflow-wrap:anywhere;font:inherit}
#tools button {font:inherit;font-size:15px;color:inherit;background:transparent;cursor:pointer;min-width:44px;min-height:44px;border:0;border-radius:8px;transition:background-color 160ms cubic-bezier(.23,1,.32,1)}
#tools button:hover{background:color-mix(in srgb,currentColor 10%,transparent)}
#tools button.icon{display:inline-flex;align-items:center;justify-content:center;width:44px;padding:0;vertical-align:middle}
#tools button.icon svg{width:20px;height:20px;display:block}
#tools button.icon[aria-pressed=true]{color:#145FE0;background:color-mix(in srgb,#145FE0 12%,transparent)}
#tools button.icon[aria-pressed=true] svg{fill:currentColor}
#tools button:focus-visible,#tools summary:focus-visible{outline:2px solid currentColor;outline-offset:2px}
#tools small{opacity:.82}
#tools p{white-space:pre-wrap;line-height:1.7}
#tools article{padding:16px 0;border-bottom:1px solid #8886}
#tools article.empty{background:transparent;border:1px solid #8886;border-radius:12px;padding:32px;text-align:center}
#tools button{padding:0 12px}
#tools summary{cursor:pointer;margin:12px 0;min-height:44px;display:flex;align-items:center}
@media (prefers-color-scheme:dark){#tools button.icon[aria-pressed=true]{color:#8AB4FF;background:color-mix(in srgb,#8AB4FF 16%,transparent)}}
@media (prefers-reduced-motion:reduce){#tools button{transition-duration:.01ms}}
""")

def space():
    return ('temporary:' if st.session_state.temporary else 'workspace:')+st.session_state.workspace_id

def actions(turn):
    text=turn.get('text') or turn.get('content','')
    q=turn['q']
    ident=turn.get('answer_id') or hashlib.sha256((q+text).encode()).hexdigest()
    refs=list(turn.get('refs',[]))
    for i in dict.fromkeys(turn.get('citations',[])):
        h=turn['hits'][i-1]
        m=h['metadata']
        page=f" · 第 {m['page']} 页" if m.get('page') else ''
        refs.append([f"[{i}] {m['name']}"+page,h['text']])
    widget(data=dict(space=space(),conversation_id=turn.get('conversation_id'),message_id=ident,
                doc_ids=[turn['hits'][i-1]['metadata']['document_id'] for i in dict.fromkeys(turn.get('citations',[]))],id=ident,q=q,text=text,refs=refs,knowledge_base_id=turn.get('knowledge_base_id'),base=turn.get('base','示例知识库')),key='actions_'+ident)

def favorites(c):
    st.caption('收藏和反馈仅在此临时工作区可见。' if st.session_state.temporary else '仅保存在本浏览器，清除网站数据会移除收藏及反馈。')
    widget(data=dict(list=True,space=space(),available=[d['id'] for b in c.bases() for d in c.docs(b['id']) if d['index_status']=='ready']),key='favorites')
