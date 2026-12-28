'use strict'
const $ = id => document.getElementById(id)
const isHA=id=>state.installed[id]?.source.provider==='ha.state'
let state, chosen, editing, entities=[], initialized=false, serial=0
async function api(action, data={}) {
  const response=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  const res=await response.json()
  if(!response.ok) throw Error(res.error||'请求失败')
  return res
}
const node=(tag,cls,text)=>{const n=document.createElement(tag);n.className=cls;n.textContent=text;return n}
const logo=$('logo').getContext('2d')
logo.fillStyle='#10b834'
;[260,136,508,886,2047,1539,1277,80,396].forEach((bits,y)=>{
  for(let i=0;i<11;i++) if(bits&(1<<i)) logo.fillRect(i*4,y*4,4,4)
})
const dots=$('matrix').getContext('2d'),buf=document.createElement('canvas')
buf.width=900;buf.height=10
const ctx=buf.getContext('2d',{willReadFrequently:true})
let lastText='',width=0,pixels,color,offset=0
let offline=false
function chooseModel(isOffline){
  offline=isOffline
  hardwareUI()
  $('model2').setAttribute('aria-pressed',String(!offline))
  $('model3').setAttribute('aria-pressed',String(offline))
  lastText=''
  selectCard()
}
$('model2').onclick=()=>chooseModel(false)
$('model3').onclick=()=>chooseModel(true)

// Expand the same logical panel to RGB888 for local AWTRIX 3 bitmap preview.
function previewRGB(v){
  const r=v>>11,g=(v>>5)&63,b=v&31
  return offline?[(r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2)]:[r*8,g*4,b*8]
}
let bitmapTimer
function bitmapPreview(result){
  const key=JSON.stringify([result.text,result.palette,result.upColor,result.downColor])
  if(lastText===key)return
  clearTimeout(bitmapTimer)
  lastText=key
  width=0
  const still=matchMedia('(prefers-reduced-motion: reduce)').matches
  const sequence=still?result.frames.filter(([,ms])=>ms>=800):result.frames
  function frame(index){
    const [data,ms]=sequence[index]
    dots.clearRect(0,0,800,200)
    for(let i=0;i<256;i++){
      const v=data[i]
      dots.fillStyle=v?'rgb('+previewRGB(v).join(',')+')':'#282928'
      dots.shadowBlur=v?12:0
      dots.shadowColor=dots.fillStyle
      dots.beginPath()
      dots.arc((i%32+.5)*25,(Math.floor(i/32)+.5)*25,9,0,Math.PI*2)
      dots.fill()
    }
    if(sequence.length>1)bitmapTimer=setTimeout(()=>frame((index+1)%sequence.length),still?1800:ms)
  }
  frame(0)
}
function preview(text,ink){
  clearTimeout(bitmapTimer)
  if(text+ink===lastText)return
  lastText=text+ink; color=ink; offset=0
  ctx.clearRect(0,0,900,10)
  ctx.font='bold 10px monospace'
  ctx.fillText(text,0,9)
  width=Math.ceil(ctx.measureText(text).width)
  pixels=ctx.getImageData(0,0,900,10).data
  paint()
}
function paint(){
  if(!pixels)return
  dots.clearRect(0,0,800,200)
  for(let x=0;x<40;x++)for(let y=0;y<10;y++){
    const i=width<=40?x-Math.floor((40-width)/2):(x+offset)%(width+6)
    const lit=i>=0 && pixels[4*(900*y+i)+3]>80
    dots.fillStyle=lit?color:'#282928'
    dots.shadowBlur=lit?14:0;dots.shadowColor=color
    dots.beginPath();dots.arc(10+x*20,10+y*20,7.3,0,Math.PI*2);dots.fill()
  }
}
setInterval(()=>{if(width>40&&!document.hidden&&!matchMedia('(prefers-reduced-motion: reduce)').matches){offset++;paint()}},180)
function selectCard(){
  $('show').textContent=offline?'仅预览 · 未接入':'立即显示'
  if(!state)return
  const c=state.cards.find(c=>c.id===chosen)||state.cards[0]
  chosen=c?.id
  const r=state.results[chosen]
  $('current').textContent=c?.name||'尚无插件'
  $('show').disabled=offline||!c
  if(r?.frames)bitmapPreview(r)
  else preview(r?.text||'--',r?.color||'#63ffab')
}
async function refresh(){
  const next=await api('status')
  if(!initialized){
    for(const k of ['host','ha','interval'])$(k).value=next[k]
    initialized=true
  }
  if(JSON.stringify(next)===JSON.stringify(state))return
  if(next.status.sent!==state?.status.sent)chosen=next.status.last
  const changed=JSON.stringify([state?.installed,state?.cards])!==JSON.stringify([next.installed,next.cards])
  state=next
  hardwareUI()
  if($('editor').open)drawQuotes()
  if(changed) window.dispatchEvent(new Event('registrychange'))
  $('online').textContent='AWTRIX 2 '+(state.status.online?'在线':'离线')
  $('online').className=state.status.online?'ok':''
  $('error').textContent=state.status.error||''
  selectCard()
  $('list').replaceChildren()
  if(!state.cards.length)$('list').textContent='保存连接后，添加第一个插件。'
  for(const c of state.cards){
    const r=state.results[c.id],row=node('div','row'+(c.id===chosen?' active':''),'')
    const pick=node('button','choose',c.name)
    pick.append(node('small','',!c.enabled?'已暂停':r?.error||'预览：'+(r?.text||'正在读取')))
    if(c.plugin==='stocks'){
      const missing=c.symbols.filter(k=>state.quotes[k]?.error)
      pick.append(node('small','',c.symbols.length+' 只自选'+(missing.length?' · 暂无报价：'+missing.join('、'):'')))
    }
    pick.title='编辑插件'
    pick.onclick=()=>{chosen=c.id;selectCard();edit(c)}
    const toggle=node('button','toggle','')
    toggle.setAttribute('role','switch');toggle.setAttribute('aria-label',c.name)
    toggle.setAttribute('aria-checked',String(c.enabled))
    toggle.onclick=()=>saveCards(state.cards.map(a=>a===c?{...a,enabled:!a.enabled}:a)).catch(fail)
    const remove=node('button','remove','×')
    remove.setAttribute('aria-label','删除'+c.name)
    remove.onclick=()=>{if(confirm('删除“'+c.name+'”？'))saveCards(state.cards.filter(a=>a!==c)).catch(fail)}
    const icon=iconFor(c.plugin)
    row.append(icon,pick,toggle,remove);$('list').append(row)
  }
}
function fail(e){$('error').textContent=e.message}
async function saveCards(cards){
  await api('cards',{cards});await refresh()
}
$('connect').onsubmit=async e=>{
  e.preventDefault();$('message').textContent='正在验证连接…'
  try{
    await api('connect',Object.fromEntries(['host','ha','token','interval'].map(k=>[k,$(k).value])))
    $('token').value='';entities=[];$('message').textContent='已连接 Home Assistant 和 AWTRIX 2'
    await refresh()
  }catch(e){$('message').textContent=e.message}
}
$('show').onclick=async()=>{
  if(offline)return
  $('show').disabled=true
  try{
    await api('show',{id:chosen})
    await refresh()
    const frames=state.results[chosen]?.frames
    if(frames){
      lastText=''
      bitmapPreview(state.results[chosen])
    }
    $('error').textContent=frames?.length===1?'已提交天气图标':frames?'已提交股票滚动':'已提交，等待当前应用结束'
  }
  catch(e){fail(e)}finally{$('show').disabled=offline}
}
function tickers(){
  return $('symbols').value.toUpperCase().split(/[\s,，;；、]+/).filter(Boolean)
}
function paintChange(el,quote){
  const up=quote.change.startsWith('+')
  if(!up&&!quote.change.startsWith('-'))return
  const mode=$('palette').value
  if(mode==='custom'){
    const swatch=node('i','swatch','')
    swatch.style.backgroundColor=$(up?'upColor':'downColor').value
    el.prepend(swatch)
  }else{
    const redUp=mode==='red-up'||(mode==='market'&&quote.currency==='CNY')
    el.className=up===redUp?'loss':'gain'
  }
}
function drawQuotes(){
  $('colors').hidden=$('palette').value!=='custom'

  const list=$('quotes')
  list.replaceChildren()
  if($('plugin').value!=='stocks')return
  for(const ticker of [...new Set(tickers())].slice(0,20)){
    const q=state.quotes?.[ticker]
    const row=node('div','quote','')
    row.append(node('b','',ticker))
    if(q?.price && q.until*1000>Date.now()){
      const time=new Date(q.asOf*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})
      const delta=node('b','',q.change)
      paintChange(delta,q)
      const fetched=new Date(q.updated*1000).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'})
      const age=Date.now()-q.asOf*1000
      row.append(node('span','',q.currency+' '+q.price),delta,
        node('small','',q.source+' · 报价 '+time+' · 抓取 '+fetched+(age>86400000?' · 非当日报价':'')))
    }else{
      row.append(node('small','emptyQuote',q?.error||'保存后获取报价'))
    }
    list.append(row)
  }
}
for(const id of ['symbols','palette','upColor','downColor'])$(id).oninput=drawQuotes
function choices(){
  const type=$('plugin').value
  $('entityRow').hidden=!isHA(type);$('pathRow').hidden=!isHA(type);$('custom').hidden=type==='weather'||type==='stocks'
  $('middle').options[1].disabled=type!=='stocks'
  if(type!=='stocks')$('middle').value='repeat'
  $('stockFields').hidden=type!=='stocks'
  $('symbols').required=type==='stocks'
  $('textNote').hidden=type==='stocks'
  drawQuotes()
  $('entity').required=isHA(type)
  $('entities').replaceChildren(...entities.filter(e=>type!=='weather'||e.id.startsWith('weather.')).map(e=>new Option(e.name,e.id)))
}
async function paths(value=''){
  const id=$('entity').value, rev=++serial
  $('path').replaceChildren(new Option('实体状态',''))
  if(value)$('path').append(new Option(value,value,true,true))
  if(!id||!isHA($('plugin').value)||$('plugin').value==='weather')return
  try{
    const fields=await api('fields',{entity:id})
    if(rev!==serial)return
    for(const p of fields)if(p!==value)$('path').append(new Option(p,p))
    $('warning').textContent=''
  }catch(e){$('warning').textContent=e.message}
}
function edit(card,initial){
  const installed=Object.values(state.installed)
  if(!installed.length){location.hash='market';return}
  $('plugin').replaceChildren(...installed.map(p=>new Option(p.name,p.id)))
  $('plugin').disabled=Boolean(card)
  editing=card
  $('effects').open=false
  $('middle').value=card?.middle||'repeat'
  $('soundWhen').value=card?.soundWhen||'manual'
  $('audioNote').textContent=''
  populateSounds(card?.sound||0)
  $('title').textContent=card?'编辑插件':'添加插件'
  $('warning').textContent=''
  $('plugin').value=card?.plugin||initial||installed[0].id
  const plugin=state.installed[$('plugin').value]
  $('name').value=card?.name||plugin.name.slice(0,40)
  $('entity').value=card?.entity||''
  $('palette').value=card?.palette||'market'
  $('upColor').value=card?.upColor||'#20ff68'
  $('downColor').value=card?.downColor||'#ff4040'
  $('symbols').value=card?.symbols?.join(', ')||'AAPL'
  $('template').value=card?.template||plugin.display.template
  $('decimals').value=(card&&'decimals' in card?card.decimals:plugin.display.decimals)??''
  $('aliases').value=Object.entries(card?.aliases||{}).map(([a,b])=>a+'='+b).join('\n')
  choices();paths(card?.path)
  $('editor').showModal()
  loadEntities()
}
function loadEntities(){
  if(isHA($('plugin').value)&&!entities.length&&state.ha)
    api('entities').then(data=>{entities=data;choices()}).catch(e=>$('warning').textContent=e.message)
}
$('entity').onchange=()=>paths()
$('plugin').onchange=()=>{
  const plugin=state.installed[$('plugin').value]
  $('name').value=plugin.name.slice(0,40)
  $('template').value=plugin.display.template
  $('decimals').value=plugin.display.decimals??''
  $('aliases').value='';$('entity').value='';choices();paths();loadEntities()
}
$('close').onclick=()=>$('editor').close()
$('add').onclick=()=>edit()
$('card').onsubmit=async e=>{
  e.preventDefault()
  const plugin=$('plugin').value
  const card={id:editing?.id||crypto.randomUUID(),plugin,name:$('name').value,enabled:editing?.enabled??true}
  card.middle=$('middle').value
  card.sound=Number($('sound').value)
  card.soundWhen=$('soundWhen').value
  if(isHA(plugin))card.entity=$('entity').value
  if(plugin==='stocks'){
    card.symbols=tickers()
    card.palette=$('palette').value
    if(card.palette==='custom'){
      card.upColor=$('upColor').value
      card.downColor=$('downColor').value
    }
  }
  else if(plugin!=='weather'){
    card.path=$('path').value;card.template=$('template').value
    card.decimals=$('decimals').value===''?null:Number($('decimals').value)
    card.aliases=Object.fromEntries($('aliases').value.split('\n').filter(a=>a.includes('=')).map(a=>[a.slice(0,a.indexOf('=')),a.slice(a.indexOf('=')+1)]))
  }
  try{
    chosen=card.id
    await saveCards(editing?state.cards.map(c=>c.id===card.id?card:c):[...state.cards,card])
    $('editor').close();location.hash='dashboard'
  }catch(e){$('warning').textContent=e.message}
}
async function poll(){
  try{await refresh()}catch(e){fail(e);$('online').className='';$('online').textContent='服务离线';state=undefined}
  setTimeout(poll,5000)
}
window.addEventListener("DOMContentLoaded",poll)

function hardwareUI(){
  if(!state)return
  $('keys').hidden=$('physical').hidden=offline
  $('playTrack').disabled=offline
  const last=state.cards.find(c=>c.id===state.status.last)
  document.querySelector('[data-key=middle]').textContent=last?.middle==='next'?'中键 · 下一只':'中键 · 重播'
  const status={listening:'已订阅',connecting:'连接中',retry:'等待重连',off:'未启用'}
  $('keyStatus').textContent=state.buttons?(status[state.status.buttons]||'连接中'):'未启用'
  $('bind').textContent=state.buttons?'关闭实体按键':'启用实体按键'
  $('buttonPort').disabled=state.buttons
  if(state.buttons||!$('physical').open)$('buttonPort').value=state.buttonPort
  if(state.status.lastKey){
    $('keyNote').textContent='最近操作 · '+({left:'左键',middle:'中键',right:'右键'})[state.status.lastKey]+' '+new Date(state.status.keyTime*1000).toLocaleTimeString()
  }
}
$('bind').onclick=async()=>{
  if(offline)return
  try{
    await api('buttons',{enabled:!state.buttons,port:Number($('buttonPort').value)})
    await refresh()
  }catch(e){$('keyNote').textContent=e.message}
}
$('keys').onclick=async e=>{
  if(offline||!e.target.dataset.key)return
  try{
    await api('key',{key:e.target.dataset.key})
    await refresh()
  }catch(err){fail(err)}
}
const player=new Audio()
function populateSounds(id){
  $('sound').replaceChildren(new Option('静音','0'),...state.sounds.map(s=>new Option(String(s.id).padStart(4,'0')+' · '+s.name,s.id)))
  $('sound').value=String(id)
  $('sound').onchange()
}
$('sound').onchange=()=>{
  player.pause()
  $('trackTools').hidden=!Number($('sound').value)
  $('removeTrack').hidden=Number($('sound').value)<104
  $('audioNote').textContent=''
}
$('editor').addEventListener('close',()=>player.pause())
$('addTrack').onclick=()=>$('trackFile').click()
$('trackFile').onchange=async e=>{
  const file=e.target.files[0]
  e.target.value=''
  if(!file)return
  try{
    if(file.size>256*1024)throw Error('文件超过 256 KB')
    const mp3=await new Promise((resolve,reject)=>{
      const reader=new FileReader()
      reader.onload=()=>resolve(reader.result.split(',')[1])
      reader.onerror=()=>reject(Error('读取失败'))
      reader.readAsDataURL(file)
    })
    const result=await api('upload',{mp3})
    await refresh()
    populateSounds(result.id)
    $('audioNote').textContent='已保存到本地。下载音效包并复制到卡后，设备才能播放。'
  }catch(err){$('audioNote').textContent=err.message}
}
$('hear').onclick=async()=>{
  player.src='/sounds/'+$('sound').value.padStart(4,'0')+'.mp3'
  try{await player.play()}catch(e){$('audioNote').textContent='本机无法播放此文件'}
}
$('playTrack').onclick=async()=>{
  if(offline)return
  try{
    await api('playSound',{id:Number($('sound').value)})
    $('audioNote').textContent='已请求设备播放，请确认卡上有对应文件。'
  }catch(e){$('audioNote').textContent=e.message}
}
$('removeTrack').onclick=async()=>{
  if(!confirm('移除这份本地音效？设备存储卡不受影响。'))return
  try{
    await api('removeSound',{id:Number($('sound').value)})
    await refresh()
    populateSounds(0)
  }catch(e){$('audioNote').textContent=e.message}
}
