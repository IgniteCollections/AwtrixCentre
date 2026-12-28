'use strict'
;(()=>{
  const theme=$('theme')
  try{theme.value=localStorage.getItem('appearance')||'auto'}catch{}
  function appearance(){
    document.documentElement.dataset.theme=theme.value
  }
  theme.onchange=()=>{
    appearance()
    try{localStorage.setItem('appearance',theme.value)}catch{}
  }
  appearance()

  const names=`登录 退出 重做 撤销 居中 左对齐 右对齐 光圈
下箭头 圆形下箭头 圆形左箭头 圆形右箭头 圆形上箭头 左箭头 右箭头 粗下箭头 粗左箭头 粗右箭头 粗上箭头 上箭头
音频频谱 音频 勋章 禁止 柱状图 篮子 电池空 电池满 烧杯 铃铛 蓝牙 粗体 闪电 图书 书签 箱子 公文包 英镑 浏览器 画笔 虫子 扩音器 计算器 日历 相机
下三角 左三角 右三角 上三角 购物车 聊天 对勾 下折线 左折线 右折线 上折线 圆形对勾 圆形叉 剪贴板 时钟 云下载 云上传 云朵 多云 代码 齿轮
向下折叠 向左折叠 向右折叠 向上折叠 命令 评论 指南针 对比度 文稿 信用卡 裁剪 仪表盘 数据下载 数据上传 删除 旋钮 文档 美元
左双引号 右双引号 左引号 右引号 水滴 弹出 电梯 省略号 未读邮件 已读邮件 欧元 摘录 向下展开 向左展开 向右展开 向上展开 外链 眼睛 取色 文件 火焰 旗帜 闪光 文件夹 分支 全屏 退出全屏 地球 折线图 四列网格 三列网格 两列网格 硬盘 标题 耳机 心形 房屋 图片 收件箱 无限 信息 斜体 居中排版 靠左排版 靠右排版 钥匙 笔记本电脑 图层 灯泡 断开链接 链接 图文列表 列表 定位 上锁 解锁 循环 方形循环 重复 放大镜 地图标记 地图
暂停 播放 录制 上一曲 下一曲 快退 快进 停止 医疗 菜单 麦克风 减号 显示器 月亮 移动 音符 回形针 铅笔 人群 人物 手机 饼图 图钉 圆形播放 加号 电源 打印机 项目 脉搏 拼图 问号 下雨 随机 刷新 缩放 改变高度 改变宽度 订阅源 订阅 脚本 分享框 分享 盾牌 信号 路标 升序 降序 电子表格 星星 太阳 平板 标签 多标签 靶心 任务 终端 文本 点踩 点赞 计时器 传输 垃圾桶 下划线 底部对齐 中间对齐 顶部对齐 视频 高音量 低音量 静音 警告 无线网络 扳手 叉号 日元 放大 缩小`.split(/\s+/)
  const tags=[
    ['设备',/battery|bluetooth|bolt|calculator|camera|dashboard|dial|hard-drive|laptop|lightbulb|lock-|monitor|phone|power|print|signal|tablet|wifi|wrench|cog|terminal/,'智能家居 硬件'],
    ['天气',/cloud|sun|moon|rain|droplet|fire|flash/,'气象 环境 水 湿度'],
    ['生活',/home|person|people|heart|pulse|key|cart|calendar|clock|timer|medical|basket|bell|book|location|map|compass|elevator|shield/,'家庭 日常'],
    ['影音',/audio|media|video|volume|headphones|microphone|musical|play|image|bullhorn/,'音乐 声音'],
    ['数据',/chart|graph|dollar|yen|euro|pound|grid|transfer|spreadsheet|credit/,'价格 股票 行情 财务'],
    ['方向',/arrow|caret|chevron|collapse|expand|loop|resize|move/,'箭头']
  ]
  const colors=['#42dbff','#ffbf40','#55ef90','#ff646a','#be98ff','#ffffff']
  const aliases={wifi:'wi-fi 网络 路由器',home:'家 住宅',lightbulb:'照明 电灯',bolt:'电力 用电 功率 充电',camera:'摄像头 监控',bell:'通知 提醒',battery:'电量 储能',sun:'晴天 光伏 太阳能',monitor:'屏幕 电脑',power:'开关'}
  let entries=[],savedItems=[],selected,busy=false,loading=false,known=new Map(),lastIcons
  function raster(path){
    const c=document.createElement('canvas')
    c.width=c.height=8
    const ctx=c.getContext('2d')
    const [x,y]=path.getAttribute('transform')?.match(/\d+/g)?.map(Number)||[]
    ctx.translate(x||0,y||0)
    ctx.fill(new Path2D(path.getAttribute('d')))
    const data=ctx.getImageData(0,0,8,8).data
    return Array.from({length:72},(_,i)=>i%9===8?0:data[4*(i-Math.floor(i/9))+3])
  }
  function paint(mask,color){
    const n=parseInt(color.slice(1),16)
    return mask.map(a=>{
      const k=a/255
      return ((n>>16)*k>>3)<<11|((n>>8&255)*k>>2)<<5|((n&255)*k>>3)
    })
  }
  function pixelsOn(canvas,pixels,width){
    const ctx=canvas.getContext('2d'),step=canvas.width/width
    pixels.forEach((p,i)=>{
      ctx.fillStyle=p?'rgb('+previewRGB(p).join(',')+')':'#202930'
      ctx.beginPath()
      ctx.arc((i%width+.5)*step,(Math.floor(i/width)+.5)*step,step*.41,0,Math.PI*2)
      ctx.fill()
    })
  }
  function proof(){
    const frame=Array(256).fill(0)
    selected?.pixels.forEach((v,i)=>frame[Math.floor(i/9)*32+i%9]=v)
    if(selected)['7557557','7557557','5512245'].forEach((rows,n)=>{
      for(let y=0;y<7;y++)for(let x=0;x<3;x++)if(Number(rows[y])&(4>>x))frame[y*32+21+4*n+x]=65535
    })
    pixelsOn($('proofScreen'),frame,32)
    $('artName').textContent=selected?.name||'点阵预览'
    $('artMeta').textContent=selected?selected.id+(selected.stored?' · 9 × 8':' · 8 × 8')+' · RGB565':'换个关键词试试'
    $('artColor').parentElement.hidden=$('swatches').hidden=!!selected?.stored
    $('artColor').value=selected?.color||colors[0]
    const saved=selected&&known.has(selected.pixels.join())
    $('keepArt').textContent=saved?($('artDialog').open?'使用此图标':'已导入'):'一键导入'
    $('keepArt').disabled=!selected||busy||offline||!state||(saved&&!$('artDialog').open)
    $('tryArt').disabled=!selected||busy||offline||!state
    $('artColor').disabled=!selected||busy
    for(const b of $('swatches').children){
      b.disabled=!selected||busy
      b.setAttribute('aria-pressed',String(b.value===selected?.color))
    }
    $('artHint').textContent=offline?'离线预览模式下无法试显和导入。':'试显会在 AWTRIX 2 上显示图标和示例读数 88%，约 5 秒。'
  }
  function choose(item){
    if(busy)return
    selected=item
    $('artStatus').textContent=''
    for(const b of $('gallery').children)b.setAttribute('aria-pressed',String(b===item?.button))
    proof()
  }
  function render(){
    if(!entries.length)return
    const q=$('iconQuery').value.trim().toLowerCase().split(/\s+/)
    const group=$('family').value
    const stored=group==='已导入'
    $('setTitle').textContent=stored?'已导入':state?.distribution?.installed==='1.0.0'?'Open Iconic':'共享图标'
    const items=stored?savedItems:entries
    const hits=items.filter(e=>q.every(word=>e.keywords.includes(word))&&(stored||!group||e.group===group))
    $('matches').textContent=hits.length+' / '+items.length
    $('inventory').textContent='已入库 '+known.size+' / 128'
    $('gallery').replaceChildren(...hits.map(e=>e.button))
    if(!hits.length){
      const reset=node('button','clearQuery','没有匹配图标，清除筛选')
      reset.onclick=()=>{$('iconQuery').value=$('family').value='';render()}
      $('gallery').append(reset)
    }
    choose(hits.includes(selected)?selected:hits[0])
  }
  function update(){
    if(!entries.length||busy)return
    const ids=Object.keys(state?.customNames||{})
    if(lastIcons!==ids.join()){
      lastIcons=ids.join()
      known=new Map(ids.map(k=>[state.icons[k].join(),k]))
      savedItems=ids.map(k=>{
        const name=state.customNames[k],pixels=state.icons[k]
        const source=entries.find(e=>e.name===name)
        return tile({name,id:source?.id||'本地',keywords:(source?.keywords||name).toLowerCase(),pixels,stored:true})
      })
      render()
    }else proof()
  }
  function tile(item){
    const button=node('button','tile',''),canvas=document.createElement('canvas')
    canvas.width=90;canvas.height=80
    pixelsOn(canvas,item.pixels,9)
    button.append(canvas,node('span','',item.name))
    button.title=item.id
    button.onclick=()=>choose(item)
    return Object.assign(item,{button,canvas})
  }
  function tint(color){
    if(!selected)return
    const pixels=paint(selected.mask,color)
    if(!pixels.some(v=>(v>>11)>=4||(v>>5&63)>=8||(v&31)>=4)){
      $('artStatus').textContent='此颜色在点阵上过暗，已保留原颜色。'
      $('artColor').value=selected.color
      return
    }
    Object.assign(selected,{pixels,color})
    pixelsOn(selected.canvas,pixels,9)
    choose(selected)
  }
  $('artColor').onchange=e=>tint(e.target.value)
  colors.forEach((color,i)=>{
    const b=node('button','','')
    b.value=color
    b.setAttribute('aria-label',['天蓝','琥珀','薄荷','珊瑚','淡紫','白色'][i])
    b.style.backgroundColor=color
    b.onclick=()=>tint(color)
    $('swatches').append(b)
  })
  $('iconQuery').oninput=$('family').onchange=render
  window.addEventListener('iconsupdated',update)
  // Share one local sprite. The assistant only rasterizes the recommended path.
  let atlasPromise
  window.prepareArtwork=()=>{
    if(!atlasPromise)atlasPromise=loadAtlas().catch(error=>{atlasPromise=null;throw error})
    return atlasPromise
  }
  async function loadAtlas(){
    const {pack}=await api('artwork')
    if(pack){
      const lookup=new Map(),atlas=new Map()
      for(const {id,name,color,keywords,group,mask:hex} of pack.icons){
        lookup.set(id,id)
        lookup.set(name,id)
        let art
        atlas.set(id,()=>{
          if(!art){
            const mask=hex.match(/../g).map(x=>parseInt(x,16))
            art={id,name,color,keywords:(name+' '+id+' '+keywords).toLowerCase(),group,mask,pixels:paint(mask,color)}
          }
          return art
        })
      }
      return {atlas,lookup}
    }
    const res=await fetch('/open-iconic.svg')
    if(!res.ok)throw Error()
    const paths=new DOMParser().parseFromString(await res.text(),'image/svg+xml').querySelectorAll('defs > path')
    if(paths.length!==names.length)throw Error()
    const lookup=new Map()
    const atlas=new Map(Array.from(paths,(path,i)=>{
      const id=path.id,name=names[i]
      lookup.set(id,id)
      lookup.set(name,id)
      let art
      return [id,()=>{
        if(art)return art
        const mask=raster(path)
        const [group,,extra]=tags.find(([,rx])=>rx.test(id))||['其他',null,'']
        const color=colors[Math.max(0,tags.findIndex(([g])=>g===group))]
        const pixels=paint(mask,color)
        const keywords=[name,id,group,extra,aliases[id.split('-')[0]]].join(' ')
        art={name,id,keywords,pixels,color,mask,group}
        return art
      }]
    }))
    return {atlas,lookup}
  }
  window.openLibrary=async()=>{
    if(loading)return
    if(entries.length){render();return}
    loading=true
    $('matches').textContent='正在读取图库…'
    proof()
    try{
      const {atlas}=await prepareArtwork()
      entries=Array.from(atlas.values(),get=>tile({...get()}))
      const lead=['home','battery-full','wifi','lightbulb','sun','heart','bell','bolt','moon','cloud','clock','droplet','camera-slr','lock-locked','fire','rain','headphones','monitor','power-standby','pulse','graph','signal','star','musical-note']
      const rank=e=>lead.includes(e.id)?lead.indexOf(e.id):lead.length
      entries.sort((a,b)=>rank(a)-rank(b))
      update()
    }catch{
      $('matches').textContent='图库读取失败'
      const retry=node('button','','重新加载')
      retry.onclick=openLibrary
      $('gallery').replaceChildren(retry)
    }finally{loading=false}
  }
  $('browseArt').onclick=()=>{
    $('artDialog').append($('library'))
    $('artDialog').showModal()
    openLibrary()
    $('iconQuery').focus()
  }
  $('dismissArt').onclick=()=>$('artDialog').close()
  $('artDialog').onclose=()=>$('libraryMount').append($('library'))
  async function run(save){
    if(!selected||busy||offline)return
    const {name,pixels}=selected
    const fromEditor=$('artDialog').open
    busy=true
    $('gallery').inert=$('iconQuery').disabled=$('family').disabled=true
    proof()
    let message=''
    $('artStatus').textContent=save?'正在导入…':'正在检查屏幕并发送…'
    try{
      if(!save){
        await api('test-icon',{pixels})
        message='已发送「'+name+'」到 AWTRIX 2。'
      }else{
        const key=known.get(pixels.join())||(await api('import-icons',{items:[{name,pixels}]})).keys[0]
        await refresh()
        message='「'+name+'」已入库，可在 HomeAssistant助手中选择。'
        if(fromEditor&&$('artDialog').open){
          $('artDialog').close()
          clearImports()
          drawIcons(key)
          batteryUI()
          $('iconGrid').querySelector('[aria-pressed=true]').scrollIntoView({block:'nearest'})
          $('iconStatus').textContent='已选择「'+name+'」，保存轮播项后生效。'
        }
      }
    }catch(e){message=e.message}
    finally{
      busy=false
      $('gallery').inert=$('iconQuery').disabled=$('family').disabled=false
      update()
      $('artStatus').textContent=message
    }
  }
  $('keepArt').onclick=()=>run(true)
  $('tryArt').onclick=()=>run(false)
})()


function packStatus(){
  const info=state?.distribution
  if(!info)return
  $('packCheck').textContent='图标包 v'+info.installed+' · '+checkSummary('icons')
  $('upgradePack').hidden=!info.upgrade
  $('upgradePack').textContent='升级至 '+info.latest
  $('checkPack').disabled=$('upgradePack').disabled=offline
}
async function changePack(upgrade){
  if(offline||!state)return
  $('checkPack').disabled=$('upgradePack').disabled=true
  $('packNote').textContent=upgrade?'正在应用图标包…':'正在检查共享图标目录…'
  try{
    if(upgrade){
      await api('upgrade-icons',{version:state.distribution.latest})
      location.reload()
      return
    }
    await api('refresh-icons')
    await refresh()
    $('packNote').textContent=state.distribution.upgrade?'新版本可用，升级会保留已导入的图标及所有轮播设置。':'图标包已是最新版本。'
  }catch(e){
    $('packNote').textContent=e.message
  }finally{packStatus()}
}
$('checkPack').onclick=()=>changePack(false)
$('upgradePack').onclick=()=>changePack(true)
