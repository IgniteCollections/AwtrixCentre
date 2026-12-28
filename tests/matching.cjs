const assert=require('node:assert/strict')
const fs=require('node:fs')
const match=require('node:vm').runInNewContext(fs.readFileSync('web/match.js','utf8')+';matchIcon')
const sprite=fs.readFileSync('web/open-iconic.svg','utf8')
for(const [id,path,hints,row,expected] of [
  ['sensor.x','',{}, {label:'客厅路由器'},'wifi'],
  ['sensor.x','',{name:'NAS Disk'}, {},'hard-drive'],
  ['sensor.x','',{mdi:'mdi:printer'}, {},'print'],
  ['sensor.x','',{kind:'temperature',name:'路由器'}, {},'@temperature'],
  ['sensor.x','',{kind:'signal_strength'}, {label:'卧室音箱'},'signal'],
  ['sensor.x','/battery_level',{kind:'temperature'}, {},'battery-full'],
  ['sensor.front_doorbell','',{}, {},'bell'],
  ['light.kitchen','',{}, {},'lightbulb'],
  ['media_player.a','',{name:'客厅电视'}, {},'monitor'],
  ['sensor.x','',{}, {},'@home'],
  ['sensor.carpet','',{}, {},'@home'],
  ['sensor.x','',{name:'客厅洗衣机'}, {},'@washer']
]){
 const actual=match(id,path,hints,row,'home').key
 assert.equal(actual,expected)
 if(!actual.startsWith('@'))assert(sprite.includes('id="'+actual+'"'))
}
console.log('12 automatic matching cases passed')
const lookup=new Map([['compass','compass'],['指南针','compass']])
assert.equal(match('sensor.x','',{mdi:'mdi:compass'},{},'home',lookup).key,'compass')
assert.equal(match('sensor.x','',{},{label:'指南针'},'home',lookup).key,'compass')
