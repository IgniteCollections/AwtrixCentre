'use strict'
let imports=[],batch=0
function clearImports(){
  batch++
  imports=[]
  $('iconImport').hidden=true
  $('pendingIcons').replaceChildren()
  $('storeIcons').disabled=true
  $('iconStatus').textContent=$('iconFiles').value=$('filterIcons').value=''
}
function filterIconGrid(){
  const grid=$('iconGrid'),q=$('filterIcons').value.trim().toLowerCase()
  for(const b of grid.children)b.hidden=!(b.title+' '+b.dataset.icon).toLowerCase().includes(q)
  $('removeIcon').hidden=!state.customNames?.[grid.dataset.selected]
}
$('filterIcons').oninput=filterIconGrid
$('openImport').onclick=()=>{$('iconImport').hidden=!$('iconImport').hidden}
async function sampleIcon(file){
  if(file.size>262144)throw Error('文件超过 256 KB')
  const header=new DataView(await file.slice(0,24).arrayBuffer())
  const gif=header.byteLength>=10&&header.getUint16(0)===0x4749&&header.getUint8(2)===70
  if(!gif&&(header.byteLength<24||header.getUint32(0)!==0x89504e47))throw Error('请选择 PNG 或 GIF')
  const w=gif?header.getUint16(6,true):header.getUint32(16)
  const h=gif?header.getUint16(8,true):header.getUint32(20)
  if(!w||!h||Math.max(w,h)>256)throw Error('尺寸需在 256 × 256 以内')
  const image=await createImageBitmap(file).catch(()=>{throw Error('无法解码图片')})
  const canvas=document.createElement('canvas')
  canvas.width=9
  canvas.height=8
  const ctx=canvas.getContext('2d'),scale=Math.min(9/w,8/h)
  const width=Math.max(1,Math.round(w*scale)),height=Math.max(1,Math.round(h*scale))
  ctx.imageSmoothingEnabled=false
  ctx.drawImage(image,(9-width)>>1,(8-height)>>1,width,height)
  image.close()
  const data=ctx.getImageData(0,0,9,8).data,pixels=[]
  for(let i=0;i<data.length;i+=4){
    const alpha=data[i+3]/255
    const v=(data[i]*alpha>>3)<<11|(data[i+1]*alpha>>2)<<5|(data[i+2]*alpha>>3)
    pixels.push(v)
    ctx.fillStyle='rgb('+previewRGB(v).join(',')+')'
    ctx.fillRect(i/4%9,Math.floor(i/36),1,1)
  }
  if(!pixels.some(v=>v>>11>=4||(v>>5&63)>=8||(v&31)>=4))throw Error('图案全空或过暗，请改用亮色图标')
  return {canvas,pixels,size:w+' × '+h+' → 9 × 8'+(gif?' · 首帧':'')}
}
async function review(files){
  const id=++batch
  imports=[]
  $('storeIcons').disabled=true
  $('pendingIcons').replaceChildren()
  $('iconStatus').textContent=files.length>32?'每次最多选择 32 张图片':''
  if(files.length>32)return
  for(const file of files){
    const row=node('div','iconReview','')
    $('pendingIcons').append(row)
    try{
      const {canvas,pixels,size}=await sampleIcon(file)
      if(id!==batch)return
      const name=document.createElement('input'),test=node('button','','试显')
      name.value=file.name.replace(/\.[^.]+$/,'').slice(0,32)
      name.maxLength=32
      name.setAttribute('aria-label','图标名称')
      test.type='button'
      const note=node('small','',size)
      test.onclick=async()=>{
        test.disabled=true
        try{await api('test-icon',{pixels});note.textContent='已发送到 AWTRIX 2'}
        catch(e){note.textContent=e.message}
        finally{test.disabled=false}
      }
      row.append(canvas,name,test,note)
      imports.push({name,pixels})
    }catch(e){row.textContent=file.name+' · '+e.message}
    if(id!==batch)return
  }
  $('storeIcons').disabled=!imports.length
}
$('iconFiles').onchange=e=>review(Array.from(e.target.files))
$('dropIcons').ondragover=e=>{e.preventDefault();$('dropIcons').classList.add('over')}
$('dropIcons').ondragleave=()=>$('dropIcons').classList.remove('over')
$('dropIcons').ondrop=e=>{
  e.preventDefault()
  $('dropIcons').classList.remove('over')
  review(Array.from(e.dataTransfer.files))
}
$('storeIcons').onclick=async()=>{
  const id=batch
  $('storeIcons').disabled=true
  try{
    const items=imports.map(({name,pixels})=>({name:name.value,pixels}))
    const {keys}=await api('import-icons',{items})
    await refresh()
    if(id!==batch)return
    clearImports()
    drawIcons(keys[0])
    batteryUI()
    $('iconGrid').querySelector('[aria-pressed=true]').scrollIntoView({block:'nearest'})
    $('iconStatus').textContent='已入库，相同图案自动合并。保存轮播项后应用所选图标。'
  }catch(e){if(id===batch){$('iconStatus').textContent=e.message;$('storeIcons').disabled=false}}
}
$('removeIcon').onclick=async()=>{
  const key=$('iconGrid').dataset.selected
  if(!confirm('从图标库移除「'+state.customNames[key]+'」？'))return
  try{
    await api('remove-icon',{key})
    await refresh()
    clearImports()
    drawIcons('auto')
    batteryUI()
  }catch(e){$('iconStatus').textContent=e.message}
}
