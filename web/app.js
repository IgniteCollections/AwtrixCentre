'use strict'
const $ = id => document.getElementById(id)
const isHA=id=>state.installed[id]?.source.provider==='ha.state'
let state, chosen, editing, entities=[], initialized=false, serial=0
async function api(action, data={}) {
  if(offline&&!['market','status','logs','artwork'].includes(action))throw Error('离线预览不能修改配置')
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
  window.dispatchEvent(new Event('iconsupdated'))
  hardwareUI()
  $('offline').hidden=!offline
  $('matrixLabel').textContent=offline?'AWTRIX 3 · 离线':'32 × 8 LED'
  $('add').disabled=offline
  $('connect').inert=offline
  $('connect').classList.toggle('readonly',offline)
  for(const btn of document.querySelectorAll('.toggle,.remove,.quick,#catalog button,#import,#reload'))btn.disabled=offline
  lastText=''
  selectCard()
}
$('target').onchange=()=>{chooseModel($('target').value==='3');location.hash='dashboard'}

// Expand the same logical panel to RGB888 for local AWTRIX 3 bitmap preview.
function previewRGB(v){
  const r=v>>11,g=(v>>5)&63,b=v&31
  return offline?[(r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2)]:[r*8,g*4,b*8]
}
let bitmapTimer
function bitmapPreview(result){
  const key=JSON.stringify([result.text,result.color,result.icon,result.amount,result.palette,result.upColor,result.downColor,result.displayMode,result.priceColor])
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
  const distributionChanged=JSON.stringify(state?.distribution)!==JSON.stringify(next.distribution)
  state=next
  if(distributionChanged)window.dispatchEvent(new Event('distributionchange'))
  $('summary').textContent=state.cards.filter(c=>c.enabled).length+' / '+state.cards.length+' 项启用 · 每 '+state.interval+' 秒切换'
  $('health').replaceChildren()
  const stream={live:'已连接',connecting:'连接中',denied:'权限不足',retry:'重连中'}
  for(const [key,value] of [['点阵屏幕',state.status.online?'在线':'离线'],['HA 事件',stream[state.status.events]||'未启用'],['已安装插件',Object.keys(state.installed).length+' 个']]){
    $('health').append(node('dt','',key),node('dd','',value))
  }
  renderEvents('recent',state.recent||[])
  hardwareUI()
  if($('editor').open)drawQuotes()
  if(changed) window.dispatchEvent(new Event('registrychange'))
  $('haState').textContent='HA 事件 · '+(stream[state.status.events]||'未启用')
  if(changed){
    $('shortcuts').replaceChildren()
    for(const p of Object.values(state.installed)){
      const button=node('button','quick','')
      button.append(iconFor(p.id),node('span','',p.name),node('small','','配置'))
      button.disabled=offline
      button.onclick=()=>edit(state.cards.find(c=>c.plugin===p.id),p.id)
      $('shortcuts').append(button)
    }
  }
  window.dispatchEvent(new Event('iconsupdated'))
  $('online').textContent='AWTRIX 2 '+(state.status.online?'在线':'离线')
  $('online').className=state.status.online?'ok':''
  $('error').textContent=state.status.error||state.status.pushError||''
  selectCard()
  $('list').replaceChildren()
  if(!state.cards.length)$('list').textContent='保存连接后，添加第一个插件。'
  for(const c of state.cards){
    const r=state.results[c.id],row=node('div','row'+(c.id===chosen?' active':''),'')
    const pick=node('button','choose',c.name)
    pick.append(node('small','',!c.enabled?'已暂停':r?.error||'预览：'+(r?.text||'正在读取')))
    if(c.plugin==='ha-entity'&&c.push&&c.push!=='off'&&c.enabled){
      const labels={live:'监听中',denied:'请检查 HA 事件权限',retry:'连接中断，等待重连'}
      const stamp=state.status.pushCard===c.id?' · 上次推送 '+new Date(state.status.pushTime*1000).toLocaleTimeString():''
      pick.append(node('small','', '事件 · '+(labels[state.status.events]||'连接中')+stamp))
    }
    if(isMarket(c.plugin)){
      const coins=c.plugin==='btc-usd'
      const keys=c.symbols||['BTC']
      const quotes=coins?state.coinQuotes:state.quotes
      const missing=keys.filter(k=>quotes[k]?.error)
      pick.append(node('small','',keys.length+(coins?' 个币种 · 24 小时':' 只自选')+(missing.length?' · 暂无报价：'+missing.join('、'):'')))
    }
    pick.title=offline?'预览':'编辑插件'
    pick.onclick=()=>{chosen=c.id;selectCard();if(!offline)edit(c)}
    const toggle=node('button','toggle','')
    toggle.setAttribute('role','switch');toggle.setAttribute('aria-label',c.name)
    toggle.setAttribute('aria-checked',String(c.enabled))
    toggle.onclick=()=>saveCards(state.cards.map(a=>a===c?{...a,enabled:!a.enabled}:a)).catch(fail)
    const remove=node('button','remove','×')
    remove.setAttribute('aria-label','删除'+c.name)
    remove.onclick=()=>{if(confirm('删除“'+c.name+'”？'))saveCards(state.cards.filter(a=>a!==c)).catch(fail)}
    remove.disabled=toggle.disabled=offline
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
    $('error').textContent=frames?'已提交点阵画面':'已提交，等待当前应用结束'
  }
  catch(e){fail(e)}finally{$('show').disabled=offline}
}
function isMarket(id){return id==='stocks'||id==='btc-usd'}
function paintChange(el,quote,override){
  const up=quote.change.startsWith('+')
  if(!up&&!quote.change.startsWith('-'))return
  const mode=override||$('palette').value
  if(mode==='custom'){
    const swatch=node('i','swatch','')
    swatch.style.backgroundColor=$(up?'upColor':'downColor').value
    el.prepend(swatch)
  }else{
    const redUp=mode==='red-up'||(mode==='market'&&quote.currency==='CNY')
    el.classList.add(up===redUp?'loss':'gain')
  }
}
function choices(){
  const type=$('plugin').value
  $('entityRow').hidden=!isHA(type);$('pathRow').hidden=!isHA(type);$('custom').hidden=type==='weather'||isMarket(type)
  $('haBrowse').hidden=$('haFormat').hidden=$('haFields').hidden=type!=='ha-entity'
  ruleUI();actionUI()
  const coins=type==='btc-usd'
  $('editor').classList.toggle('marketEditor',isMarket(type))
  $('title').textContent=isMarket(type)?state.installed[type].name:(editing?'编辑插件':'添加插件')
  $('changeTitle').textContent=coins?'24h 涨跌':'涨跌幅'
  $('stockFields').hidden=!isMarket(type)
  $('stockTime').hidden=coins
  if(isMarket(type))watchEntry()
  $('coinHelp').hidden=$('coinTime').hidden=!coins
  $('palette').options[0].hidden=$('palette').options[0].disabled=coins
  $('textNote').hidden=isMarket(type)
  drawQuotes()
  $('entity').required=isHA(type)
  batteryUI()
  $('entities').replaceChildren(...entities.filter(e=>type!=='weather'||e.id.startsWith('weather.')).map(e=>new Option(e.name,e.id)))
}
async function paths(value='',apply=false){
  resetFields()
  const id=$('entity').value, rev=++serial
  $('path').replaceChildren(new Option('实体状态',''))
  if(value)$('path').append(new Option(fieldName(value),value,true,true))
  if(!id||!isHA($('plugin').value)||$('plugin').value==='weather')return
  document.querySelector('#card button.wide').disabled=true
  try{
    const data=await api('fields',{entity:id,suggest:isEntity()})
    const fields=data.paths||data
    if(rev!==serial)return
    if(isEntity()){
      const atlas=await prepareArtwork().catch(()=>null)
      if(rev!==serial)return
      artAtlas=atlas
      iconHints=data.hints||{}
      styles=data.styles||{}
      const preferred={climate:'/current_temperature',water_heater:'/current_temperature'}[id.split('.')[0]]
      if(apply&&preferred&&fields.includes(preferred)){
        value=preferred
        $('path').append(new Option(fieldName(value),value,true,true))
      }
      suggestStyle(apply)
    }
    for(const p of fields)if(p!==value)$('path').append(new Option(fieldName(p),p))
    $('warning').textContent=''
  }catch(e){if(rev===serial)$('warning').textContent=e.message}
  finally{if(rev===serial)document.querySelector('#card button.wide').disabled=false}
}
function edit(card,initial){
  const installed=Object.values(state.installed)
  if(!installed.length){location.hash='market';return}
  $('plugin').replaceChildren(...installed.map(p=>new Option(p.name,p.id)))
  $('plugin').disabled=Boolean(card)
  editing=card
  lastSuggestedName=''
  styles={}
  $('unit').value=card?.unit||''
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
  $('batteryMode').value=card?.batteryMode||''
  $('socEntity').value=card?.socEntity||''
  $('haColor').value=card?.color||plugin.display.color
  $('push').value=card?.push||'off'
  $('trigger').value=card?.trigger||''
  $('cooldown').value=card?.cooldown??60
  clearImports()
  drawIcons(card?.icon||'auto')
  $('palette').value=card?.palette||($('plugin').value==='btc-usd'?'green-up':'market')
  $('upColor').value=card?.upColor||'#20ff68'
  $('downColor').value=card?.downColor||'#ff4040'
  resetWatch(card?.symbols,card)
  $('coinDecimals').value=card?.decimals??''
  $('template').value=card?.template||plugin.display.template
  $('decimals').value=(card&&'decimals' in card?card.decimals:plugin.display.decimals)??''
  $('aliases').value=Object.entries(card?.aliases||{}).map(([a,b])=>a+'='+b).join('\n')
  choices();paths(card?.path)
  $('editor').showModal()
  $('editor').scrollTop=0
  $('quotes').scrollTop=0
  loadEntities()
}
async function loadEntities(){
  const rev=++directoryRev
  if(!isHA($('plugin').value))return
  if(!state.ha){
    locate()
    $('directoryNote').textContent='请先连接 Home Assistant。'
    return
  }
  const grouped=isEntity()
  $('directoryNote').textContent='正在读取房间、设备和实体…'
  $('syncHA').disabled=true
  if(grouped)locate()
  try{
    const data=await api(grouped?'directory':'entities')
    if(rev!==directoryRev)return
    entities=grouped?data.rows:data
    if(!grouped){choices();return}
    $('socList').replaceChildren(...entities.filter(e=>e.id.startsWith('sensor.')).map(e=>new Option(e.name,e.id)))
    locate()
    if(styles[$('path').value])suggestStyle(false)
    $('directoryNote').textContent=data.grouped?'可按房间和设备筛选，也可直接搜索实体 ID。':'未获取房间信息，可直接选择或搜索实体。'
  }catch(e){
    if(rev===directoryRev)$('directoryNote').textContent=$('warning').textContent=e.message
  }finally{if(rev===directoryRev)$('syncHA').disabled=false}
}
$('entity').oninput=()=>{$('batteryMode').value='';$('socEntity').value='';resetFields();batteryUI();$('middle').value='repeat';actionUI()}
$('entity').onchange=()=>{if(isEntity())locate();paths('',true)}
$('plugin').onchange=()=>{
  const plugin=state.installed[$('plugin').value]
  $('name').value=plugin.name.slice(0,40)
  resetWatch()
  $('palette').value=plugin.id==='btc-usd'?'green-up':'market'
  $('coinDecimals').value=''
  $('template').value=plugin.display.template
  $('decimals').value=plugin.display.decimals??''
  $('batteryMode').value='';$('socEntity').value=''
  styles={};drawIcons('auto');$('unit').value='';$('aliases').value='';$('entity').value='';choices();paths();loadEntities()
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
  if(plugin==='ha-entity'){
    card.unit=$('unit').value.trim()
    card.color=$('haColor').value
    card.icon=$('iconGrid').dataset.selected
    if(card.icon==='auto'&&!$('batteryMode').value){
      if(recommendation)card.autoArt={id:recommendation.id,pixels:recommendation.pixels}
      else if(editing?.autoArt&&editing.entity===card.entity&&(editing.path||'')===$('path').value)
        card.autoArt=editing.autoArt
    }
    card.push=$('push').value
    if(card.push!=='off')card.cooldown=Number($('cooldown').value)
    if(!$('trigger').disabled)card.trigger=$('trigger').value.trim()
  }
  if(isMarket(plugin)){
    if(plugin==='btc-usd')card.decimals=$('coinDecimals').value===''?null:Number($('coinDecimals').value)
    if(!await readyWatch()||!$('editor').open)return
    card.symbols=[...watch.items]
    for(const [key,map] of [['displayBySymbol',watch.modes],['styleBySymbol',watch.styles]]){
      const saved=Object.fromEntries(card.symbols.filter(k=>map[k]).map(k=>[k,map[k]]))
      if(Object.keys(saved).length)card[key]=saved
    }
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
  if(plugin==='ha-entity'&&$('batteryMode').value){
    card.batteryMode=$('batteryMode').value
    const soc=$('socEntity').value.trim()
    if(soc)card.socEntity=soc
    card.icon='battery'
    card.path=''
  }
  try{
    chosen=card.id
    await saveCards(editing?state.cards.map(c=>c.id===card.id?card:c):[...state.cards,card])
    $('editor').close();location.hash='dashboard'
  }catch(e){$('warning').textContent=e.message}
}
async function poll(){
  if(location.hash==='#logs')loadLogs()
  try{await refresh()}catch(e){fail(e);$('online').className='';$('online').textContent='服务离线';state=undefined}
  setTimeout(poll,5000)
}
window.addEventListener("DOMContentLoaded",poll)

function hardwareUI(){
  if(!state)return
  $('keys').hidden=$('physical').hidden=offline
  $('playTrack').disabled=offline
  const last=state.cards.find(c=>c.id===state.status.last)
  document.querySelector('[data-key=middle]').textContent='中键 · '+({next:last?.plugin==='btc-usd'?'下一币种':'下一只',refresh:'刷新',toggle:'切换',turn_on:'打开',turn_off:'关闭'}[last?.middle]||'重播')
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
    await api('key',{key:e.target.dataset.key,target:state.status.last})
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

let artAtlas,iconHints={},recommendation
function explainIcon(){
  const selected=$('iconGrid').dataset.selected
  const manual=selected!=='auto'
  $('matchNote').textContent=recommendation?
    (manual?'手动选择中，自动推荐':'自动匹配')+' · '+recommendation.name+' · '+recommendation.reason+
    (recommendation.library?' · Open Iconic':''):''
}
function drawIcons(selected){
  const grid=$('iconGrid')
  grid.replaceChildren()
  grid.dataset.selected=selected
  const titles={auto:'自动',solar:'太阳能',plug:'插座',wifi:'无线网络',server:'服务器',camera:'摄像头',car:'汽车',snow:'制冷',fire:'火焰',washer:'洗衣机',plant:'植物',speaker:'音响',water:'漏水',...state.customNames,fan:'风扇',lock:'门锁',media:'影音',temperature:'温度',humidity:'湿度',light:'灯光',door:'门窗',battery:'电量',power:'用电',motion:'人体',switch:'开关',home:'住宅',bell:'提醒',none:'无图标'}
  recommendation=null
  const field=$('path').value,style=styles[field],id=$('entity').value
  if(style&&id&&isEntity()){
    const row=entities.find(e=>e.id===id)
    const {key,reason}=matchIcon(id,field,iconHints,row,style.icon,artAtlas?.lookup)
    const art=artAtlas?.atlas.get(key)?.()
    const builtin=key.startsWith('@')?key.slice(1):style.icon
    if(art)recommendation={...art,reason,library:true}
    else if(!artAtlas&&editing?.autoArt&&editing.entity===id&&(editing.path||'')===field)
      recommendation={...editing.autoArt,name:editing.autoArt.id,reason:'已保存'}
    else recommendation={id:builtin,name:titles[builtin],pixels:state.icons[builtin],reason:key.startsWith('@')?reason:'内置图标'}
  }
  explainIcon()
  for(const [key,title] of Object.entries(titles)){
    const btn=node('button','','');btn.append(node('span','',title))
    btn.type='button'
    btn.dataset.icon=key
    btn.title=title
    btn.setAttribute('aria-pressed',String(key===selected))
    const pixels=key==='auto'?recommendation?.pixels:state.icons?.[key]
    if(pixels){
      const canvas=document.createElement('canvas')
      canvas.width=36;canvas.height=32
      const paint=canvas.getContext('2d')
      pixels.forEach((v,i)=>{
        if(!v)return
        paint.fillStyle='rgb('+previewRGB(v).join(',')+')'
        paint.fillRect(i%9*4,Math.floor(i/9)*4,3.5,3.5)
      })
      btn.prepend(canvas)
    }
    btn.onclick=()=>{
      grid.dataset.selected=key
      explainIcon()
      filterIconGrid()
      batteryUI()
      for(const item of grid.children)item.setAttribute('aria-pressed',String(item===btn))
    }
    grid.append(btn)
  }
  filterIconGrid()
}
function ruleUI(){
  const mode=$('push').value
  const enabled=$('plugin').value==='ha-entity'&&mode!=='off'
  $('ruleFields').hidden=$('cooldown').disabled=!enabled
  $('cooldown').required=enabled
  const arg=enabled&&mode!=='change'
  $('triggerRow').hidden=$('trigger').disabled=!arg
  $('trigger').required=arg
  $('triggerTitle').textContent=mode==='event'?'事件名':mode==='equals'?'目标值':'阈值'
  $('trigger').placeholder=mode==='event'?'doorbell_pressed':mode==='equals'?'on':'20'
  $('ruleHelp').textContent=!enabled?'':mode==='event'?'有 entity_id 时只匹配此实体，未指定时按事件名触发。':'比较所选状态或属性的原值，冷却期间不重复推送。'
}
function actionUI(){
  const ha=$('plugin').value==='ha-entity'
  const allowed=['repeat']
  if(ha)allowed.push('refresh')
  if(ha&&/^(light|switch|input_boolean|fan)\./.test($('entity').value))allowed.push('toggle','turn_on','turn_off')
  $('middle').options[1].textContent=$('plugin').value==='btc-usd'?'下一币种':'下一只股票'
  if(isMarket($('plugin').value))allowed.push('next')
  for(const item of $('middle').options)item.hidden=item.disabled=!allowed.includes(item.value)
  if(!allowed.includes($('middle').value))$('middle').value='repeat'
  $('actionHelp').hidden=!['toggle','turn_on','turn_off'].includes($('middle').value)
  const only=$('soundWhen').querySelector('[value=event]')
  only.hidden=only.disabled=!ha
  if(!ha&&$('soundWhen').value==='event')$('soundWhen').value='manual'
}
$('push').onchange=ruleUI
$('middle').onchange=actionUI

let directoryRev=0, styles={}, lastSuggestedName=''
const isEntity=()=>$('plugin').value==='ha-entity'
function groupOptions(id,rows,key,title,empty,all,selected){
  const groups=new Map()
  for(const item of rows){
    const value=item[key]||'-'
    if(!groups.has(value))groups.set(value,[item[title]||item[key]||empty,0])
    groups.get(value)[1]++
  }
  const options=Array.from(groups).sort((a,b)=>a[1][0].localeCompare(b[1][0],'zh-CN'))
  $(id).replaceChildren(new Option(all,''),...options.map(([value,[name,n]])=>new Option(name+' · '+n,value)))
  if(groups.has(selected))$(id).value=selected
}
function matchesGroup(row,key,id){
  return !$(id).value||(row[key]||'-')===$(id).value
}
function browse(current){
  const room=entities.filter(e=>matchesGroup(e,'area','room'))
  groupOptions('device',room,'device','label','未关联设备','全部设备',current?.device||'')
  const subset=room.filter(e=>matchesGroup(e,'device','device'))
  showEntities(subset)
}
function showEntities(rows){
  $('pickEntity').replaceChildren(new Option('选择实体 · '+rows.length+' 项',''),
    ...rows.map(e=>new Option((e.available===false?'暂不可用 · ':'')+(e.name||e.id)+' · '+e.id,e.id)))
  if(rows.some(e=>e.id===$('entity').value))$('pickEntity').value=$('entity').value
  $('entities').replaceChildren(...rows.map(e=>new Option(e.name,e.id)))
}
function locate(){
  const current=entities.find(e=>e.id===$('entity').value)
  groupOptions('room',entities,'area','room','未分配房间','全部房间',current?.area||'')
  browse(current)
}
function resetFields(){
  document.querySelector('#card button.wide').disabled=false
  styles={}
  $('autoStyle').disabled=true
  $('styleNote').textContent=''
  if(isEntity())drawIcons($('iconGrid').dataset.selected||'auto')
  $('path').replaceChildren(new Option('实体状态',''))
  ++serial
}
function clearSelection(){
  $('entity').value=''
  $('middle').value='repeat'
  $('batteryMode').value='';$('socEntity').value='';batteryUI()
  actionUI()
  resetFields()
}
$('room').onchange=()=>{clearSelection();browse()}
$('device').onchange=()=>{
  clearSelection()
  const rows=entities.filter(e=>matchesGroup(e,'area','room')&&matchesGroup(e,'device','device'))
    .sort((a,b)=>(a.rank??40)-(b.rank??40))
  showEntities(rows)
  const best=rows[0]
  if($('device').value&&$('device').value!=='-'&&best&&best.available!==false){
    $('pickEntity').value=best.id
    $('filterIcons').value=''
    $('pickEntity').onchange()
    $('directoryNote').textContent='已推荐 '+(best.name||best.id)+'，可切换显示信息或修改图标。'
  }else $('directoryNote').textContent='请选择要显示的信息。'
}
$('syncHA').onclick=()=>loadEntities()
$('pickEntity').onchange=()=>{
  const id=$('pickEntity').value
  clearSelection()
  if(!id)return
  $('entity').value=id
  actionUI()
  paths('',true)
}
function suggestStyle(apply){
  const suggestion=styles[$('path').value]
  $('autoStyle').disabled=!suggestion
  if(!suggestion)return
  const {unit,decimals}=suggestion
  drawIcons($('iconGrid').dataset.selected||'auto')
  $('styleNote').textContent='建议 · '+(unit||'无单位')+' · '+(decimals==null?'原文':decimals+' 位小数')
  batteryUI()
  if(!apply)return
  $('unit').value=unit
  $('decimals').value=decimals??''
  $('template').value='{value}'
  const name=entities.find(e=>e.id===$('entity').value)?.name
  if(name&&(!$('name').value||$('name').value===lastSuggestedName||$('name').value===state.installed['ha-entity'].name)){
    lastSuggestedName=$('name').value=name.slice(0,40)
  }
}
$('autoStyle').onclick=()=>{$('filterIcons').value='';drawIcons('auto');suggestStyle(true)}
$('path').onchange=()=>{if(isEntity())suggestStyle(true)}

function fieldName(path){
  const names={'/current_temperature':'当前温度','/temperature':'温度','/brightness':'亮度','/humidity':'湿度',
    '/battery_level':'电量','/percentage':'百分比','/current_humidity':'当前湿度','/volume_level':'音量',
    '/media_title':'播放标题','/wind_speed':'风速','/pressure':'气压','/current_position':'当前位置'}
  return names[path]?names[path]+' · '+path:path
}
let logRows=[],readingLogs=false
function renderEvents(id,rows){
  const box=$(id)
  box.replaceChildren()
  if(!rows.length)box.append(node('small','empty',id==='recent'?'暂无活动':'暂无匹配记录'))
  for(const row of rows){
    const item=node('div','event','')
    const time=new Date(row.time*1000)
    const stamp=node('time','',time.toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}))
    item.append(stamp,node('span','module',row.group),node('span','message',row.message),
      node('span',row.error?'bad':'good',row.error?'异常':'正常'))
    box.append(item)
  }
}
function filterLogs(){
  const q=$('logSearch').value.trim().toLowerCase(), level=$('level').value
  renderEvents('history',logRows.filter(r=>(level==='all'||r.error===(level==='error'))&&
    (r.group+' '+r.message).toLowerCase().includes(q)))
}
async function loadLogs(){
  if(readingLogs)return
  readingLogs=true
  try{
    const data=await api('logs')
    logRows=data.rows
    $('retention').textContent=(data.persistent?'本地记录':'仅内存')+' · 最近 200 条'
    filterLogs()
  }catch(e){$('retention').textContent=e.message}
  finally{readingLogs=false}
}
$('logSearch').oninput=$('level').onchange=filterLogs
$('getLogs').onclick=loadLogs

function batteryUI(){
  const mode=$('batteryMode').value
  const selected=$('iconGrid').dataset.selected
  const ha=isEntity()
  $('batteryPanel').hidden=!ha||!(mode||selected==='battery'||styles['']?.icon==='battery'||styles['']?.unit==='kWh')
  $('batteryOptions').hidden=!mode
  $('socRow').hidden=mode==='capacity'
  $('socEntity').required=ha&&mode==='both'
  $('socEntity').disabled=!ha||!mode||mode==='capacity'
  $('iconGrid').inert=ha&&!!mode
  $('iconTools').hidden=ha&&!!mode
  if(!ha)return
  for(const id of ['pathRow','haFormat','custom','textNote'])$(id).hidden=!!mode
  $('batteryHint').textContent=mode==='percent'?'百分比实体留空时使用下方主实体（%）。':
    '下方主实体提供剩余容量（kWh）。电池图标固定，读数向左滚动。'
}
$('batteryMode').onchange=()=>{
  if($('batteryMode').value){
    drawIcons('battery')
    const source=$('entity').value
    const match=source.replace(/_available_kwh$/,'_soc')
    if(!$('socEntity').value&&source!==match&&entities.some(e=>e.id===match))$('socEntity').value=match
  }
  batteryUI()
}
