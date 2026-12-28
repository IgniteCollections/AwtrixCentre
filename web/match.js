'use strict'
// Built-in icons (prefixed with @) cover devices without a legible 8x8 equivalent.
const readingIcons=new Map(Object.entries({
  temperature:'@temperature',humidity:'droplet',moisture:'droplet',water:'droplet',
  battery:'battery-full',battery_level:'battery-full',battery_charging:'battery-full',
  current_temperature:'@temperature',current_humidity:'droplet',target_humidity:'droplet',
  target_temp_high:'@temperature',target_temp_low:'@temperature',
  signal_strength:'signal',illuminance:'sun',brightness:'lightbulb',volume_level:'volume-high',
  timestamp:'clock',duration:'timer',date:'calendar',precipitation:'rain',precipitation_intensity:'rain',
  current:'bolt',voltage:'bolt',energy:'bolt',power:'bolt',apparent_power:'bolt',
  pressure:'dial',atmospheric_pressure:'dial',speed:'dashboard',wind_speed:'@fan',
  occupancy:'people',presence:'person',motion:'@motion',opening:'@door',door:'@door',
  garage_door:'@door',window:'@door',smoke:'fire',heat:'fire',cold:'@snow',gas:'warning',
  carbon_monoxide:'warning',safety:'shield',problem:'warning',tamper:'warning',
  connectivity:'wifi',sound:'audio',volume:'beaker',data_size:'hard-drive',data_rate:'transfer',
  monetary:'dollar',frequency:'audio-spectrum',outlet:'@plug',plug:'@plug',lock:'lock-locked',
  tv:'monitor',speaker:'volume-high',receiver:'audio',light:'lightbulb',running:'media-play'
}))
const domainIcons=new Map(Object.entries({
  light:'lightbulb',lock:'lock-locked',camera:'camera-slr',fan:'@fan',cover:'@door',
  climate:'@temperature',water_heater:'@temperature',humidifier:'droplet',sun:'sun',
  alarm_control_panel:'shield',person:'person',calendar:'calendar',timer:'timer',
  update:'cloud-download',remote:'dial',siren:'bullhorn',valve:'droplet',weather:'cloudy',
  media_player:'media-play',switch:'power-standby',input_boolean:'power-standby'
}))
const iconWords=[
  [/温度|室温|气温|温控|\b(temp|temperature|thermometer)\b/,'@temperature'],
  [/湿度|湿气|漏水|水浸|\b(humidity|moisture|leak)\b/,'droplet'],
  [/电池|电量|储能|\b(battery|soc)\b/,'battery-full'],
  [/信号|\b(rssi|signal|linkquality)\b/,'signal'],
  [/门铃|\b(doorbell|bell)\b/,'bell'],
  [/门锁|\block\b/,'lock-locked'],
  [/门磁|车库门|窗户|\b(door|window|garage)\b/,'@door'],
  [/烟雾|火焰|火警|\b(smoke|fire)\b/,'fire'],
  [/光伏|太阳能|\b(solar|photovoltaic|pv)\b/,'sun'],
  [/功率|用电|电压|电流|\b(wattage|voltage|energy|power)\b/,'bolt'],
  [/洗衣机|\b(washer|washing machine)\b/,'@washer'],
  [/冰箱|制冷|空调|\b(fridge|freezer|refrigerator)\b/,'@snow'],
  [/插座|\b(plug|socket|outlet)\b/,'@plug'],
  [/摄像|监控|\b(camera|cctv|webcam)\b/,'camera-slr'],
  [/路由|无线|网络|\b(wi ?fi|router|wlan|network)\b/,'wifi'],
  [/打印机|\bprinter\b/,'print'],
  [/笔记本|\b(laptop|macbook)\b/,'laptop'],
  [/平板|\b(ipad|tablet)\b/,'tablet'],
  [/手机|\b(phone|iphone|android|cellphone)\b/,'phone'],
  [/电视|显示器|电脑|\b(tv|television|monitor|desktop|pc)\b/,'monitor'],
  [/硬盘|存储|磁盘|\b(disk|ssd|hdd|nas|storage)\b/,'hard-drive'],
  [/服务器|\bserver\b/,'@server'],
  [/音箱|音响|扬声器|\b(speaker|audio|homepod)\b/,'volume-high'],
  [/风扇|风机|\bfan\b/,'@fan'],
  [/灯|照明|\b(light|lamp|bulb|lightbulb)\b/,'lightbulb'],
  [/人体|移动侦测|\b(motion|pir)\b/,'@motion'],
  [/降雨|雨量|\brain\b/,'rain'],
  [/汽车|车辆|充电桩|\b(car|vehicle|tesla)\b/,'@car'],
  [/植物|花盆|\bplant\b/,'@plant'],
  [/蓝牙|\bbluetooth\b/,'bluetooth'],
  [/心率|脉搏|\b(pulse|heart rate)\b/,'pulse'],
  [/时间|时钟|\b(clock|time)\b/,'clock']
]
function matchIcon(id,path,hints,row,fallback,lookup){
  const [domain,slug]=id.split('.')
  const field=path.slice(1)
  const match=(key,reason)=>({key,reason})
  if(field&&readingIcons.has(field))return match(readingIcons.get(field),'显示字段')
  if(!field&&readingIcons.has(hints.kind))return match(readingIcons.get(hints.kind),'实体类型')
  const typed=domainIcons.get(domain)
  if(typed&&!['media_player','switch','input_boolean'].includes(domain))return match(typed,'设备类型')
  if(!field&&['temperature','humidity','battery','door','motion'].includes(fallback))
    return match(readingIcons.get(fallback),'读数')
  for(const [text,reason] of [[field,'显示字段'],[hints.mdi,'HA 图标'],[hints.name,'实体名称'],
    [row?.name,'实体名称'],[row?.label,'设备名称'],[slug,'实体 ID']]){
    if(!text)continue
    const normalized=String(text).toLowerCase().replace(/[_:-]+/g,' ')
    const exact=lookup?.get(normalized.trim().replace(/^mdi /,'').replace(/ +/g,'-'))
    if(exact)return match(exact,reason)
    const hit=iconWords.find(([pattern])=>pattern.test(normalized))
    if(hit)return match(hit[1],reason)
  }
  return match(typed||'@'+fallback,typed?'设备类型':'默认')
}
