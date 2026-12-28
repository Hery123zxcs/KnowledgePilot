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
 function button(p,label,icon,fn){
   const b=el(p,'button',icon)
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
   copy(bar,d.text)
   const pressed=(b,value)=>b.setAttribute('aria-pressed',String(value))
   const votes={}
   for(const [type,title,icon] of [['up','点赞','赞'],['down','点踩','踩']]){
     votes[type]=button(bar,title,icon,()=>{
       const next=JSON.parse(storage.getItem(vote))?.feedback_type===type?null:type
       if(next)storage.setItem(vote,JSON.stringify({answer_id:d.id,feedback_type:next,created_at:new Date().toISOString()}))
       else storage.removeItem(vote)
       for(const t in votes)pressed(votes[t],next===t)
       status.textContent=next?'已反馈':'已取消反馈'
     })
     pressed(votes[type],JSON.parse(storage.getItem(vote))?.feedback_type===type)
   }
   const star=button(bar,'收藏','☆ 收藏',b=>{
      const add=!storage.getItem(key)
      if(add)storage.setItem(key,JSON.stringify({...d,answer_id:d.id,favorite_id:crypto.randomUUID(),created_at:new Date().toISOString()}))
      else storage.removeItem(key)
      pressed(b,add)
      b.textContent=add?'★ 已收藏':'☆ 收藏'
      status.textContent=add?'已收藏':'已取消收藏'
   })
   pressed(star,!!storage.getItem(key))
   if(storage.getItem(key))star.textContent='★ 已收藏'
 }catch{status.textContent='无法读取本地记录，请检查浏览器存储权限。'}
}
""",css="""
#tools {color:inherit;overflow-wrap:anywhere;font:inherit}
#tools button {font:inherit;font-size:15px;color:inherit;background:transparent;cursor:pointer;min-width:44px;min-height:44px;border:0;border-radius:8px;transition:background-color 160ms cubic-bezier(.23,1,.32,1)}
#tools button:hover,#tools button[aria-pressed=true]{background:color-mix(in srgb,currentColor 14%,transparent)}
#tools button[aria-pressed=true]{outline:1px solid currentColor}
#tools button:focus-visible,#tools summary:focus-visible{outline:2px solid currentColor;outline-offset:2px}
#tools small{opacity:.82}
#tools p{white-space:pre-wrap;line-height:1.7}
#tools article{padding:16px 0;border-bottom:1px solid #8886}
#tools article.empty{background:transparent;border:1px solid #8886;border-radius:12px;padding:32px;text-align:center}
#tools button{padding:0 12px}
#tools summary{cursor:pointer;margin:12px 0;min-height:44px;display:flex;align-items:center}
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
