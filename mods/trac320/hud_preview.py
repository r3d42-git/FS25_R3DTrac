"""Generate a local, self-contained preview using the in-game drive atlas."""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from base64 import b64encode
import sys
from PIL import Image


def preview(archive, target):
    with ZipFile(archive) as mod:
        atlas = Image.open(BytesIO(mod.read('r3dDriveHud.dds')))
        assert atlas.size == (2048,1024)
        buf = BytesIO()
        atlas.save(buf, format='PNG')
    Path(target).write_text(PAGE.replace('ATLAS_PNG',b64encode(buf.getvalue()).decode()))


PAGE = """<!doctype html>
<html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>R3D-trac · Antriebsanzeige</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#111719;color:#f1f5ef;font:16px/1.48 -apple-system,system-ui,sans-serif}
main{width:min(820px,100%);margin:5vh auto;padding:clamp(12px,3vw,26px)}
header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:clamp(22px,5vw,30px);letter-spacing:-.03em;margin:0}
small{font-size:13px;font-weight:650;color:#b5e558;letter-spacing:.08em}
section{margin:20px 0 16px;position:relative;overflow:hidden;border-radius:20px;
 display:flex;align-items:center;justify-content:center;min-height:220px;padding:24px 10px;
 background:linear-gradient(167deg,#889ba1 0%,#d1d6c6 44%,#76864f 45%,#61743b 63%,#92805e 64%,#544631)}
section svg{position:absolute;inset:0;width:100%;height:100%}
.cluster{position:relative;aspect-ratio:536/284;flex:none}
canvas{position:absolute;height:auto;display:block}
#drive{top:2.8169%;left:0;width:57.0896%}
#speed{top:0;right:0;width:52.9851%}
nav,.controls{display:flex;flex-wrap:wrap;gap:6px}
button{color:#eaf1f2;min-height:44px;background:#253034;border:0;border-radius:10px;font:inherit;cursor:pointer;padding:9px 14px;flex:1 1 auto}
button[aria-pressed=true]{background:#b4e558;color:#172105;font-weight:650}
button:active{filter:brightness(.85)}
output{display:block;color:white;font-size:17px;font-weight:600;min-height:3em;margin:18px 0 4px}
p{margin:12px 0;color:#bdcacc}
label{display:flex;gap:12px;align-items:center;margin-top:22px;flex-wrap:wrap}
input{width:min(170px,60%);accent-color:#b4e558}
.controls button{font-size:14px}
</style>
<main><header><h1>R3D-trac · Antrieb</h1><small>HUD-VORSCHAU</small></header>
<section>
<svg viewBox="0 0 800 240" preserveAspectRatio="none" aria-hidden="true">
<path fill="#617448" d="M0 130Q180 2 441 104T800 40V225H0Z"/>
<path fill="#84994b" d="M0 110Q319 169 800 69V210H0Z"/>
<path fill="#78684a" d="M0 188L800 122V240H0Z"/>
<path fill="#585952" d="M0 225L522 117L573 115L356 240H0Z"/>
<path stroke="#e1dfc2" stroke-width="2" d="M0 225L522 117M573 115L356 240"/>
</svg>
<div class="cluster">
<canvas id="drive" width="612" height="320" aria-label="Antrieb"></canvas>
<canvas id="speed" width="568" height="568" aria-label="Beispieltacho"></canvas>
</div>
</section>
<nav aria-label="Fahrsituationen"><button>Straße</button><button>Acker</button><button>Anstieg</button><button>Kuppe</button></nav>
<output aria-live="polite"></output>
<div class="controls"><button id="mode"></button><button id="front"></button><button id="rear"></button></div>
<label>HUD-Größe <input type="range" min="75" max="200" value="135" step="5"></label>
<p>Wähle „Anstieg“ und dann „Kuppe“. Das gelbe Bergsymbol kennzeichnet die automatisch gesperrten Achsen. Unter 3 % Steigung öffnen sie nach drei Sekunden, auch bei hoher Last.</p>
<p>Die Grafik stammt aus der Mod. Die Fahrwerte und der Tacho sind simuliert. Jede Fahrsituation startet ein eigenes Beispiel.</p>
</main>
<script>
const q=s=>document.querySelector(s), modes=['AUS','AUTO','EIN'];
const scenes=[...document.querySelectorAll('nav button')], atlas=new Image();
const drive=q('#drive'),speed=q('#speed'),ctx=drive.getContext('2d'),dial=speed.getContext('2d');
const examples=[[51,52.4,.4,1.3],[18,94.6,6.7,1.7],[12,97.3,12.6,8.4],[15,96.2,3.8,2.1]];
let mode=1,scene=2,locks=3,hill=3,awd=true,timer,pending='';
function paint(){
 const [v,load,slip,grade]=examples[scene];
 const kmh=locks?Math.min(v,15):v, active=awd||!!(locks&1);
 const cell=hill?[0,4,6,12][locks]:4*locks+(mode===1?2:0)+Number(active);
 ctx.clearRect(0,0,612,320);
 ctx.drawImage(atlas,512*(cell%4),Math.floor(cell/4)*256,512,256,0,0,612,320);
 const pct=v=>v.toFixed(1).replace('.',',');
 const label=(s,x,y,align)=>{
   ctx.font=(align==='right'?'bold 22px':'24px')+' Arial,sans-serif';
   ctx.textAlign=align;ctx.fillStyle=align==='right'?'#f6f8f8':'#e3e8ea';ctx.fillText(s,x*2,y*2);
 };
 for(const [i,n] of [load,slip].entries()){
   const y=76+46.5*i;
   label(i?'Schlupf':'Last',100,y,'left');
   label(pct(n)+' %',237,y,'right');
   if(n>0)ctx.drawImage(atlas,1056+i*256,800,128,40,200,168+93*i,274*n/100,8);
 }
 label(pct(grade)+'%',268,28,'right');
 drive.dataset.cell=cell;
 drive.setAttribute('aria-label',(active?'4×4':'4×2')+' · Last '+pct(load)+' % · Schlupf '+pct(slip)+' % · Steigung '+pct(grade)+' %');
 dial.setTransform(268/165,0,0,268/165,8,8);
 dial.clearRect(-5,-5,350,350);
 dial.fillStyle='rgba(12,24,29,.92)';dial.beginPath();dial.arc(170,170,165,0,2*Math.PI);dial.fill();
 const arc=(n,c)=>{dial.beginPath();dial.arc(170,170,147,.75*Math.PI,(.75+1.5*n)*Math.PI);dial.lineWidth=11;dial.strokeStyle=c;dial.stroke()};
 arc(1,'#506064');arc(kmh/65,'#b7ea57');
 dial.textAlign='center';dial.fillStyle='white';dial.font='bold 110px Arial';dial.fillText(kmh,170,191);
 dial.font='30px Arial';dial.fillText('km/h',170,235);speed.setAttribute('aria-label',kmh+' km/h');
 scenes.forEach((b,i)=>b.setAttribute('aria-pressed',scene===i));
 q('#mode').textContent='Allrad · '+modes[mode];
 for(const [id,bit] of [['#front',1],['#rear',2]]){
   q(id).textContent=(bit===1?'Vorne':'Hinten')+(locks&bit?' lösen':' sperren');
   q(id).setAttribute('aria-pressed',!!(locks&bit));
 }
 q('output').textContent=pending||[(active?'Allrad':'Heckantrieb'),locks===3?'beide Achsen gesperrt':locks===1?'vorne gesperrt':locks===2?'hinten gesperrt':'beide Achsen offen',locks?'max. 15 km/h':''].filter(Boolean).join(' · ');
 const scale=Math.min(+q('input').value/100,(q('section').clientWidth-20)/402);
 q('.cluster').style.width=402*scale+'px';
}
function run(i){
 clearTimeout(timer);pending='';scene=i;hill=locks=0;awd=mode===2||mode===1&&i!==0;
 if(mode===1&&i===2){
   pending='Bergauf unter Last · nach 1,5 Sekunden sperren beide Achsen.';
   timer=setTimeout(()=>{pending='';locks=hill=3;paint()},1500);
 }
 if(mode===1&&i===3){
   locks=hill=3;pending='Unter 3 % Steigung · nach drei Sekunden öffnen beide Sperren.';
   timer=setTimeout(()=>{pending='';locks&=~hill;hill=0;paint()},3000);
 }
 paint();
}
scenes.forEach((b,i)=>b.onclick=()=>run(i));
q('#mode').onclick=()=>{
 if((locks&1)&&!(hill&1)){q('output').textContent='Zuerst die manuelle Vorderachssperre lösen.';return}
 mode=(mode+1)%3;clearTimeout(timer);pending='';locks&=~hill;hill=0;
 awd=mode===2||mode===1&&scene!==0;paint();
};
for(const [id,bit] of [['#front',1],['#rear',2]])q(id).onclick=()=>{
 if(examples[scene][0]>15&&!locks){q('output').textContent='Zum Sperren auf höchstens 15 km/h abbremsen.';return}
 locks^=bit;hill&=~bit;
 if(scene===2||!hill){clearTimeout(timer);pending=''}
 paint();
};
q('input').oninput=paint;window.onresize=paint;
atlas.onload=paint;atlas.src='data:image/png;base64,ATLAS_PNG';
</script></html>"""


if __name__ == '__main__':
    preview(*sys.argv[1:])
