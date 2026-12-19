#pragma once
#include <Arduino.h>

// Giao diện web chạy trên thiết bị (T07): hiển thị + điều khiển cục bộ, không cần Internet.
static const char WEB_PAGE[] PROGMEM = R"rawliteral(<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Node kho lạnh</title>
<style>
body{margin:0;font:15px system-ui,sans-serif;background:#0f172a;color:#e2e8f0}
header{padding:12px 16px;background:#0b1220;border-bottom:1px solid #334155;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px}
main{padding:14px;display:grid;gap:12px;max-width:760px;margin:auto}
.card{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:14px}
.big{font-size:44px;font-weight:700}.u{font-size:16px;color:#94a3b8}
.row{display:flex;gap:24px;flex-wrap:wrap;align-items:baseline}
button{background:#0b1220;color:#e2e8f0;border:1px solid #475569;border-radius:8px;padding:8px 12px;margin:3px;font:inherit;cursor:pointer}
button.on{background:#38bdf8;color:#04202e;border-color:#38bdf8}
input{background:#0b1220;color:#e2e8f0;border:1px solid #475569;border-radius:6px;padding:6px;width:80px;font:inherit}
.pill{display:inline-block;padding:1px 9px;border-radius:99px;border:1px solid #475569;font-size:12px;margin-right:4px}
.ok{color:#22c55e;border-color:#22c55e}.bad{color:#ef4444;border-color:#ef4444}
canvas{width:100%;height:150px;background:#0b1220;border-radius:8px}
.m{color:#94a3b8;font-size:13px}
</style></head><body>
<header><b>🌡️ Node kho lạnh <span id="node"></span></b><span class="m">fw <span id="fw"></span> · <span id="sensor"></span></span></header>
<main>
<div class="card"><div class="row"><span><span class="big" id="t">--</span><span class="u"> °C</span></span>
<span><span class="big" id="h">--</span><span class="u"> %RH</span></span></div>
<div class="m" id="status"></div></div>
<div class="card"><b>Điều khiển máy lạnh</b><div>
<button id="bOn" onclick="c('setFan',1)">BẬT</button><button id="bOff" onclick="c('setFan',0)">TẮT</button>
<button id="bAuto" onclick="c('setAuto',1)">Tự động</button></div>
<div style="margin-top:8px">Ngưỡng °C <input id="thr" type="number" step="0.5"> <button onclick="c('setThreshold',document.getElementById('thr').value)">Đặt</button></div></div>
<div class="card"><b>Demo sự cố</b> <span class="m">(mô phỏng mất lạnh / mở cửa để kiểm tra cảnh báo)</span><div>
<button onclick="c('simHeat',40)">🔥 Mất lạnh 40 s</button><button onclick="c('simSpike',0)">🚪 Mở cửa kho</button></div></div>
<div class="card"><b>60 mẫu gần nhất</b> <span class="m">— xanh: nhiệt độ, tím: độ ẩm</span><canvas id="cv" width="700" height="150"></canvas></div>
</main>
<script>
const $=i=>document.getElementById(i);
async function c(cmd,v){await fetch('/api/control?cmd='+cmd+'&value='+encodeURIComponent(v));load();}
function draw(a,b){const cv=$('cv'),x=cv.getContext('2d');x.clearRect(0,0,cv.width,cv.height);
 const line=(d,col)=>{if(d.length<2)return;const mn=Math.min(...d)-1,mx=Math.max(...d)+1;x.strokeStyle=col;x.lineWidth=2;x.beginPath();
  d.forEach((v,i)=>{const px=i/(d.length-1)*cv.width,py=cv.height-(v-mn)/(mx-mn)*(cv.height-10)-5;i?x.lineTo(px,py):x.moveTo(px,py)});x.stroke();};
 line(b,'#a78bfa');line(a,'#38bdf8');}
async function load(){try{const d=await (await fetch('/api/data')).json();
 $('node').textContent=d.node;$('fw').textContent=d.fw;$('sensor').textContent=d.sensor;
 $('t').textContent=d.temperature!=null?d.temperature.toFixed(1):'--';$('h').textContent=d.humidity!=null?d.humidity.toFixed(0):'--';
 $('thr').placeholder=d.threshold;
 $('bOn').className=d.fan?'on':'';$('bOff').className=!d.fan?'on':'';$('bAuto').className=d.auto?'on':'';
 const p=(t,ok)=>'<span class="pill '+(ok?'ok':'bad')+'">'+t+'</span>';
 $('status').innerHTML=p('Wi-Fi '+d.rssi+' dBm',true)+p('CoreIOT',d.mqtt)+p('Gateway',d.gateway)+
  ' · ngưỡng '+d.threshold+'°C · chu kỳ '+d.interval_s+'s · up '+d.uptime+'s · '+d.ip;
 draw(d.histT||[],d.histH||[]);}catch(e){}}
load();setInterval(load,2000);
</script></body></html>)rawliteral";
