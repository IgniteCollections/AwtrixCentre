'use strict'
// This draft belongs to one open editor. A late response cannot change the next draft.
let watch
const presets={
  auto:['AAPL','MSFT','NVDA','BHP.AX','600519.SH'],
  US:['AAPL','MSFT','NVDA','TSLA','GOOGL','AMZN'],
  AU:['BHP.AX','CBA.AX','CSL.AX','WBC.AX','NAB.AX'],
  CN:['600519.SH','000001.SZ','300750.SZ','920001.BJ'],
  coin:['BTC','ETH','SOL','XRP','DOGE','LTC']
}
const venueOf=s=>s.endsWith('.AX')?'AU':/\.(SH|SZ|BJ)$/.test(s)?'CN':'US'
function resetWatch(symbols,card){
  stopPreview()
  $('groupStyle').open=false
  const coins=$('plugin').value==='btc-usd'
  watch={items:[...(symbols||[coins?'BTC':'AAPL'])],coins,edit:-1,busy:false}
  watch.selected=watch.items[0]
  watch.styles=structuredClone(card?.styleBySymbol||{})
  watch.modes={...card?.displayBySymbol}
  $('symbols').value=''
  $('venue').value='auto'
  $('undoSymbol').hidden=true
  $('quotes').replaceChildren()
  $('quotes').scrollTop=0
  watchMessage('')
}
function watchMessage(text,bad=false){
  $('symbolNotice').textContent=text
  $('symbolNotice').classList.toggle('problem',bad)
}
function watchEntry(){
  const {coins,edit,items,busy}=watch
  const changing=edit>=0
  const market=coins?'coin':$('venue').value
  $('venue').hidden=coins
  $('symbolLabel').textContent=changing?'修改 '+items[edit]:coins?'添加币种':'添加股票'
  $('appendSymbol').textContent=changing?'替换':'添加'
  $('stopEdit').hidden=!changing
  $('symbols').placeholder={coin:'BTC, ETH, SOL',auto:'AAPL, BHP.AX, 600519',US:'AAPL, NVDA',AU:'BHP, CBA',CN:'600519, 000001'}[market]
  $('entryHelp').textContent=changing?'输入一个代码，替换后保留原位置。':
    ({coin:'输入币种简称，不带交易对。',auto:'美股直接填代码，澳股加 .AX，A 股填六位数字。',US:'输入美股代码。',AU:'自动补全 .AX 后缀。',CN:'自动识别沪、深、北交易所。'}[market]+'回车添加，也可批量粘贴。')
  for(const id of ['venue','appendSymbol','stopEdit','undoSymbol','plugin'])$(id).disabled=busy||(id==='plugin'&&!!editing)
  $('symbols').readOnly=busy
  $('fastSymbols').replaceChildren()
  for(const symbol of presets[market]){
    const exists=items.includes(symbol)
    const b=node('button','', (exists?'✓ ':'+ ')+symbol)
    b.type='button'
    b.disabled=busy||exists
    b.dataset.symbol=symbol
    b.onclick=()=>applySymbols([symbol],[symbol],false)
    $('fastSymbols').append(b)
  }
}
function resetEntry(){
  watch.edit=-1
  $('symbols').value=''
  watchEntry()
}
function occupied(items){
  const keys=new Set(items)
  for(const c of state.cards)if(c.plugin===$('plugin').value&&c.id!==editing?.id)
    for(const key of c.symbols||['BTC'])keys.add(key)
  return keys.size
}
function applySymbols(raw,normalized,typed){
  const {items,edit}=watch
  const rejected=[],added=[]
  let duplicates=0,full=false
  for(const [i,key] of normalized.entries()){
    if(!key){rejected.push(raw[i]);continue}
    if(items.includes(key)&&items.indexOf(key)!==edit){duplicates++;continue}
    const next=[...items]
    if(edit>=0)next[edit]=key
    else next.push(key)
    if(occupied(next)>20){full=true;rejected.push(raw[i]);continue}
    items.splice(0,items.length,...next)
    added.push(key)
  }
  if(added.length)watch.selected=added.at(-1)
  if(edit>=0&&added.length)resetEntry()
  else if(typed)$('symbols').value=rejected.join(', ')
  const notes=[]
  if(added.length)notes.push(edit>=0?'已替换为 '+added[0]:'已添加 '+added.length+' 项')
  if(duplicates)notes.push('重复 '+duplicates+' 项，已跳过')
  if(full)notes.push('同类自选合计最多 20 项')
  if(rejected.length)notes.push('未添加 '+rejected.join('、')+'，请检查代码或市场')
  if(!added.length&&edit>=0&&!rejected.length)$('symbols').value=raw[0]
  watchMessage(notes.join(' · '),!!rejected.length||(!added.length&&edit>=0))
  watchEntry()
  drawQuotes()
  if(added.length&&edit<0)$('quotes').scrollTop=$('quotes').scrollHeight
  if(typed)$('symbols').focus({preventScroll:true})
  return !rejected.length&&(edit<0||!!added.length)
}
async function addSymbols(){
  if(watch.busy)return false
  const raw=$('symbols').value.trim().split(/[\s,，;；、]+/).filter(Boolean)
  if(!raw.length||(watch.edit>=0&&raw.length!==1)){
    watchMessage('请输入'+(watch.edit>=0?'一个':'')+'代码',true)
    $('symbols').focus()
    return false
  }
  const draft=watch
  draft.busy=true
  watchEntry()
  try{
    const normalized=await api('symbols',{plugin:$('plugin').value,market:$('venue').value,symbols:raw})
    return draft===watch&&$('editor').open&&applySymbols(raw,normalized,true)
  }catch(e){
    if(draft===watch)watchMessage(e.message,true)
    return false
  }finally{
    draft.busy=false
    if(draft===watch)watchEntry()
  }
}
async function readyWatch(){
  if(watch.busy)return false
  if(($('symbols').value.trim()||watch.edit>=0)&&!await addSymbols()){
    $('symbols').focus()
    return false
  }
  if(watch.items.length)return true
  watchMessage('请至少添加一个代码',true)
  $('symbols').focus()
  return false
}
$('appendSymbol').onclick=addSymbols
$('symbols').onkeydown=e=>{
  if(e.key==='Enter'&&!e.isComposing){e.preventDefault();addSymbols()}
}
$('symbols').onpaste=e=>{
  const text=e.clipboardData.getData('text/plain')
  if(!/[\r\n\t]/.test(text))return
  e.preventDefault()
  const input=e.target
  input.setRangeText(text.trim().replace(/[\r\n\t]+/g,', '),input.selectionStart,input.selectionEnd,'end')
}
$('venue').onchange=()=>{watchMessage('');watchEntry()}
$('stopEdit').onclick=()=>{resetEntry();watchMessage('');drawQuotes()}
$('undoSymbol').onclick=()=>{
  const {key,index}=watch.removed
  if(!watch.items.includes(key)){
    if(occupied([...watch.items,key])>20){watchMessage('已达到 20 项上限',true);return}
    watch.items.splice(index,0,key)
  }
  $('undoSymbol').hidden=true
  watchMessage('已恢复 '+key)
  watchEntry()
  drawQuotes()
}

function changeItem(index,action){
  const {items}=watch
  if(watch.busy||watch.edit>=0)return
  const key=items[index]
  if(action==='修改'){
    if($('symbols').value.trim()){
      watchMessage('请先添加或清空正在输入的代码',true)
      $('symbols').focus()
      return
    }
    watch.selected=key
    watch.edit=index
    $('symbols').value=key
    $('venue').value='auto'
    $('undoSymbol').hidden=true
    watchMessage('')
    watchEntry()
    drawQuotes()
    $('symbols').focus()
    $('symbols').select()
    return
  }
  items.splice(index,1)
  let target=index
  if(action==='删除'){
    watch.removed={key,index}
    $('undoSymbol').hidden=false
    watchMessage('已移除 '+key)
  }else{
    watch.selected=key
    target+=action==='上移'?-1:1
    items.splice(target,0,key)
    watchMessage(key+' 已移至第 '+(target+1)+' 位')
  }
  watchEntry()
  drawQuotes()
  const row=$('quotes').children[Math.min(target,items.length-1)]
  if(row){
    const control=row.querySelector('[data-action="'+action+'"]:enabled')||row.querySelector('button:enabled')
    control?.focus({preventScroll:true})
    row.scrollIntoView({block:'nearest'})
  }else $('symbols').focus()
}
const modes={both:'两项',price:'价格',change:'涨跌幅'}
const pathsForAction={上移:'M5 12l7-7 7 7M12 5v15',下移:'M5 12l7 7 7-7M12 19V4',修改:'M4 20l5-1L21 7l-4-4L5 15zM14 6l4 4',删除:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7'}
function makeQuote(key,index){
  const row=node('li','quote','')
  const badge=watch.coins?'USD':{AU:'澳股',CN:'A 股',US:'美股'}[venueOf(key)]
  const pick=node('button','pickQuote','')
  pick.type='button'
  pick.setAttribute('aria-label','预览 '+key)
  const name=node('span','quoteName','')
  name.append(node('b','',key),node('small','',badge))
  pick.append(node('span','position',String(index+1).padStart(2,'0')),name,node('span','price',''),node('span','delta',''),node('span','modeText',''))
  pick.onclick=()=>{
    watch.selected=key
    drawQuotes()
    if(matchMedia('(max-width:850px)').matches)document.querySelector('.inspector').scrollIntoView({block:'nearest'})
  }
  const tools=node('div','quoteTools','')
  for(const [action,path] of Object.entries(pathsForAction)){
    const b=node('button','','')
    b.type='button'
    b.title=action+' '+key
    b.setAttribute('aria-label',b.title)
    b.dataset.action=action
    b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+path+'"/></svg>'
    b.onclick=()=>changeItem(index,action)
    tools.append(b)
  }
  row.append(pick,tools)
  return row
}
function drawQuotes(){
  $('colors').hidden=$('palette').value!=='custom'
  if(!isMarket($('plugin').value)||!watch)return
  const {items,coins}=watch
  if(!items.includes(watch.selected))watch.selected=items[0]
  const list=$('quotes')
  $('symbolCount').textContent=items.length+' 项 · 合计 '+occupied(items)+' / 20'
  const signature=JSON.stringify([coins,items])
  if(list.dataset.keys!==signature||!list.childElementCount){
    list.dataset.keys=signature
    list.replaceChildren(...items.map(makeQuote))
    if(!items.length)list.append(node('li','emptyWatch','输入代码或点选上方选项，开始安排轮播'))
  }
  items.forEach((key,i)=>{
    const row=list.children[i]
    const current=key===watch.selected
    row.classList.toggle('selected',current)
    row.querySelector('.pickQuote').setAttribute('aria-pressed',String(current))
    for(const b of row.querySelectorAll('.quoteTools button')){
      b.disabled=watch.edit>=0||(i===0&&b.dataset.action==='上移')||(i===items.length-1&&b.dataset.action==='下移')
    }
    const q=(coins?state.coinQuotes:state.quotes)?.[key]
    const fresh=q?.price&&q.until*1000>Date.now()
    const price=row.querySelector('.price')
    const delta=row.querySelector('.delta')
    price.textContent=fresh?q.price:q?.error?'暂无报价':q?'等待更新':'保存后获取'
    price.title=fresh?q.currency+' '+q.price:(q?.error||'保存后自动获取报价')
    price.classList.toggle('pending',!fresh)
    delta.className='delta'
    delta.textContent=fresh?q.change:'—'
    if(fresh)paintChange(delta,q,watch.styles[key]?.palette)
    row.querySelector('.modeText').textContent=modes[watch.modes[key]||'both']
  })
  updateInspector()
}
let sequenceID=0,previewTimer,previewKey
function stopPreview(){
  clearTimeout(previewTimer)
  previewKey=null
  sequenceID++
}
$('editor').addEventListener('close',stopPreview)
function paintFrame(pixels){
  const ctx=$('watchMatrix').getContext('2d')
  ctx.clearRect(0,0,640,160)
  pixels.forEach((v,i)=>{
    ctx.fillStyle=v?'rgb('+previewRGB(v).join(',')+')':'#243338'
    ctx.beginPath()
    ctx.arc((i%32)*20+10,Math.floor(i/32)*20+10,7.7,0,2*Math.PI)
    ctx.fill()
  })
}
async function updateInspector(){
  const key=watch.selected
  const mode=watch.modes[key]||'both'
  const style=watch.styles[key]||{}
  $('individual').hidden=!key
  $('selectedKey').textContent=key||'点阵预览'
  $('itemPrice').value=style.priceColor||'#ffffff'
  $('itemPalette').value=style.palette||''
  $('itemPrice').disabled=mode==='change'
  $('itemPalette').disabled=mode==='price'
  for(const b of $('fieldModes').children)b.setAttribute('aria-pressed',String(b.dataset.mode===mode))
  const q=(watch.coins?state.coinQuotes:state.quotes)?.[key]
  const options={plugin:$('plugin').value,symbol:key,mode,style,palette:$('palette').value,
    upColor:$('upColor').value,downColor:$('downColor').value,decimals:watch.coins&&$('coinDecimals').value!==''?Number($('coinDecimals').value):null}
  const signature=JSON.stringify([options,q?.updated,q?.error,q?.until*1000>Date.now()])
  if(signature===previewKey)return
  stopPreview()
  const id=sequenceID
  previewKey=signature
  paintFrame(Array(256).fill(0))
  $('quoteSource').textContent=key?'':'选择一行预览屏幕显示效果'
  $('previewKind').textContent=key?'正在生成…':''
  if(!key)return
  try{
    const data=await api('market-preview',options)
    if(id!==sequenceID)return
    $('previewKind').textContent=data.sample?'示例 · 非实时报价':'点阵预览'
    const stamp=n=>new Date(n*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})
    $('quoteSource').textContent=data.sample?(q?.error||(q?'等待有效报价，当前仅演示排版。':'保存后获取报价，当前仅演示排版。')):
      [q?.source||'行情',q?.currency,q?.asOf?'报价 '+stamp(q.asOf):'',q?.updated?'抓取 '+stamp(q.updated):'',
       !watch.coins&&q?.asOf&&Date.now()-q.asOf*1000>86400000?'非当日报价':''].filter(Boolean).join(' · ')
    const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches
    const holds=data.frames.filter(([,ms])=>ms>=800)
    const frames=reduce?holds:data.frames
    function show(i){
      if(id!==sequenceID)return
      const [pixels,ms]=frames[i]
      paintFrame(pixels)
      if(frames.length>1)previewTimer=setTimeout(()=>show((i+1)%frames.length),reduce?2200:ms)
    }
    show(Math.max(0,frames.findIndex(([,ms])=>ms>=800)))
  }catch(e){
    if(id===sequenceID){
      $('previewKind').textContent='预览不可用'
      $('quoteSource').textContent=e.message
    }
  }
}
$('fieldModes').onclick=e=>{
  if(!e.target.dataset.mode)return
  watch.modes[watch.selected]=e.target.dataset.mode
  drawQuotes()
}
$('resetStyle').onclick=()=>{
  delete watch.modes[watch.selected]
  delete watch.styles[watch.selected]
  drawQuotes()
}
for(const [id,property] of [['itemPrice','priceColor'],['itemPalette','palette']]){
  $(id).onchange=()=>{
    const key=watch.selected
    watch.styles[key]={...watch.styles[key],[property]:$(id).value}
    drawQuotes()
  }
}
for(const id of ['palette','upColor','downColor','coinDecimals'])$(id).onchange=drawQuotes
