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
function resetWatch(symbols){
  const coins=$('plugin').value==='btc-usd'
  watch={items:[...(symbols||[coins?'BTC':'AAPL'])],coins,edit:-1,busy:false}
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
function makeQuote(key,index){
  const row=node('li','quote','')
  const badge=watch.coins?'USD':{AU:'澳股',CN:'A 股',US:'美股'}[venueOf(key)]
  const name=node('div','quoteName','')
  name.append(node('b','',key),node('span','venueTag',badge))
  const tools=node('div','quoteTools','')
  for(const [action,label] of [['上移','↑'],['下移','↓'],['修改','修改'],['删除','×']]){
    const b=node('button','',label)
    b.type='button'
    b.title=action+' '+key
    b.setAttribute('aria-label',b.title)
    b.dataset.action=action
    b.onclick=()=>changeItem(index,action)
    tools.append(b)
  }
  row.append(node('span','position',String(index+1).padStart(2,'0')),name,tools,node('div','quoteValue',''))
  return row
}
function drawQuotes(){
  $('colors').hidden=$('palette').value!=='custom'
  if(!isMarket($('plugin').value)||!watch)return
  const {items,coins}=watch
  const list=$('quotes')
  $('symbolCount').textContent=items.length+' 项 · 合计 '+occupied(items)+' / 20'
  const signature=JSON.stringify([coins,items])
  if(list.dataset.keys!==signature||!list.childElementCount){
    list.dataset.keys=signature
    list.replaceChildren(...items.map(makeQuote))
    if(!items.length)list.append(node('li','emptyWatch','还没有代码，输入或点选上方选项添加'))
  }
  items.forEach((key,i)=>{
    const row=list.children[i]
    row.classList.toggle('editing',watch.edit===i)
    for(const b of row.querySelectorAll('button')){
      b.disabled=watch.edit>=0||(i===0&&b.dataset.action==='上移')||(i===items.length-1&&b.dataset.action==='下移')
    }
    const body=row.querySelector('.quoteValue')
    body.replaceChildren()
    const q=(coins?state.coinQuotes:state.quotes)?.[key]
    if(q?.price&&q.until*1000>Date.now()){
      const delta=node('b','',q.change)
      paintChange(delta,q)
      const stamp=new Date(q.updated*1000).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'})
      const time=new Date(q.asOf*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})
      const stale=!coins&&Date.now()-q.asOf*1000>86400000
      body.append(node('span','',q.currency+' '+q.price),delta,
        node('small','',(q.source||'行情')+(coins?' · 24h':'')+(q.asOf?' · 报价 '+time:'')+' · 抓取 '+stamp+(stale?' · 非当日报价':'')))
    }else body.append(node('small','',q?.error||'保存后获取报价'))
  })
}
for(const id of ['palette','upColor','downColor'])$(id).oninput=drawQuotes
