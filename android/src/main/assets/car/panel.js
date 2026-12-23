'use strict'
const $=id=>document.getElementById(id)
const key='lynk10-120.v1.'
const black='#15171b'
let car, color=localStorage.getItem(key+'paint')||black
try { car=showroom($('stage')) }
catch {
  $('stage').hidden=true
  $('hint').hidden=false
  $('reset').hidden=true
  $('hint').textContent='当前设备无法显示 3D，仍可保存车漆颜色'
}
function preview(value){
  color=value
  car?.color(value)
  document.querySelectorAll('i').forEach(el=>el.style.background=value)
  $('hex').value=value.toUpperCase()
  $('save').disabled=false
  for(const button of $('palette').children)
    button.setAttribute('aria-pressed',String(button.dataset.hex===value.toLowerCase()))
  sliders.forEach((slider,i)=>slider.value=parseInt(value.slice(i*2+1,i*2+3),16))
}
const sliders=['红','绿','蓝'].map(name=>{
  const label=document.createElement('label'), input=document.createElement('input')
  input.type='range'
  input.max=255
  input.oninput=()=>preview('#'+sliders.map(s=>Number(s.value).toString(16).padStart(2,'0')).join(''))
  label.append(name,input)
  $('channels').append(label)
  return input
})
for(const [name,value] of Object.entries({黑:black,白:'#efefef',银:'#89929f',蓝:'#285588',紫:'#775c94',红:'#aa273d'})){
  const b=document.createElement('button')
  b.setAttribute('aria-label',name+'色')
  b.dataset.hex=value
  b.style.background=value
  b.onclick=()=>preview(value)
  $('palette').append(b)
}
function saved(){return localStorage.getItem(key+'paint')||black}
preview(saved())
function togglePaint(open){
  $('editor').hidden=!open
  document.querySelector('main').hidden=open
  $('editPaint').setAttribute('aria-expanded',String(open))
  window.scrollTo(0,0)
}
$('editPaint').onclick=()=>{if($('editor').hidden)togglePaint(true);else $('cancel').click()}
$('reset').onclick=()=>car.reset()
$('black').onclick=()=>preview(black)
$('hex').oninput=e=>{
  const v=e.target.value
  if(/^#[\da-f]{6}$/i.test(v))preview(v)
  else $('save').disabled=true
}
$('cancel').onclick=()=>{preview(saved());togglePaint(false)}
$('save').onclick=()=>{localStorage.setItem(key+'paint',color);togglePaint(false)}

const energy=['剩余油量','动力电池','剩余续航','总里程']
const tires=['左前','右前','左后','右后']
const tripFields=['行驶距离 (km)','时长 (分钟)','用油 (L)','用电 (kWh)']
const read=name=>JSON.parse(localStorage.getItem(key+name)||'null')
function write(name,data){
  localStorage.setItem(key+name,JSON.stringify(data))
  render()
}
let live=null
const alternateEnergy=[false,false]
const times=new Map()
const defaultName=document.querySelector('h1').innerHTML
function selectCar(){
  live=null
  $('sync').href='/action/'+$('cars').value
  alternateEnergy.fill(false)
  render()
}
$('cars').onchange=selectCar
function vehicleReply(result){
  const busy=!!result.busy
  $('reload').toggleAttribute('inert',busy)
  $('cars').disabled=busy
  $('sync').toggleAttribute('inert',busy)
  $('feedback').hidden=!result.error&&!busy
  $('connect').hidden=!result.error
  $('notice').textContent=result.error||'正在更新车况…'
  if(busy)return
  if(result.reset||result.cars){
    live=null
    times.clear()
    $('cars').replaceChildren(...(result.cars||[]).map(car=>new Option(car.name,car.id)))
    $('fleet').hidden=$('cars').length<2
    if(result.cars){selectCar();return}
  }else if(result.error){
    if(live)live.stale=true
  }else if(result.id===$('cars').value){
    if(times.has(result.id)&&(!result.reported||result.reported<times.get(result.id))){
      live.stale=true
    }else{
      live=result
      if(result.reported)times.set(result.id,result.reported)
    }
  }else return
  render()
}
function reportTime(ms){
  return ms>=1e12 && ms<=Date.now()+300000 ? new Date(ms).toLocaleString('zh-CN') : '时间未知'
}
function showReadings(section,container,items){
  const rows=items.filter(([,value])=>value!=null).map(([label,value,unit=''])=>{
    const row=document.createElement('div')
    row.className='row'
    const name=document.createElement('span')
    name.textContent=label
    row.append(name,String(value)+unit)
    return row
  })
  $(section).hidden=!rows.length
  $(container).replaceChildren(...rows)
}
const items=[
    ['doors','门锁','M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3 M12 14v3'],
    ['pressure','胎压','M6 4C2 9 2 17 6 19h12c4-2 4-10 0-15 M12 7v6m0 3v.2 M7 19v2m5-2v2m5-2v2'],
    ['details','座舱','M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3'],
    ['operation','行驶','M3 18a10 10 0 1 1 18 0Z M12 15l5-6 M6 12h1 M12 6v1'],
    ['messages','消息','M4 17h16l-2-3V9a6 6 0 0 0-12 0v5z M10 20q2 2 4 0']
    ,['energy','油电','M14 2 4 14h7l-1 8 10-13h-7z']
]
function mode(control){
  $('controlTab').setAttribute('aria-pressed',String(control))
  $('statusTab').setAttribute('aria-pressed',String(!control))
  $('customize').hidden=control
  $('previewControls').hidden=!control
  $('statusPage').hidden=control
}
$('controlTab').onclick=()=>mode(true)
$('statusTab').onclick=()=>mode(false)
function iconButton(name,path){
  const button=document.createElement('button')
  button.innerHTML='<svg viewBox="0 0 24 24"><path d="'+path+'"/></svg>'+name
  return button
}
for(const [name,path] of [
  ['解锁','M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0 M12 14v3'],
  ['闭锁',items[0][2]],
  ['车窗','M3 19V9l5-5h13v15z M3 13h18 M14 10l3-3'],
  ['寻车','M3 9h4l6-5v16l-6-5H3z M16 9q3 3 0 6 M19 6q5 6 0 12']
]){
  const button=iconButton(name,path)
  button.disabled=true
  $('controls').append(button)
}
function available(){
  return items.filter(([id])=>id==='pressure'||id==='energy'||!$(id).hidden)
}
function selected(){
  const ids=available().map(([id])=>id)
  const saved=read('quick')
  const valid=Array.isArray(saved)?saved.filter(id=>ids.includes(id)):[]
  return valid.length?valid:ids.slice(0,4)
}
function renderShortcuts(){
  const bar=$('shortcuts')
  bar.replaceChildren()
  bar.hidden=!live
  if(!live)return
  for(const id of selected()){
    const [,name,path]=items.find(item=>item[0]===id)
    const button=iconButton(name,path)
    button.onclick=()=>{
      const section=$(id)
      section.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'center'})
      section.classList.remove('focusCard')
      requestAnimationFrame(()=>section.classList.add('focusCard'))
    }
    bar.append(button)
  }
}
let draft=[]
function drawChoices(){
  $('choices').replaceChildren()
  for(const [id,name,path] of available()){
    const button=iconButton(name,path)
    const index=draft.indexOf(id)
    button.setAttribute('aria-pressed',String(index>=0))
    if(index>=0)button.append(' · '+(index+1))
    button.disabled=index<0&&draft.length>=4
    button.onclick=()=>{
      if(index<0)draft.push(id)
      else draft.splice(index,1)
      drawChoices()
    }
    $('choices').append(button)
  }
  $('applyPick').disabled=!draft.length
}
$('customize').onclick=()=>{draft=selected();drawChoices();$('picker').showModal()}
$('cancelPick').onclick=()=>$('picker').close()
$('defaults').onclick=()=>{draft=available().slice(0,4).map(item=>item[0]);drawChoices()}
$('applyPick').onclick=()=>{
  localStorage.setItem(key+'quick',JSON.stringify(draft))
  $('picker').close()
  renderShortcuts()
}
function render(index=0){
  const records=read('status')||[]
  $('snapshots').hidden=!!live||!records.length
  $('dates').replaceChildren(...records.map(({time},i)=>new Option((i?'历史':'最新')+' · '+time.replace('T',' '),i)))
  $('dates').selectedIndex=index
  $('dates').onchange=()=>render($('dates').selectedIndex)
  $('discard').textContent='删除'
  $('discard').onclick=()=>{
    if($('discard').textContent==='删除'){
      $('discard').textContent='确认删除'
      return
    }
    records.splice(index,1)
    write('status',records)
  }
  const snapshot=live||records[index], values=snapshot?.values||[]
  $('record').hidden=$('localTrips').hidden=!!live
  $('reportBar').hidden=$('modeBar').hidden=$('doors').hidden=!live
  if(!live){
    mode(false)
    $('picker').close()
  }
  document.querySelector('footer').textContent=live
    ? '仅供参考，车辆当前状态请以实车为准。'
    : '手动记录仅保存在本机，切换签到账号后仍可见。'
  const metrics=[['cabinTemp','车内温度','℃'],['voltage','12V 蓄电池','V'],
    ['serviceKm','距保养','km'],['serviceDays','距保养','天']]
    .filter(([key])=>Number.isFinite(live?.[key]))
  $('details').hidden=!metrics.length
  $('metrics').replaceChildren(...metrics.map(([key,name,unit])=>{
    const cell=document.createElement('span')
    cell.textContent=name+'　'+live[key]+' '+unit
    return cell
  }))
  showReadings('operation','driveMetrics',[
    ['平均油耗',live?.fuelAverage,' L/100 km'],['发动机',live?.engine],['电子驻车',live?.parkingBrake]])
  showReadings('messages','messageCounts',[
    ['告警',live?.alarms,' 条'],['提醒',live?.reminders,' 条'],['全部未读',live?.unread,' 条']])
  $('lockHint').hidden=!live?.numericLocks
  if(live){
    document.querySelector('h1').textContent=$('cars').selectedOptions[0].text
    $('reload').href='/action/'+live.id
    $('inside').textContent=live.cabinTemp==null?'温度未知':'车内 '+live.cabinTemp+' °C'
    const old=live.stale||!live.reported||Date.now()-live.reported>3600000
    $('source').textContent=old?'历史上报':'云端车况'
    $('source').classList.toggle('old',old)
    $('reported').textContent='上报 '+reportTime(live.reported)+(live.socSeparate?' · 电量 '+reportTime(live.socReported):'')
    $('locks').replaceChildren(...tires.map((name,i)=>{
      const label=document.createElement('span')
      label.textContent=name+'　'+live.locks[i]
      return label
    }))
  }else document.querySelector('h1').innerHTML=defaultName
  if(!live){
    $('source').classList.remove('old')
    $('source').textContent=snapshot?(index?'历史记录':'手动记录'):'本机记录'
  }
  $('range').innerHTML=snapshot
    ? '<strong>'+(values[2]??'—')+'<small> km</small></strong><span>剩余续航</span>'
    : '<h2>车辆状态</h2><span>记录续航、油电和四轮胎压</span>'
  const icons=['M4 21V4h10v17M2 21h14M4 11h10m0 2h2q2 0 2 2v2a2 2 0 0 0 4 0V9l-4-4m1 1v4h3','M4 5H20V22H4ZM10 2h4m-1 7-3 5h4l-3 5']
  $('energy').innerHTML=['油量','电量'].map((name,i)=>{
    const v=values[i]
    return '<div><div class="metric"><svg viewBox="0 0 24 24"><path d="'+icons[i]+'"/></svg><div>'+
      (snapshot?'<b>'+(v==null?'—':v+'%')+'</b>':'')+'<span>'+name+'</span></div></div>'+
      (v!=null?'<meter max="100" value="'+v+'"></meter>':'')+'</div>'
  }).join('')
  function energyToggle(i,name,alternate,value,unit){
    if(!Number.isFinite(value)||!Number.isFinite(values[i]))return
    const cell=$('energy').children[i]
    const toggle=document.createElement('button')
    toggle.className='energyToggle'
    toggle.append(...cell.childNodes)
    cell.append(toggle)
    const update=()=>{
      const other=alternateEnergy[i]
      const text=other?value+unit:values[i]+'%'
      const label=other&&i===1?'纯电续航':name
      toggle.querySelector('b').textContent=text
      toggle.querySelector('span').textContent=label+' ⇄'
      toggle.setAttribute('aria-label',label+' '+text+'，切换到'+(other?'百分比':alternate))
    }
    toggle.onclick=()=>{alternateEnergy[i]=!alternateEnergy[i];update()}
    update()
  }
  energyToggle(0,'油量','升数',live?.fuelLiters,' L')
  energyToggle(1,'电量','纯电续航',live?.batteryRangeKm,' km')
  renderShortcuts()
  $('energy').hidden=!snapshot
  $('odometer').textContent=values[3]!=null?'总里程 '+values[3]+' km':''
  const hasPressure=values.slice(4).some(v=>v!=null)
  $('pressure').hidden=!snapshot
  $('wheelmap').hidden=!hasPressure
  $('noTires').hidden=hasPressure
  $('noTires').textContent=live?'未收到有效胎压':'暂无胎压记录'
  $('tires').innerHTML=tires.map((name,i)=>'<div><b>'+(values[i+4]??'—')+'</b> bar<span>'+name+'</span></div>').join('')
  const trips=read('trips')||[]
  $('history').innerHTML=trips.length?'':'<p>按日期查看里程、时长和油电消耗</p>'
  trips.forEach(({time,values:[km,min,oil,kwh]},index)=>{
    const article=document.createElement('article')
    article.innerHTML='<div class="row"><span></span><button class="remove">删除</button></div><b>'+km+' km　'+min+' 分钟</b><p>用油 '+(oil??'—')+' L　 ·　 用电 '+(kwh??'—')+' kWh</p>'
    article.querySelector('span').textContent=time.replace('T',' ')
    article.querySelector('button').onclick=()=>{
      if(!article.querySelector('button').dataset.confirm){
        article.querySelector('button').dataset.confirm='1'
        article.querySelector('button').textContent='确认删除'
        return
      }
      trips.splice(index,1)
      write('trips',trips)
    }
    $('history').append(article)
  })
}
const dialog=document.querySelector('dialog')
function openForm(trip){
  const now=new Date()
  const local=new Date(now-now.getTimezoneOffset()*60000).toISOString().slice(0,16)
  const names=trip?tripFields:[...energy.map((n,i)=>n+(i<2?' (%)':' (km)')),...tires]
  dialog.querySelector('h2').textContent=trip?'添加行程':'记录车况'
  $('fields').innerHTML='<label>'+(trip?'出发时间':'采样时间')+'<input type="datetime-local" required max="'+local+'" value="'+local+'"></label>'+
    names.map((name,i)=>'<label>'+name+'<input type="number" step="'+(trip&&i===1?1:'any')+'" min="'+(trip&&i<2?0.01:0)+'" '+(!trip&&i<2?'max="100"':'')+(trip&&i<2?' required':'')+'></label>').join('')
  const [date,...inputs]=dialog.querySelectorAll('input')
  if(trip)inputs[1].min=1
  inputs.forEach(input=>input.oninput=()=>inputs[0].setCustomValidity(''))
  dialog.querySelector('form').onsubmit=e=>{
    e.preventDefault()
    const entry={time:date.value,values:inputs.map(el=>el.value===''?null:el.valueAsNumber)}
    if(entry.values.every(v=>v===null)){
      inputs[0].setCustomValidity('请至少填写一项')
      inputs[0].reportValidity()
      return
    }
    const type=trip?'trips':'status'
    write(type,[entry,...(read(type)||[])].sort((a,b)=>b.time.localeCompare(a.time)))
    dialog.close()
  }
  if(!trip){
    const group=document.createElement('h3')
    group.textContent='四轮胎压 · bar'
    $('fields').insertBefore(group,inputs[4].parentElement)
  }
  dialog.showModal()
}
$('record').onclick=()=>openForm(false)
$('trip').onclick=()=>openForm(true)
$('close').onclick=()=>dialog.close()
render()
