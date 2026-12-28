'use strict'
const symbols=new Map([
  ['stocks',[0,15,7,11,144,224,160,320,0]],
  ['ha-humidity',[16,16,40,68,130,130,146,68,56]],
  ['ha-temperature',[56,40,40,56,56,84,92,68,56]],
  ['ha-power',[12,28,56,112,254,28,56,48,32]],
  ['weather',[16,146,56,124,381,124,56,146,16]],
  ['ha-entity',[16,56,108,198,387,130,186,170,238]],
  ['btc-usd',[40,252,70,70,124,70,70,252,40]]
])
function iconFor(id){
  const icon=node('span','icon '+(symbols.has(id)?id:'community'),'')
  icon.setAttribute('aria-hidden','true')
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=9
  const ctx=canvas.getContext('2d')
  ctx.fillStyle=new Map([['ha-humidity','#168df5'],['ha-temperature','#f34440'],
    ['weather','#f6a500'],['btc-usd','#f78b00'],['ha-entity','#168df5']]).get(id)||'#10b736'
  const rows=symbols.get(id)||[0,56,40,238,130,238,40,56,0]
  rows.forEach((bits,y)=>{for(let x=0;x<9;x++)if(bits&(256>>x))ctx.fillRect(x,y,1,1)})
  icon.append(canvas)
  return icon
}
let marketData,filter=0,busy=false
function notice(text,bad=false){
  $('notice').textContent=text
  $('notice').className=bad?'bad':''
}
async function task(fn){
  if(busy)return
  busy=true
  try{await fn()}catch(e){notice(e.message,true)}finally{busy=false}
}
function sourceLabel(p){
  if(p.id==='stocks')return '美股 · 澳股 · A 股'
  return p.source.provider==='ha.state'?'Home Assistant':p.id==='btc-usd'?'BTC · ETH · SOL · 24h / USD':'HTTPS · '+p.source.binding
}
async function install(item,local=false){
  const label=sourceLabel(item)
  if(!confirm('安装「'+item.name+'」 v'+item.version+'？\n'+label+' · 每 '+item.refreshSeconds+' 秒刷新\n'
      +(local?'本地清单 · '+item.id+'\n':'')+(['stocks','btc-usd'].includes(item.id)?'自选代码将提交给行情服务商，报价可能延迟。':'模板：'+item.display.template)+'\n配置并保存后才会加入轮播。'))return
  await api('install',local?{manifest:item}:{id:item.id})
  filter=0
  await refresh()
  notice('已安装「'+item.name+'」，可随时点击配置。')
  edit(null,item.id)
}
async function uninstall(item){
  const linked=state.cards.filter(c=>c.plugin===item.id)
  const detail=linked.length?'同时移除 '+linked.length+' 个轮播项：'+linked.map(c=>c.name).join('、'):'没有关联轮播项。'
  if(!confirm('卸载「'+item.name+'」？\n'+detail+'\n已提交到屏幕的消息会播放完本次。'))return
  await api('uninstall',{id:item.id,instances:linked.map(c=>c.id)})
  await refresh()
  notice('已卸载「'+item.name+'」')
}
function drawMarket(){
  if(!state||!marketData)return
  const q=$('search').value.trim().toLowerCase()
  $('catalog').replaceChildren()
  Array.from(document.querySelectorAll('.tabs button')).forEach((b,i)=>b.setAttribute('aria-pressed',String(i===filter)))
  for(const p of Object.values({...marketData.available,...state.installed})){
    const installed=Object.hasOwn(state.installed,p.id)
    if((filter===1&&!installed)||(filter===2&&installed))continue
    if(![p.name,p.id,sourceLabel(p),p.source.binding].join(' ').toLowerCase().includes(q))continue
    const row=node('div','entry','')
    const details=node('div','details','')
    const linked=state.cards.filter(c=>c.plugin===p.id)
    const info=['v'+p.version,p.refreshSeconds+' 秒刷新']
    const intro={'ha-entity':'按房间选择设备，自动匹配图标与读数。',weather:'用像素天气图标和温度展示当前天气。',stocks:'跟踪美股、澳股和 A 股的价格与涨跌幅。','btc-usd':'轮播自选币种的美元价格与 24 小时涨跌幅。'}
    if(!Object.hasOwn(marketData.available,p.id))info.push('本地导入')
    if(linked.length)info.push(linked.length+' 项轮播')
    details.append(node('h2','',p.name),node('small','',info.join(' · ')))
    const description=node('p','description',intro[p.id]||sourceLabel(p)+' · '+p.display.template)
    const actions=node('div','actions','')
    const action=(label,cls,fn)=>{
      const b=node('button',cls,label)
      b.disabled=offline
      b.onclick=()=>task(fn)
      actions.append(b)
    }
    if(installed){
      const version=marketData.upgrades?.[p.id]
      if(version){
        action('升级至 '+version,'dark',async()=>{
          await api('upgrade',{id:p.id,version})
          await refresh()
          await loadMarket()
          notice(p.name+' 已升级至 '+version+'，原有轮播配置已保留。')
        })
      }
      action('配置','',()=>edit(linked[0],p.id))
      if(linked.length)action('新增','',()=>edit(null,p.id))
      action('卸载','uninstall',()=>uninstall(p))
    }else{
      action('安装','dark',()=>install(p))
    }
    row.append(iconFor(p.id),details,description,actions)
    $('catalog').append(row)
  }
  if(!$('catalog').childElementCount)$('catalog').append(node('div','entry','没有匹配的插件'))
}
async function loadMarket(){
  marketData=await api('market')
  const count=Object.keys(marketData.upgrades).length
  $('pluginCheck').textContent=checkSummary('plugins')+' · '+count+' 个插件可升级'
  $('pluginCheck').title='仅升级兼容清单，保留原有配置。内置适配器随应用发布。'
  drawMarket()
}
function checkSummary(kind){
  const check=state?.distribution?.checks[kind]
  if(!check)return '本地目录 · 尚未检查'
  const when=new Date(check.time*1000).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})
  return (check.ok?'上次检查 ':'检查失败，沿用缓存 · ')+when
}
window.addEventListener('distributionchange',()=>{
  if(location.hash==='#market'&&!busy)task(loadMarket)
  packStatus()
})
function route(){
  const key=location.hash.slice(1)
  const page=['market','icons','logs','settings'].includes(key)?key:'dashboard'
  for(const item of document.querySelectorAll('main'))item.hidden=item.id!==page
  for(const link of document.querySelectorAll('nav a')){
    if(link.hash==='#'+page)link.setAttribute('aria-current','page')
    else link.removeAttribute('aria-current')
  }
  document.title='AwtrixCentre · '+$(page).querySelector('h1').textContent
  if(page==='icons'){packStatus();openLibrary()}
  if(page==='market')task(loadMarket)
  if(page==='logs')loadLogs()
  window.scrollTo(0,0)
}
window.addEventListener('hashchange',route)
window.addEventListener('registrychange',drawMarket)
$('search').oninput=drawMarket
document.querySelectorAll('.tabs button').forEach((b,i)=>b.onclick=()=>{filter=i;drawMarket()})
$('reload').onclick=()=>task(async()=>{
  notice('正在读取 GitHub 目录…')
  try{await api('refresh')}finally{await refresh();await loadMarket()}
  notice('目录已刷新，已安装的版本保持不变。')
})
$('import').onclick=()=>$('file').click()
$('file').onchange=()=>task(async()=>{
  const file=$('file').files[0]
  $('file').value=''
  if(!file)return
  if(file.size>16384)throw Error('清单不能超过 16 KiB')
  let p
  try{p=JSON.parse(await file.text())}catch{throw Error('请导入有效的 JSON 清单')}
  await api('inspect',{manifest:p})
  $('search').value=''
  await install(p,true)
})
route()
