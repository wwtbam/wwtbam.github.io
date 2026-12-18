(() => {
"use strict";
const $ = s => document.querySelector(s);
const PRIZES = [100,200,300,400,500,1000,2000,3000,4000,5000,10000,15000,20000,30000,100000];
const SAFE = [4, 9];                      // 500 € και 5.000 € (ελληνική εκδοχή)
const LET = ["Α","Β","Γ","Δ"];
const num = n => n.toLocaleString("el-GR");
const CAT = {recent:"Επικαιρότητα 2025–26", past:"Επικαιρότητα 2015–24", weird:"Ιδιαίτερη ερώτηση"};
const MODES = {mix:["recent","past","weird"], news:["recent","past"], recent:["recent"], weird:["weird"]};
const fmt = n => n.toLocaleString("el-GR") + " €";

const hash = t => { let h = 2166136261; for(const c of t){ h ^= c.codePointAt(0); h = Math.imul(h, 16777619); } return (h>>>0).toString(36); };
QUESTIONS.forEach((q,i) => { q.id = i; q.h = hash(q.q); });

// storage
const store = {
  get(k,d){ try{ const v = localStorage.getItem("wwtbam_"+k); return v===null?d:JSON.parse(v);}catch(e){return d;} },
  set(k,v){ try{ localStorage.setItem("wwtbam_"+k, JSON.stringify(v)); }catch(e){} }
};


// sounds
let sound = store.get("sound", true), musicOn = store.get("music", true), actx = null;
function tone(freqs, dur=.18, type="sine", gap=.12, vol=.12){
  if(!sound) return;
  try{
    ac();
    freqs.forEach((f,i)=>{
      const o=actx.createOscillator(), g=actx.createGain(), t=actx.currentTime+i*gap;
      o.type=type; o.frequency.value=f; g.gain.setValueAtTime(vol,t); g.gain.exponentialRampToValueAtTime(.0001,t+dur);
      o.connect(g); g.connect(bus); o.start(t); o.stop(t+dur);
    });
  }catch(e){}
}
// Original synthesized stingers (Web Audio), loosely in the style of TV quiz shows.
let bus = null, drone = null;
let master=null, bassGain=null;
function setVolume(v){ if(master) master.gain.value = Math.pow(v/100, 1.6) * .9; }
function setBass(v){ if(bassGain) bassGain.gain.value = 1.6 * v/100; }
function ac(){
  actx = actx || new (window.AudioContext||window.webkitAudioContext)();
  if(actx.state==="suspended") actx.resume();
  if(!bus){
    // Two paths, each with its own limiter so nothing ever clips:
    //  lows (<110 Hz)  -> bass level -> bass limiter   (the sub-bass "signature")
    //  rest            -> limiter
    // On a 5.1 output the lows go to the LFE (subwoofer) channel; on stereo the
    // TV / soundbar sends them to the subwoofer itself if there is one.
    const c=actx, X=110;
    const filt=(type)=>{ const a=c.createBiquadFilter(), b=c.createBiquadFilter(); a.type=b.type=type; a.frequency.value=b.frequency.value=X; a.connect(b); return [a,b]; };
    const limiter=(th)=>{ const l=c.createDynamicsCompressor(); l.threshold.value=th; l.knee.value=6; l.ratio.value=12; l.attack.value=.003; l.release.value=.25; return l; };
    const [lp1,lp2]=filt("lowpass"), [hp1,hp2]=filt("highpass");
    bassGain=c.createGain(); setBass(store.get("bass",80));
    const bassLim=limiter(-14), mainLim=limiter(-20);
    master=c.createGain(); setVolume(store.get("vol",55));
    bus=c.createGain(); bus.gain.value=.6;
    bus.connect(lp1); lp2.connect(bassGain); bassGain.connect(bassLim);
    bus.connect(hp1); hp2.connect(mainLim);
    const d=c.createDelay(), fb=c.createGain(), wet=c.createGain();     // a little echo, mids/highs only
    d.delayTime.value=.19; fb.gain.value=.25; wet.gain.value=.18;
    hp2.connect(d); d.connect(fb); fb.connect(d); d.connect(wet); wet.connect(mainLim);
    const dst=c.destination;
    if(dst.maxChannelCount>=6){
      dst.channelCount=6; dst.channelCountMode="explicit"; dst.channelInterpretation="discrete";
      const m=c.createChannelMerger(6), sp=c.createChannelSplitter(2), lfe=c.createGain();
      mainLim.connect(sp); sp.connect(m,0,0); sp.connect(m,1,1);      // front L/R
      lfe.channelCount=1; lfe.channelCountMode="explicit"; bassLim.connect(lfe); lfe.connect(m,0,3);   // LFE
      m.connect(master);
    }else{ mainLim.connect(master); bassLim.connect(master); }
    master.connect(dst);
  }
  return actx;
}
function synth(f, t, dur, {type="sine", vol=.1, attack=.01, to=null, filter=null}={}){
  const c=ac(), o=c.createOscillator(), g=c.createGain();
  o.type=type; o.frequency.setValueAtTime(f,t); if(to) o.frequency.exponentialRampToValueAtTime(to,t+dur);
  g.gain.setValueAtTime(.0001,t); g.gain.exponentialRampToValueAtTime(vol,t+attack); g.gain.exponentialRampToValueAtTime(.0001,t+dur);
  let n=o; if(filter){ const lp=c.createBiquadFilter(); lp.type="lowpass"; lp.frequency.value=filter; o.connect(lp); n=lp; }
  n.connect(g); g.connect(bus); o.start(t); o.stop(t+dur+.05);
}
function hit(t, vol=.35){                       // low drum-like thump
  synth(110, t, .45, {vol, to:38, attack:.005});
}
// Background music: a slow, original ambient loop (minor chords, soft pulse).
// It gets a little faster and brighter as the money goes up, and ducks while an answer is locked.
const music = {
  on:false, lvl:0, out:null, lp:null, nodes:[], timer:null, step:0,
  start(lvl){
    if(!musicOn || this.on) return; try{
    const c=ac(); this.on=true; this.lvl=lvl;
    this.out=c.createGain(); this.out.gain.value=0; this.out.connect(bus);
    this.out.gain.linearRampToValueAtTime(.55, c.currentTime+2);
    this.lp=c.createBiquadFilter(); this.lp.type="lowpass"; this.lp.frequency.value=700; this.lp.Q.value=.7; this.lp.connect(this.out);
    const lfo=c.createOscillator(), depth=c.createGain(); lfo.frequency.value=.07; depth.gain.value=250;
    lfo.connect(depth); depth.connect(this.lp.frequency); lfo.start(); this.nodes.push(lfo);
    this.step=0; this.bar(); this.timer=setInterval(()=>this.bar(), 400);
    }catch(e){}
  },
  // D minor: i - VI - iv - V, two bars each
  chords:[[146.8,174.6,220],[116.5,146.8,174.6],[98,116.5,146.8],[110,138.6,164.8]],
  bar(){
    if(!this.on) return; const c=actx, t=c.currentTime, beat=this.step%8;
    const fast = this.lvl>=10 ? 2 : this.lvl>=5 ? 1 : 0;           // pulse density grows with the stakes
    if(this.step%16===0){
      const ch=this.chords[(this.step/16|0)%4];
      ch.forEach(f=>[f, f*1.004].forEach(ff=>{ const o=c.createOscillator(), g=c.createGain();
        o.type="triangle"; o.frequency.value=ff; g.gain.setValueAtTime(0,t); g.gain.linearRampToValueAtTime(.035,t+1.5);
        g.gain.linearRampToValueAtTime(0,t+6.6); o.connect(g); g.connect(this.lp); o.start(t); o.stop(t+6.8); }));
      const o=c.createOscillator(), g=c.createGain(); o.type="sine"; o.frequency.value=ch[0]/2;
      g.gain.setValueAtTime(0,t); g.gain.linearRampToValueAtTime(.08,t+.8); g.gain.linearRampToValueAtTime(0,t+6.4);
      o.connect(g); g.connect(this.out); o.start(t); o.stop(t+6.6);
    }
    if(beat%(fast===2?1:fast===1?2:4)===0){                          // soft low pulse
      const o=c.createOscillator(), g=c.createGain(); o.type="sine"; o.frequency.setValueAtTime(70,t); o.frequency.exponentialRampToValueAtTime(45,t+.25);
      g.gain.setValueAtTime(.0001,t); g.gain.exponentialRampToValueAtTime(fast?.09:.06,t+.01); g.gain.exponentialRampToValueAtTime(.0001,t+.3);
      o.connect(g); g.connect(this.out); o.start(t); o.stop(t+.35);
    }
    if(this.lvl>=5 && beat===6){                                     // high glint every bar later in the game
      const ch=this.chords[(this.step/16|0)%4], f=ch[(this.step/8|0)%3]*4, o=c.createOscillator(), g=c.createGain();
      o.type="sine"; o.frequency.value=f; g.gain.setValueAtTime(.0001,t); g.gain.exponentialRampToValueAtTime(.025,t+.02); g.gain.exponentialRampToValueAtTime(.0001,t+1.2);
      o.connect(g); g.connect(this.lp); o.start(t); o.stop(t+1.3);
    }
    this.step++;
  },
  level(lvl){ this.lvl=lvl; if(this.lp) this.lp.frequency.setTargetAtTime(700+lvl*60, actx.currentTime, 1); },
  duck(on){ if(this.out) this.out.gain.setTargetAtTime(on?.12:.55, actx.currentTime, .3); },
  stop(){
    if(!this.on) return; this.on=false; clearInterval(this.timer);
    const out=this.out, nodes=this.nodes; this.nodes=[]; this.out=null; this.lp=null;
    try{ out.gain.setTargetAtTime(0, actx.currentTime, .4); setTimeout(()=>{ nodes.forEach(n=>{try{n.stop()}catch(e){}}); out.disconnect(); }, 2000); }catch(e){}
  }
};

function stopDrone(){
  if(!drone) return; const {nodes, g} = drone, t = actx.currentTime;
  g.gain.cancelScheduledValues(t); g.gain.setValueAtTime(g.gain.value, t); g.gain.linearRampToValueAtTime(0, t+.08);
  nodes.forEach(n=>{ try{ n.stop(t+.1); }catch(e){} }); clearInterval(drone.beat); drone = null;
}
const sfx = {
  // tension while the answer is locked: dark drone that opens up + a heartbeat that speeds up
  suspense(ms){
    if(!sound) return; try{
    stopDrone(); const c=ac(), t=c.currentTime, g=c.createGain(), lp=c.createBiquadFilter();
    lp.type="lowpass"; lp.frequency.setValueAtTime(180,t); lp.frequency.exponentialRampToValueAtTime(1400,t+ms/1000);
    g.gain.setValueAtTime(.0001,t); g.gain.exponentialRampToValueAtTime(.13,t+.4);
    lp.connect(g); g.connect(bus);
    const nodes = [55, 55.4, 82.4, 110.3].map(f=>{ const o=c.createOscillator(); o.type="sawtooth"; o.frequency.value=f; o.connect(lp); o.start(t); return o; });
    let step = 0, next = 0;
    const beat = setInterval(()=>{ if(!drone) return; const now=c.currentTime; if(now<next) return;
      hit(now, .22); hit(now+.16, .14); step++; next = now + Math.max(.38, .8 - step*.06); }, 40);
    drone = {nodes, g, beat};
    }catch(e){}
  },
  ok(){ if(!sound) return; try{ stopDrone(); const t=ac().currentTime;
    hit(t,.3);
    [523.3,659.3,784,1046.5].forEach((f,i)=>synth(f, t+.02+i*.07, 1.6, {type:"triangle", vol:.12}));
    [1568,2093,2637].forEach((f,i)=>synth(f, t+.32+i*.05, .9, {vol:.04}));       // shimmer
    synth(130.8, t, 1.4, {type:"sawtooth", vol:.08, filter:600});
  }catch(e){} },
  bad(){ if(!sound) return; try{ stopDrone(); const t=ac().currentTime;
    hit(t,.45); hit(t+.02,.3);
    [[233,174.6],[220,164.8],[207.7,155.6]].forEach(([a,b],i)=>{                    // falling, clashing
      synth(a, t+i*.03, 1.6, {type:"sawtooth", vol:.07, to:a*.8, filter:900});
      synth(b, t+i*.03, 1.6, {type:"sawtooth", vol:.06, to:b*.8, filter:700}); });
    synth(55, t, 1.8, {type:"sine", vol:.25, to:41});
  }catch(e){} },
  lock(){ if(!sound) return; try{ const t=ac().currentTime; synth(392,t,.18,{type:"square",vol:.05,filter:1800}); synth(587,t+.09,.25,{type:"square",vol:.05,filter:1800}); }catch(e){} },
  question(lvl){ if(!sound || lvl<5) return; try{ const t=ac().currentTime; hit(t,.18+lvl*.012); synth(lvl>=10?98:110, t, 1.2, {type:"sawtooth", vol:.05, filter:400}); }catch(e){} },
  tick:(loud)=>tone([loud?880:660],.05,"square",0,loud?.03:.012),
  // safe haven (500 € and 5.000 €): a bigger original sting, rising brass with a cymbal swell
  safe(){ if(!sound) return; try{ stopDrone(); const c=ac(), t=c.currentTime;
    const noise=(at,dur,vol,hp,rise)=>{ const n=c.createBufferSource(), buf=c.createBuffer(1,c.sampleRate*dur,c.sampleRate), d=buf.getChannelData(0);
      for(let i=0;i<d.length;i++) d[i]=Math.random()*2-1; n.buffer=buf; const f=c.createBiquadFilter(); f.type="highpass"; f.frequency.value=hp;
      const g=c.createGain(); if(rise){ g.gain.setValueAtTime(.0001,at); g.gain.exponentialRampToValueAtTime(vol,at+dur); }
      else { g.gain.setValueAtTime(vol,at); g.gain.exponentialRampToValueAtTime(.0001,at+dur); }
      n.connect(f); f.connect(g); g.connect(bus); n.start(at); };
    hit(t,.5); synth(55,t,2.4,{type:"sine",vol:.22,to:49});
    const brass=(f,at,dur,vol=.06)=>{ synth(f,at,dur,{type:"sawtooth",vol,filter:2400,attack:.04}); synth(f*1.004,at,dur,{type:"sawtooth",vol:vol*.7,filter:2000,attack:.04}); };
    [[293.7,370,440],[329.6,415.3,493.9],[392,493.9,587.3,784]].forEach((ch,i)=>{ const at=t+.05+i*.28, dur=i===2?2.4:.3;
      ch.forEach(f=>brass(f,at,dur)); synth(ch[0]/2,at,dur,{type:"sawtooth",vol:.08,filter:400}); if(i) hit(at,.35); });
    noise(t+.05,.55,.12,5000,true); noise(t+.61,2.6,.25,4000,false); hit(t+.61,.55);
    [1568,1975.5,2349.3,3136].forEach((f,i)=>synth(f,t+.75+i*.07,1.8,{type:"triangle",vol:.045}));
  }catch(e){} },
  blip(){ if(!sound) return; try{ const t=ac().currentTime; synth(660,t,.12,{type:"square",vol:.04,filter:2000}); synth(440,t+.06,.18,{type:"square",vol:.04,filter:1500}); }catch(e){} },
  lifeline(){ if(!sound) return; try{ const t=ac().currentTime; hit(t,.25);
    synth(220,t,.6,{type:"sawtooth",vol:.05,to:880,filter:2400}); [784,1046.5,1318.5].forEach((f,i)=>synth(f,t+.25+i*.06,.7,{type:"triangle",vol:.07})); }catch(e){} },
  reveal(){ if(!sound) return; try{ const t=ac().currentTime; hit(t,.3); [392,523.3,659.3].forEach(f=>synth(f,t,1,{type:"triangle",vol:.07})); }catch(e){} },
  win(){ if(!sound) return; try{ stopDrone(); const c=ac(), t=c.currentTime;
    // drum roll, then a big original fanfare: I - IV - V - I with a cymbal crash
    const noise = (at, dur, vol, hp) => { const n=c.createBufferSource(), buf=c.createBuffer(1, c.sampleRate*dur, c.sampleRate), d=buf.getChannelData(0);
      for(let i=0;i<d.length;i++) d[i]=Math.random()*2-1; n.buffer=buf; const f=c.createBiquadFilter(); f.type="highpass"; f.frequency.value=hp;
      const g=c.createGain(); g.gain.setValueAtTime(vol,at); g.gain.exponentialRampToValueAtTime(.0001,at+dur); n.connect(f); f.connect(g); g.connect(bus); n.start(at); };
    for(let i=0;i<24;i++) noise(t+i*.05, .06, .05+i*.006, 900);
    const T=t+1.25, brass=(f,at,dur,vol=.07)=>{ synth(f,at,dur,{type:"sawtooth",vol,filter:2200,attack:.03}); synth(f*1.003,at,dur,{type:"sawtooth",vol:vol*.7,filter:1800,attack:.03}); };
    noise(T, 2.2, .35, 3000); hit(T,.6);
    const chords=[[261.6,329.6,392,523.3],[349.2,440,523.3,698.5],[392,493.9,587.3,784],[523.3,659.3,784,1046.5]];
    chords.forEach((ch,i)=>{ const at=T+i*.42, dur=i===3?3.2:.5; ch.forEach(f=>brass(f,at,dur)); synth(ch[0]/2,at,dur,{type:"sawtooth",vol:.1,filter:500}); if(i) hit(at,.35); });
    [1046.5,1318.5,1568,2093,2637,3136].forEach((f,i)=>synth(f,T+1.3+i*.06,2.4,{type:"triangle",vol:.05}));
    noise(T+1.26, 2.8, .3, 4000);
  }catch(e){} }
};

// state
let mode = store.get("mode","mix"), useTimer = store.get("timer", false);
let G = null, timerId = null;

function rnd(n){ try{ const u=new Uint32Array(1); crypto.getRandomValues(u); return u[0]%n; }catch(e){ return Math.floor(Math.random()*n); } }
function shuffle(a){ for(let i=a.length-1;i>0;i--){const j=rnd(i+1);[a[i],a[j]]=[a[j],a[i]];} return a; }
const tierOf = lvl => lvl<5?1:lvl<10?2:3;

// Never show the same question twice. Seen questions are stored by a hash of
// the text so the list survives new questions being added. Try the current
// level first, then the nearest ones; start over only when all are used up.
// Difficulty per step, shaped like the TV show: a quick but not trivial start,
// a clear step up after each safe haven (500 € and 5.000 €), and the last
// questions from the hardest level of the bank.
//            100 200 300 400 500 | 1k 2k 3k 4k 5k | 10k 15k 20k 30k 100k
const CURVE = [  2,  3,  4,  5,  6,   8,  9, 10, 11, 12,   13, 14, 15, 15, 15 ];
const BYLEVEL = {}; QUESTIONS.forEach(q=>(BYLEVEL[q.d] ||= []).push(q));
let seenSet = new Set(store.get("seen2",[]));
function pickQuestion(lvl){
  const L = CURVE[lvl], cats = MODES[mode];
  const seen = seenSet;
  const order = [L]; for(let k=1;k<15;k++){ if(L-k>=1) order.push(L-k); if(L+k<=15) order.push(L+k); }
  const pick = ok => {
    for(const t of order){
      const pool = (BYLEVEL[t]||[]).filter(q=>cats.includes(q.c) && !G.used.has(q.id) && ok(q));
      if(pool.length) return pool[rnd(pool.length)];
    }
    return null;
  };
  const q = pick(q=>!seen.has(q.h));
  if(q) return q;
  // everything seen: forget the questions of these categories and start again
  const drop = new Set(QUESTIONS.filter(x=>cats.includes(x.c)).map(x=>x.h));
  seenSet = new Set([...seen].filter(h=>!drop.has(h))); store.set("seen2", [...seenSet]);
  return pick(()=>true);
}

// What the player knows and doesn't: right/total per topic, the questions
// answered wrong (by hash, newest first) and the ten best games.
function record(q, right){
  const ts = store.get("tstats", {}); const k = TOPICS[q.t] || "Γενικές γνώσεις";
  const v = ts[k] || [0,0]; v[1]++; if(right) v[0]++; ts[k]=v; store.set("tstats", ts);
  let m = store.get("mistakes", []).filter(h=>h!==q.h);
  if(!right) m.unshift(q.h);
  store.set("mistakes", m.slice(0, 500));
}
function mistakes(){
  const byH = new Map(QUESTIONS.map(q=>[q.h,q]));
  return store.get("mistakes", []).map(h=>byH.get(h)).filter(Boolean);
}
function addRecord(amt){
  const r = {a:amt, n:G.log.filter(x=>x.right).length, d:Date.now(), s:Math.round(elapsed()/1000), tm:useTimer, m:mode};
  const list = store.get("records", []); list.push(r);
  list.sort((x,y)=>y.a-x.a || y.n-x.n || x.s-y.s);
  store.set("records", list.slice(0,10));
  return list.indexOf(r);           // 0 = new best game
}
function elapsed(){ return (G.ms||0) + (G.t0 ? Date.now()-G.t0 : 0); }
function pauseClock(){ if(G && G.t0){ G.ms=elapsed(); G.t0=0; } }
function runClock(){ if(G && !G.t0 && !G.over) G.t0=Date.now(); }
const mmss = s => `${Math.floor(s/60)}:${String(s%60).padStart(2,"0")}`;

function markSeen(id){
  const h = QUESTIONS[id].h;
  if(!seenSet.has(h)){ seenSet.add(h); store.set("seen2", [...seenSet]); }
}

// keep the screen on while playing
let wakeLock = null;
async function keepAwake(on){
  try{
    if(on && "wakeLock" in navigator && !wakeLock && document.visibilityState==="visible"){
      wakeLock = await navigator.wakeLock.request("screen");
      wakeLock.addEventListener("release", ()=>{ wakeLock = null; });
    } else if(!on && wakeLock){ await wakeLock.release(); wakeLock = null; }
  }catch(e){ wakeLock = null; }
}
// In the background: save, and let the audio sleep (saves battery); wake it on return.
document.addEventListener("visibilitychange", ()=>{
  const playing = !$("#game").classList.contains("hidden");
  if(document.visibilityState==="hidden"){ if(playing && G && !G.locked) saveGame(); if(playing) pauseClock(); if(actx && actx.state==="running") actx.suspend().catch(()=>{}); }
  else { if(playing){ runClock(); keepAwake(true); if(actx && actx.state==="suspended") actx.resume().catch(()=>{}); } }
});
addEventListener("pagehide", ()=>{ if(G && !G.locked && !$("#game").classList.contains("hidden")) saveGame(); });

const calm = matchMedia("(prefers-reduced-motion: reduce)");
function show(id){
  if(id!=="game"){ stopDrone(); music.stop(); clearTimeout(autoTimer); }
  const swap=()=>{ ["home","game","end","study"].forEach(s=>$("#"+s).classList.toggle("hidden", s!==id)); window.scrollTo(0,0); };
  const cur=["home","game","end","study"].find(s=>!$("#"+s).classList.contains("hidden"));
  if(document.startViewTransition && !calm.matches && cur && cur!==id && !document.hidden) document.startViewTransition(swap); else swap();
  if(id==="home") renderHome();
  keepAwake(id==="game");
}

function renderHome(){
  document.querySelectorAll(".mode").forEach(b=>b.classList.toggle("on", b.dataset.m===mode));
  [["#swSound",sound],["#swMusic",musicOn],["#swHaptics",store.get("haptics",true)],["#swTimer",useTimer]].forEach(([s,on])=>{ const b=$(s); if(!b) return; b.classList.toggle("on", on); b.setAttribute("role","switch"); b.setAttribute("aria-checked", on); });
  document.querySelectorAll(".mode").forEach(b=>b.setAttribute("aria-pressed", b.dataset.m===mode));
  const sv = savedGame(), rb=$("#btnResume");
  if(rb){ rb.classList.toggle("hidden", !sv); if(sv) rb.innerHTML=`Συνέχεια παιχνιδιού<small>Ερώτηση ${sv.lvl+1} για ${fmt(PRIZES[sv.lvl])}</small>`; }
  $("#btnStart").textContent = sv ? "Νέο παιχνίδι" : "Ξεκίνα το παιχνίδι";
  const st = store.get("stats",{games:0,best:0,millions:0});
  const counts = {recent:0,past:0,weird:0}; QUESTIONS.forEach(q=>counts[q.c]++);
  $("#stats").innerHTML = [`${num(QUESTIONS.length)} ερωτήσεις`, `${num(counts.recent)} επικαιρότητας 2025–26`, `${num(counts.past)} επικαιρότητας 2015–24`, `${num(counts.weird)} ιδιαίτερες`].map(t=>`<span>${t}</span>`).join(" · ") +
    (st.games? `<br>Παιχνίδια: ${st.games} · Καλύτερο: ${fmt(st.best)}${st.millions?` · Μεγάλα έπαθλα: ${st.millions}`:""}`:"");
}

function renderLadder(){
  $("#ladderList").innerHTML = PRIZES.map((p,i)=>
    `<li class="${SAFE.includes(i)?"safe":""} ${i<G.lvl?"done":""} ${i===G.lvl?"cur":""}"><span class="n">${i+1}</span><span>${fmt(p)}</span></li>`).join("");
  $("#curPrize").textContent = `Ερ. ${G.lvl+1} · ${fmt(PRIZES[G.lvl])}`;
  $("#track").innerHTML = PRIZES.map((p,i)=>`<i class="${i<G.lvl?"d":""} ${i===G.lvl?"c":""} ${SAFE.includes(i)?"s":""}"></i>`).join("");
}

// Save the game after every step, so a reload or a locked phone doesn't lose it.
// pending: the answer was right and the next question hasn't been picked yet.
function saveGame(pending){
  if(!G || G.over) return;
  store.set("save", {at:Date.now(), mode, lvl:G.lvl + (pending?1:0), lifelines:G.lifelines, ms:elapsed(),
    used:[...G.used].map(i=>QUESTIONS[i].h),
    log:G.log.map(r=>({h:r.q.h, sel:r.sel, right:r.right, lvl:r.lvl})),
    q: pending||!G.q||G.swapMode||G.swapPending ? null : {h:G.q.h, order:G.opts.map(o=>o.t), removed:[...G.removed],
       lock: G.locked && G.sel>=0 ? G.opts[G.sel].t : null}});
}
function clearSave(){ try{ localStorage.removeItem("wwtbam_save"); }catch(e){} }
function savedGame(){
  const s = store.get("save", null);
  if(!s || Date.now()-s.at > 14*864e5 || !(s.lvl>=0 && s.lvl<15)) return null;
  return s;
}
function resumeGame(){
  const s = savedGame(); if(!s) return startGame();
  const byH = new Map(QUESTIONS.map(q=>[q.h,q]));
  mode = s.mode in MODES ? s.mode : mode;
  G = {lvl:s.lvl, used:new Set(s.used.map(h=>byH.get(h)).filter(Boolean).map(q=>q.id)), lifelines:s.lifelines,
       log:s.log.map(r=>({...r, q:byH.get(r.h)})).filter(r=>r.q), q:null, opts:[], removed:new Set(), sel:-1, locked:false,
       ms:s.ms||0, t0:Date.now()};
  const keys={fifty:"ll5050",aud:"llAud",phone:"llPhone",swap:"llSwap"};
  Object.entries(keys).forEach(([k,id])=>$("#"+id).classList.toggle("used", !G.lifelines[k]));
  show("game");
  const q = s.q && byH.get(s.q.h);
  if(q && s.q.order.length===4 && s.q.order.every(t=>q.a.includes(t))){
    showQuestion(false, {q, order:s.q.order, removed:s.q.removed});
    // the answer was already locked when the page went away: no second chance
    const i = s.q.lock ? G.opts.findIndex(o=>o.t===s.q.lock) : -1;
    if(i>=0 && !G.removed.has(i)){ G.sel=i; document.querySelectorAll(".ans")[i].classList.add("sel"); lockIn(); }
  }
  else showQuestion(false);
}

function startGame(){
  clearSave();
  G = {lvl:0, used:new Set(), lifelines:{fifty:1,aud:1,phone:1,swap:1}, log:[], q:null, opts:[], removed:new Set(), sel:-1, locked:false,
       ms:0, t0:Date.now()};
  ["ll5050","llAud","llPhone","llSwap"].forEach(id=>$("#"+id).classList.remove("used"));
  show("game"); nextQuestion();
}

// Fade the old question out before the new one comes in.
function nextQuestion(swapping=false){
  const st=$(".stage");
  clearTimeout(autoTimer); autoRun=null; $("#btnNext").classList.remove("auto"); say(null);
  if(!G.q){ showQuestion(swapping); return; }
  st.classList.add("leaving"); $("#after").classList.add("fading");
  setTimeout(()=>{ st.classList.remove("leaving"); $("#after").classList.remove("fading"); showQuestion(swapping); }, 380);
}
function showQuestion(swapping, forced){
  const q = forced ? forced.q : pickQuestion(G.lvl);
  if(!q){ endGame("noq"); return; }
  clearTimeout(autoTimer); $("#btnNext").classList.remove("auto");
  music.start(G.lvl); music.level(G.lvl); music.duck(false);
  G.q=q; G.used.add(q.id); markSeen(q.id); G.removed=new Set(); G.sel=-1; G.locked=false; G.swapMode=false; G.swapPending=false;
  G.hints = Math.random() < (G.lvl<5 ? .45 : G.lvl<10 ? .38 : .3) ? 2 : 0;   // host chats on some questions only
  G.opts = forced ? forced.order.map(t=>({t, ok:t===q.a[0]})) : shuffle([0,1,2,3]).map(i=>({t:q.a[i], ok:i===0}));
  $("#qText").textContent = q.q;
  $("#qCat").textContent = CAT[q.c];
  $("#qNum").textContent = `Ερώτηση ${G.lvl+1} για ${fmt(PRIZES[G.lvl])}`;
  $("#answers").innerHTML = G.opts.map((o,i)=>
    `<button class="ans" data-i="${i}" aria-label="${LET[i]}: ${esc(o.t)}"><div class="hexwrap"><div class="hex"><div><span class="let">${LET[i]}:</span><span>${esc(o.t)}</span></div></div></div></button>`).join("");
  $("#confirm").classList.add("hidden"); $("#after").classList.add("hidden");
  $("#btnWalk").disabled=!G.lvl;
  if(forced) forced.removed.forEach(i=>{ G.removed.add(i); const b=document.querySelectorAll(".ans")[i]; b.classList.add("gone"); b.disabled=true; });
  renderLadder(); startTimer(swapping);
  announce(`Ερώτηση ${G.lvl+1} για ${fmt(PRIZES[G.lvl])}. ${q.q}`);
  saveGame();
  sfx.question(G.lvl);
  const st=$(".stage"); st.classList.remove("enter"); void st.offsetWidth; st.classList.add("enter");
}

function announce(t){ const el=$("#sr"); if(!el) return; el.textContent=""; requestAnimationFrame(()=>{ el.textContent=t; }); }
function esc(s){ return String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }

// optional timer, like the classic show: 30" for the first five questions, 60" up to 5.000 €, none after
function startTimer(keep){
  clearInterval(timerId);
  const el=$("#timer");
  const total = !useTimer ? 0 : G.lvl<5 ? 30 : G.lvl<10 ? 60 : 0;
  if(!total){ el.classList.add("hidden"); G.timeLeft=0; return; }
  if(!keep || !G.timeLeft) G.timeLeft = total;
  G.timeTotal = total; el.classList.remove("hidden"); drawTimer();
  timerId = setInterval(()=>{
    if(G.paused || G.locked || document.hidden) return;      // the clock waits while the phone is locked
    G.timeLeft--; drawTimer(); if(G.timeLeft<=5 && G.timeLeft>0) sfx.tick(true);
    if(G.timeLeft<=0){ clearInterval(timerId); timeUp(); }
  },1000);
}
function drawTimer(){ const el=$("#timer"); $("#timerTxt").textContent=G.timeLeft;
  el.style.setProperty("--p", (G.timeLeft/G.timeTotal*100)+"%"); el.classList.toggle("low", G.timeLeft<=5); }
function timeUp(){ G.locked=true; hideConfirm(); reveal(-1); }

const buzz = ms => { try{ if(store.get("haptics",true) && navigator.vibrate) navigator.vibrate(ms); }catch(e){} };
// answering
function choose(i){
  if(G.locked || G.removed.has(i) || G.swapPending) return;
  if(G.swapMode){ swapReveal(i); return; }
  if(G.sel===i){ lockIn(); return; }
  hostHint(i);          // second tap on the same answer locks it
  G.sel=i; buzz(8);
  document.querySelectorAll(".ans").forEach((b,j)=>{ b.classList.toggle("sel", j===i); b.setAttribute("aria-pressed", j===i); });
  $("#confLet").textContent = LET[i]; $("#confirm").classList.remove("hidden");
}
// Sometimes the host lets something slip when you pick an answer, like on TV.
// Usually he leans the right way, but not always, and less so for big money.
const HOST_YES = ["Χμμ… λογικό αυτό που σκέφτεσαι.", "Βλέπω σιγουριά. Μου αρέσει.", "Δεν θα σε σταματήσω…",
  "Ωραία σκέψη. Εσύ αποφασίζεις όμως.", "Εντάξει… φαίνεται να το ξέρεις."];
const HOST_NO = ["Είσαι σίγουρος; Μη βιάζεσαι…", "Χμμ… εγώ θα το ξανασκεφτόμουν.", "Υπάρχουν κι άλλες τρεις απαντήσεις, να ξέρεις.",
  "Το πρώτο που σου ήρθε στο μυαλό; Σκέψου το λίγο.", "Πολλοί θα έλεγαν το ίδιο… δεν σημαίνει ότι είναι σωστό."];
function say(text, btn, onBtn, cls){
  const tip=$("#hostTip"), b=$("#tipBtn");
  tip.className="htip"+(cls?" "+cls:"");
  if(!text){ tip.classList.add("hidden"); return; }
  tip.querySelector("span").textContent=text;
  b.classList.toggle("hidden", !btn); if(btn){ b.textContent=btn; b.onclick=onBtn; }
  tip.classList.remove("hidden"); tip.style.animation="none"; void tip.offsetWidth; tip.style.animation="";
}
function hostHint(i){
  if(!G.hints){ say(null); return; }
  G.hints--;
  const honest = Math.random() < (G.lvl<5 ? .88 : G.lvl<10 ? .8 : .72), right = G.opts[i].ok;
  const pool = (right === honest) ? HOST_YES : HOST_NO;
  say(pool[Math.floor(Math.random()*pool.length)]);
}
function hideConfirm(){ $("#confirm").classList.add("hidden"); }
function lockIn(){
  if(G.sel<0 || G.locked) return;
  G.locked=true; hideConfirm(); sfx.lock(); buzz(25); saveGame();
  document.querySelectorAll(".ans").forEach(b=>b.disabled=true);
  $("#btnWalk").disabled=true;
  const wait = G.lvl<5 ? 1400 : G.lvl<10 ? 2600 : 4200;   // longer wait as the money goes up
  sfx.suspense(wait); music.duck(true);
  setTimeout(()=>reveal(G.sel), wait);
}

// The few lines about the answer, and how long to leave them up
function storyOf(q){ return q.s || q.e || ""; }
function readTime(t){ return Math.min(12000, 1500 + t.length*45); }
function tellStory(q, right, delay){
  const t=storyOf(q); if(!t) return 0;
  setTimeout(()=>{ if(G.q===q && G.locked) say(t, null, null, "story"+(right?"":" bad")); }, delay);
  return readTime(t);
}

function reveal(sel){
  clearInterval(timerId);
  const okIdx = G.opts.findIndex(o=>o.ok), btns=[...document.querySelectorAll(".ans")];
  btns.forEach(b=>b.disabled=true);
  btns[okIdx].classList.remove("sel"); btns[okIdx].classList.add("ok","blink");
  const right = sel===okIdx;
  markSeen(G.q.id);
  G.log.push({q:G.q, sel: sel>=0?G.opts[sel].t:null, right, lvl:G.lvl});
  record(G.q, right);
  if(right && G.lvl<14) saveGame(true); else { G.over=true; clearSave(); }
  btns[okIdx].setAttribute("aria-label", btns[okIdx].getAttribute("aria-label")+" (σωστή)");
  announce(right ? "Σωστή απάντηση!" : `Λάθος. Η σωστή απάντηση ήταν η ${LET[okIdx]}: ${G.opts[okIdx].t}`);
  say(null);
  // like on TV: no text box, just the colours, then the money on a band
  if(right){
    if(G.lvl===14){ sfx.ok(); win(); return; }
    const safe=SAFE.includes(G.lvl);
    safe ? sfx.safe() : sfx.ok();
    if(safe && navigator.vibrate) navigator.vibrate([60,40,120]);
    setTimeout(()=>prizeBand(PRIZES[G.lvl], safe), safe?650:500);
    const at = safe?2700:2500;
    autoNext("Επόμενη ερώτηση", ()=>{ G.lvl++; nextQuestion(); }, Math.max(safe?5200:4200, at + tellStory(G.q, true, at)));
  }else{
    sfx.bad();
    if(sel>=0) btns[sel].classList.add("bad");
    setTimeout(()=>overlay("prize lose", `<div class="band"><small>Λάθος απάντηση · κερδίζεις</small><b>${fmt(safeAmount())}</b></div>`, 2200), 1300);
    autoNext("Αποτελέσματα", ()=>endGame("wrong"), Math.max(4600, 3600 + tellStory(G.q, false, 3600)));
  }
}

function safeAmount(){ let s=0; SAFE.forEach(i=>{ if(G.lvl>i) s=PRIZES[i]; }); return s; }

function win(){
  music.stop();
  sfx.win(); if(navigator.vibrate) navigator.vibrate([80,60,80,60,300]);
  const ov=document.createElement("div"); ov.id="celebrate";
  ov.innerHTML=`<div class="rays"></div><svg class="fx"></svg>
    <div class="cbox"><div class="cup">ΣΥΓΧΑΡΗΤΗΡΙΑ!</div><div class="camt">0 €</div>
    <div class="csub">Κέρδισες το μεγάλο έπαθλο!</div><button class="big cgo">Συνέχεια</button></div>`;
  document.body.appendChild(ov);
  confetti(ov.querySelector("svg.fx"), 14000);
  const amt=ov.querySelector(".camt"), t0=performance.now()+1250, total=PRIZES[14];
  (function count(now){ const k=Math.min(1,Math.max(0,(now-t0)/2200)), e=1-Math.pow(1-k,3);
    amt.textContent=fmt(Math.round(total*e/100)*100); if(k<1) requestAnimationFrame(count); else ov.classList.add("done"); })(performance.now());
  ov.querySelector(".cgo").onclick=()=>{ ov.classList.add("bye"); setTimeout(()=>ov.remove(),600); endGame("million");
    confetti(null, 5000); };
}

// confetti, gold coins and fireworks, drawn as SVG
const SVGNS="http://www.w3.org/2000/svg";
function confetti(host, ms){
  let svg = host;
  if(!svg){ svg=document.createElementNS(SVGNS,"svg"); svg.setAttribute("class","confetti"); document.body.appendChild(svg); setTimeout(()=>svg.remove(), ms+4000); }
  svg.innerHTML = `<defs><radialGradient id="coin" cx="40%" cy="35%" r="70%"><stop offset="0" stop-color="#fff3c4"/><stop offset=".5" stop-color="#ffc107"/><stop offset="1" stop-color="#c77800"/></radialGradient></defs>`;
  const W=()=>innerWidth, H=()=>innerHeight, cols=["#ffd54f","#ffa726","#fff3c4","#66bb6a","#4fc3f7","#ef5350","#ab47bc"];
  const P=[], end=performance.now()+ms;
  const add=(px,py,burst)=>{
    const a=Math.random()*Math.PI*2, sp=burst?2+Math.random()*7:0, coin=!burst && Math.random()<.15, c=cols[Math.random()*cols.length|0];
    const g=document.createElementNS(SVGNS,"g"), s=5+Math.random()*7;
    g.innerHTML = burst ? `<circle r="2.2" fill="${c}"/>`
      : coin ? `<g><circle r="10" fill="url(#coin)" stroke="#a86400" stroke-width="1.2"/><circle r="7" fill="none" stroke="#e09a00" stroke-width="1"/><text y="4" text-anchor="middle" font-size="11" font-weight="800" fill="#8d5a00">€</text></g>`
      : `<rect x="${-s/2}" y="${-s/4}" width="${s}" height="${s/2}" fill="${c}"/>`;
    svg.appendChild(g);
    P.push({g, x:px, y:py, vx:burst?Math.cos(a)*sp:(Math.random()-.5)*2, vy:burst?Math.sin(a)*sp-2:2+Math.random()*3,
      r:Math.random()*360, vr:(Math.random()-.5)*16, coin, life:burst?70+Math.random()*40:9999, spark:burst});
  };
  let lastBoom=0;
  (function frame(now){
    if(now<end){ for(let i=0;i<3;i++) add(Math.random()*W(), -20, false);
      if(now-lastBoom>650){ lastBoom=now; const bx=W()*(.15+Math.random()*.7), by=H()*(.12+Math.random()*.35); for(let i=0;i<60;i++) add(bx,by,true); } }
    for(let i=P.length-1;i>=0;i--){ const p=P[i];
      p.x+=p.vx; p.y+=p.vy; p.vy+=p.spark?.08:.03; p.vx*=.99; p.r+=p.vr; p.life--;
      if(p.y>H()+30 || p.life<=0){ p.g.remove(); P.splice(i,1); continue; }
      const flip = p.coin ? ` scale(${Math.max(.15,Math.abs(Math.cos(p.r/40))).toFixed(2)},1)` : ` rotate(${p.r.toFixed(1)})`;
      p.g.setAttribute("transform", `translate(${p.x.toFixed(1)},${p.y.toFixed(1)})${flip}`);
      if(p.spark) p.g.setAttribute("opacity", Math.min(1,p.life/40).toFixed(2));
    }
    if(now<end || P.length) requestAnimationFrame(frame);
  })(performance.now());
}

function endGame(how){
  clearInterval(timerId); G.over=true; clearSave();
  let amt = 0, msg = "";
  if(how==="million"){ amt=PRIZES[14]; msg="ΚΕΡΔΙΣΕΣ ΤΟ ΜΕΓΑΛΟ ΕΠΑΘΛΟ! Έτοιμος για την επόμενη εβδομάδα."; }
  else if(how==="walk"){ amt = G.lvl? PRIZES[G.lvl-1]:0; msg=`Αποχώρησες στην ερώτηση ${G.lvl+1}.`; }
  else if(how==="wrong"){ amt = safeAmount(); msg = `Λάθος στην ερώτηση ${G.lvl+1} (${fmt(PRIZES[G.lvl])}).` + (amt? " Φεύγεις με το εγγυημένο ποσό.":" Δεν είχες φτάσει σε εγγυημένο ποσό."); }
  else { amt = G.lvl? PRIZES[G.lvl-1]:0; msg="Τελείωσαν οι διαθέσιμες ερωτήσεις αυτής της κατηγορίας!"; }
  const st = store.get("stats",{games:0,best:0,millions:0});
  st.games++; st.best=Math.max(st.best,amt); if(amt===PRIZES[14]) st.millions=(st.millions||0)+1; store.set("stats",st);
  const secs = Math.round(elapsed()/1000), place = addRecord(amt); pauseClock();
  if(place===0 && st.games>1 && amt>0) msg = "Νέο ρεκόρ! " + msg;
  msg += ` Χρόνος: ${mmss(secs)}.`;
  $("#winAmt").textContent = fmt(amt);
  $("#endMsg").textContent = msg + " Παρακάτω όλες οι ερωτήσεις του παιχνιδιού με τις σωστές απαντήσεις.";
  $("#review").innerHTML = G.log.map(r=>`<div class="ritem"><div class="rl">Ερ. ${r.lvl+1} · ${CAT[r.q.c]} · ${fmt(PRIZES[r.lvl])}</div>
    <div class="rq">${esc(r.q.q)}</div>
    ${r.walked?`<div class="rl" style="color:var(--gold2)">Αποχώρησες σε αυτή την ερώτηση</div>`:r.right?"":`<div class="rx"><svg class="ic" viewBox="0 0 24 24"><path d="M19 6.4 17.6 5 12 10.6 6.4 5 5 6.4 10.6 12 5 17.6 6.4 19l5.6-5.6 5.6 5.6 1.4-1.4-5.6-5.6z"/></svg>Η απάντησή σου: ${r.sel?esc(r.sel):"(χωρίς απάντηση)"}</div>`}
    <div class="ra"><svg class="ic" viewBox="0 0 24 24"><path d="M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z"/></svg>${esc(r.q.a[0])}</div><div class="re">${esc(r.q.e||"")}</div></div>`).join("");
  show("end");
}

// lifelines
function useLL(key, id){ if(!G.lifelines[key] || G.locked || G.swapMode || G.swapPending) return false; G.lifelines[key]=0; $("#"+id).classList.add("used"); queueMicrotask(()=>saveGame()); return true; }

async function fifty(){
  if(!useLL("fifty","ll5050")) return;
  const wrong = shuffle(G.opts.map((o,i)=>i).filter(i=>!G.opts[i].ok && !G.removed.has(i))).slice(0,2);
  wrong.forEach(i=>G.removed.add(i)); saveGame();
  const q=G.q; await lifelineCard("ll5050","50:50"); if(G.q!==q) return;
  wrong.forEach((i,k)=>setTimeout(()=>{ const b=document.querySelectorAll(".ans")[i];
    sfx.blip(); b.classList.add("gone"); b.disabled=true; if(G.sel===i){ G.sel=-1; hideConfirm(); } }, k*450));
}

async function audience(){
  if(!useLL("aud","llAud")) return;
  G.paused=true;
  const q=G.q; await lifelineCard("llAud","Βοήθεια κοινού"); if(G.q!==q || G.locked) return;
  const tier=tierOf(G.lvl), live=[0,1,2,3].filter(i=>!G.removed.has(i)), okIdx=G.opts.findIndex(o=>o.ok);
  // audience gets less reliable as the money goes up, and is sometimes wrong
  const misled = Math.random() < [0,.04,.12,.25][tier];
  const fav = misled ? live.filter(i=>i!==okIdx)[rnd(live.length-1)] : okIdx;
  const strength = [0,.70,.55,.42][tier] + Math.random()*.15;
  let w = {}; live.forEach(i=>w[i]=Math.random()*.6+.2);
  const rest = live.reduce((s,i)=>s+(i===fav?0:w[i]),0) || 1;
  live.forEach(i=> w[i] = i===fav ? strength : (1-strength)*w[i]/rest );
  if(live.length===2) live.forEach(i=> w[i] = i===fav ? Math.max(w[i], .55+Math.random()*.25) : 0);
  if(live.length===2){ const o=live.find(i=>i!==fav); w[o]=1-w[fav]; }
  let pct = [0,1,2,3].map(i=>live.includes(i)?Math.round(w[i]*100):0);
  const diff = 100 - pct.reduce((a,b)=>a+b,0); pct[fav]+=diff;
  modal(`<div class="tvhead">Βοήθεια κοινού</div>
    <div class="tvpanel"><div class="grid"></div>
      <div class="bars">${pct.map((p,i)=>`<div class="bar ${live.includes(i)?"":"off"}"><span>${live.includes(i)?"0%":""}</span><i></i></div>`).join("")}</div>
      <div class="blabels">${LET.map(l=>`<span>${l}</span>`).join("")}</div></div>
    <div class="tvnote" id="audNote">Το κοινό ψηφίζει…</div>
    <button class="btn yes hidden" id="audOk" data-close>Εντάξει</button>`, true);
  // voting: bars jump around for a few seconds, then settle on the result
  const bars=[...document.querySelectorAll(".tvpanel .bar")], H=170;
  const set=(vals)=>bars.forEach((b,i)=>{ if(!live.includes(i)) return; b.querySelector("i").style.height=(vals[i]*H/100)+"px"; b.querySelector("span").textContent=Math.round(vals[i])+"%"; });
  let n=0; const jit=setInterval(()=>{ if(!document.body.contains(bars[0])){ clearInterval(jit); return; }
    sfx.tick(true); set([0,1,2,3].map(i=>Math.random()*70+5)); if(++n>=14){ clearInterval(jit);
      bars.forEach(b=>b.classList.add("settle")); set(pct); sfx.reveal();
      $("#audNote").textContent="Αποτελέσματα ψηφοφορίας"; $("#audOk").classList.remove("hidden"); } }, 200);
}

const FRIENDS = [
  {n:"Γιώργος", d:"ο «παντογνώστης»", k:1.0},
  {n:"Μαρία", d:"διαβάζει ειδήσεις", k:.95},
  {n:"Νίκος", d:"φανατικός με τα σπορ", k:.9},
  {n:"Ελένη", d:"καθηγήτρια", k:.95},
];
function phone(){
  if(!G.lifelines.phone || G.locked || G.swapMode || G.swapPending) return;
  G.paused=true;
  modal(`<div class="tvhead">Τηλεφώνημα σε φίλο</div><p class="mnote">Ποιον θα πάρεις τηλέφωνο;</p>
    <div class="phone-friends">${FRIENDS.map((f,i)=>`<button data-f="${i}">${f.n}<small>${f.d}</small></button>`).join("")}</div>
    <button class="btn no" data-cancel>Άκυρο</button>`);
  document.querySelectorAll("#modalBox [data-f]").forEach(b=>b.onclick=async()=>{ closeModal(); if(!useLL("phone","llPhone")) return; G.paused=true;
    const q=G.q; await lifelineCard("llPhone","Τηλεφώνημα σε φίλο"); if(G.q===q && !G.locked) call(FRIENDS[+b.dataset.f]); });
  $("[data-cancel]").onclick=()=>{ closeModal(); };
}
function call(f){
  const tier=tierOf(G.lvl), live=[0,1,2,3].filter(i=>!G.removed.has(i)), okIdx=G.opts.findIndex(o=>o.ok);
  const knows = Math.random() < Math.min(.98, [0,.96,.80,.60][tier]*f.k);
  const conf = knows ? (Math.random()<.6?"high":"mid") : (Math.random()<.5?"mid":"low");
  const guess = knows ? okIdx : (conf==="low" && Math.random()<.55 ? okIdx : live.filter(i=>i!==okIdx)[rnd(live.length-1)]);
  const L=LET[guess], T=G.opts[guess].t;
  const lines = {
    high:[`Αυτό το ξέρω σίγουρα! Είναι το ${L}, «${T}». Πήγαινε άφοβα.`,`Εύκολο! ${L}: «${T}». Είμαι 100% σίγουρος/η.`],
    mid:[`Χμμ… Νομίζω ότι είναι το ${L}, «${T}». Θα έλεγα 70% σίγουρος/η.`,`Μου θυμίζει το ${L}, «${T}», αλλά μη με κρεμάσεις.`],
    low:[`Ειλικρινά δεν ξέρω… Αν έπρεπε να μαντέψω, ${L}; Μην το παίξεις όμως μόνο για μένα.`,`Ωχ, δύσκολο. Ίσως ${L}, «${T}»… αλλά είναι καθαρή μαντεψιά.`]
  }[conf];
  // 45 real seconds on a ring clock, like on TV; you can hang up any time
  const CALL=45;
  const C=2*Math.PI*52;
  modal(`<div class="tvhead">Καλείς: ${esc(f.n)}</div>
    <div class="ring"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="52" class="track"/><circle cx="60" cy="60" r="52" class="left" id="ringArc"
      stroke-dasharray="${C}" stroke-dashoffset="0"/></svg><b id="pt">${CALL}</b></div>
    <div class="speech" id="sp">«${esc(f.n)}, έχεις ${CALL} δευτερόλεπτα…» <br><i>${esc(G.q.q)}</i></div>
    <button class="btn yes" data-close>Κλείσε τη γραμμή</button>`);
  const reply = lines[rnd(lines.length)], t0=Date.now();
  const pid = setInterval(()=>{ const el=$("#pt"); if(!el){ clearInterval(pid); return; }
    const left=Math.max(0, CALL-(Date.now()-t0)/1000), sec=Math.ceil(left);
    if(el.textContent!==String(sec)){ el.textContent=sec; if(sec>0) sfx.tick(sec<=10); }
    $("#ringArc").setAttribute("stroke-dashoffset", (C*(1-left/CALL)).toFixed(1));
    $("#ringArc").classList.toggle("low", left<=10);
    const gone=CALL-left;
    if(gone>6 && gone<12) $("#sp").textContent="…";   // time to read the question out
    if(gone>=12 && $("#sp").dataset.done!=="1"){ $("#sp").textContent=reply; $("#sp").dataset.done="1"; }
    if(left<=0){ clearInterval(pid); el.textContent="0"; $("#sp").insertAdjacentHTML("beforeend"," <i>(η γραμμή έκλεισε)</i>"); sfx.blip(); }
  }, 100);
}

// TV-style graphics: a lifeline "card" in the middle of the screen and a prize band.
function overlay(cls, html, ms){
  return new Promise(res=>{
    const o=document.createElement("div"); o.className="tvov "+cls; o.innerHTML=html; document.body.appendChild(o);
    setTimeout(()=>{ o.classList.add("out"); setTimeout(()=>{ o.remove(); res(); }, 350); }, ms);
  });
}
function lifelineCard(id, name){
  sfx.lifeline();
  const icon = $("#"+id).innerHTML;
  return overlay("llcard", `<div class="band"><div class="badge">${icon}</div><div class="lname">${name}</div></div>`, 1100);
}
function prizeBand(amount, safe){
  return overlay("prize"+(safe?" safe":""), `<div class="band"><small>${safe?"Εγγυημένο ποσό":"Σωστή απάντηση"}</small><b>${fmt(amount)}</b></div>`, 1900);
}

// Like on the show: after switching you can still say what you would have
// answered and see if it was right. It doesn't count either way.
async function swap(){
  if(!useLL("swap","llSwap")) return;
  G.swapPending=true; G.sel=-1; hideConfirm(); document.querySelectorAll(".ans").forEach(b=>b.classList.remove("sel")); saveGame();
  const q=G.q; await lifelineCard("llSwap","Αλλαγή ερώτησης"); if(G.q!==q) return;
  G.swapPending=false; G.sel=-1; hideConfirm(); G.swapMode=true;
  document.querySelectorAll(".ans").forEach(b=>b.classList.remove("sel"));
  $("#btnWalk").disabled=true;
  say("Τι θα απαντούσες; Δεν μετράει στο παιχνίδι.", "Παράλειψη", ()=>{ say(null); nextQuestion(true); });
}
function swapReveal(i){
  G.swapMode=false; G.locked=true;
  const okIdx=G.opts.findIndex(o=>o.ok), btns=[...document.querySelectorAll(".ans")];
  btns.forEach(b=>b.disabled=true);
  btns[okIdx].classList.add("ok");
  const right = i===okIdx;
  if(!right) btns[i].classList.add("bad");
  right ? sfx.ok() : sfx.bad();
  const t=storyOf(G.q);
  say((right ? "Θα ήταν σωστό! " : `Θα ήταν λάθος, η σωστή ήταν η ${LET[okIdx]}. `) + t, null, null, t?"story"+(right?"":" bad"):"");
  autoNext("Νέα ερώτηση", ()=>nextQuestion(true), Math.max(3500, readTime(t)+1500));
}

// After a right answer the game moves on by itself; the button skips the wait.
let autoTimer = null;
function autoNext(label, go, ms=3500){
  const b=$("#btnNext"); clearTimeout(autoTimer);
  b.textContent=label; b.classList.remove("auto"); void b.offsetWidth;
  b.style.setProperty("--t", ms+"ms"); b.classList.add("auto");
  const run=()=>{ if(autoRun!==run) return; autoRun=null; clearTimeout(autoTimer); autoTimer=null; b.classList.remove("auto"); go(); };
  b.onclick=run; autoTimer=setTimeout(run, ms);
  setTimeout(()=>{ if(autoTimer) autoRun=run; }, 900);   // a tap anywhere skips the wait (not straight away)
}
let autoRun=null;
document.querySelector("#game .main").addEventListener("pointerup", e=>{ if(autoRun && !e.target.closest(".topbar")) autoRun(); });

// modal
let modalReturn=null;
function modal(html, tv){ $("#modalBox").innerHTML=html; $("#modalBox").classList.toggle("tvbox", true);
  modalReturn=document.activeElement; $("#modal").classList.remove("hidden");
  document.querySelectorAll(".screen").forEach(s=>s.inert=true);
  document.querySelectorAll("[data-close]").forEach(b=>b.onclick=closeModal);
  const f=$("#modalBox").querySelector("button, input, [tabindex]"); if(f) f.focus({preventScroll:true}); }
function closeModal(){ $("#modal").classList.add("hidden"); document.querySelectorAll(".screen").forEach(s=>s.inert=false);
  if(G) G.paused=false; if(modalReturn && modalReturn.focus) modalReturn.focus({preventScroll:true}); modalReturn=null; }
const canClose = () => !$("#modalBox [data-f]") && !$("#modalBox #audOk.hidden");
document.addEventListener("keydown",e=>{ if(e.key==="Escape" && !$("#modal").classList.contains("hidden") && $("#modalBox [data-close]") && canClose()){ e.preventDefault(); closeModal(); } });

// progress: per-topic results, mistakes to review, best games
function showProgress(){
  const ts = store.get("tstats", {}), recs = store.get("records", []), nm = store.get("mistakes", []).length;
  const rows = TOPICS.map(t=>({t, r:(ts[t]||[0,0])[0], n:(ts[t]||[0,0])[1]})).filter(x=>x.n);
  const rated = rows.filter(x=>x.n>=5).sort((a,b)=>a.r/a.n-b.r/b.n);
  const weak = rated.length>1 ? rated[0].t : null, strong = rated.length>1 ? rated[rated.length-1].t : null;
  rows.sort((a,b)=>a.r/a.n-b.r/b.n || b.n-a.n);
  const pct = x => Math.round(100*x.r/x.n);
  const topics = rows.length ? rows.map(x=>`<div class="trow ${x.t===weak?"weak":x.t===strong?"strong":""}">
      <span class="tn">${x.t}${x.t===weak?'<span class="tag">θέλει δουλειά</span>':x.t===strong?'<span class="tag">δυνατό σου σημείο</span>':""}</span>
      <span class="tv">${x.r}/${x.n} · ${pct(x)}%</span><span class="tbar"><i style="width:${pct(x)}%"></i></span></div>`).join("")
    : `<p class="mnote">Παίξε μερικά παιχνίδια και εδώ θα δεις πού τα πας καλά και πού χάνεις.</p>`;
  const when = d => new Date(d).toLocaleDateString("el-GR",{day:"numeric",month:"short"});
  const records = recs.length ? `<table class="rec">${recs.map((r,i)=>`<tr><td>${i+1}</td><td class="amt">${fmt(r.a)}</td>
      <td>${r.n} σωστές</td><td>${mmss(r.s)}${r.tm?" ⏱":""}</td><td class="sm">${when(r.d)}</td></tr>`).join("")}</table>`
    : `<p class="mnote">Δεν υπάρχει ακόμα ολοκληρωμένο παιχνίδι.</p>`;
  modal(`<div class="tvhead">Η πρόοδός μου</div><div class="prog">
    <h3>Θέματα</h3>${topics}
    <h3>Τα 10 καλύτερα παιχνίδια</h3>${records}
    ${recs.some(r=>r.tm)?'<p class="mnote">⏱ = με χρονόμετρο</p>':""}</div>
    <div class="tvrow"><button class="btn yes" id="pWrong" ${nm?"":"disabled"}>Επανάληψη λαθών (${num(nm)})</button><button class="btn no" data-close>Κλείσιμο</button></div>
    ${rows.length||recs.length?'<button class="linkbtn" id="pReset">Μηδενισμός στατιστικών</button>':""}`);
  const w=$("#pWrong"); if(w) w.onclick=()=>{ closeModal(); studyF="wrong";
    document.querySelectorAll("#studyChips .chip").forEach(x=>x.classList.toggle("on",x.dataset.f==="wrong")); renderStudy(); show("study"); };
  const r=$("#pReset"); if(r) r.onclick=()=>{
    if(r.dataset.sure){ ["tstats","records","mistakes"].forEach(k=>{ try{ localStorage.removeItem("wwtbam_"+k); }catch(e){} }); closeModal(); showProgress(); }
    else { r.dataset.sure=1; r.textContent="Σίγουρα; Πάτα ξανά για μηδενισμό"; } };
}

// study mode
const fold = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/ς/g,"σ");
let studyF="all", revealAll=false, studyT=null;
function renderStudy(){
  const lv = +$("#studyLevel").value, tp = $("#studyTopic").value, term = fold($("#studySearch").value.trim());
  const wrong = studyF==="wrong";
  const base = wrong ? mistakes() : QUESTIONS.filter(q=>studyF==="all"||q.c===studyF);
  let list = base.filter(q=>(!lv||q.d===lv) && (tp===""||q.t===+tp) &&
    (!term || (q.f ||= fold(q.q+" "+q.a.join(" "))).includes(term)));
  if(!wrong) list = list.slice().sort((a,b)=>a.d-b.d);       // mistakes stay newest first
  $("#chipWrong").textContent = `Τα λάθη μου (${num(store.get("mistakes",[]).length)})`;
  $("#studyCount").textContent = num(list.length) + (list.length===1?" ερώτηση":" ερωτήσεις");
  const dn = l => `Επίπεδο ${l} · ${fmt(PRIZES[l-1])}`;
  if(wrong && !list.length){ $("#studyList").innerHTML = `<p class="mnote c">${store.get("mistakes",[]).length ? "Κανένα λάθος με αυτά τα φίλτρα." : "Δεν έχεις λάθη για επανάληψη. Όσες ερωτήσεις απαντάς λάθος στο παιχνίδι μπαίνουν εδώ."}</p>`; return; }
  $("#studyList").innerHTML = list.map(q=>`<div class="ritem ${revealAll?"":"hideans"}" data-h="${q.h}"><div class="rl">${TOPICS[q.t]} · ${CAT[q.c]} · ${dn(q.d)}</div>
    <div class="rq">${esc(q.q)}</div><div class="rl" style="margin-top:4px">${shuffle(q.a.slice()).map(esc).join(" · ")}</div>
    <div class="ra"><svg class="ic" viewBox="0 0 24 24"><path d="M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4z"/></svg>${esc(q.a[0])}</div><div class="re">${esc(q.s||q.e||"")}</div><button class="show">Δείξε απάντηση</button>${wrong?`<button class="chip learned" title="Βγαίνει από τα λάθη μου">Το έμαθα</button>`:""}</div>`).join("");
  document.querySelectorAll("#studyList .show").forEach(b=>b.onclick=()=>b.parentElement.classList.remove("hideans"));
  document.querySelectorAll("#studyList .learned").forEach(b=>b.onclick=()=>{
    const h=b.parentElement.dataset.h; store.set("mistakes", store.get("mistakes",[]).filter(x=>x!==h)); renderStudy(); });
  $("#btnRevealAll").textContent = revealAll ? "Απόκρυψη απαντήσεων" : "Εμφάνιση απαντήσεων";
}

// events
document.querySelectorAll(".mode").forEach(b=>b.onclick=()=>{ mode=b.dataset.m; store.set("mode",mode); renderHome(); });
$("#swSound").onclick=()=>{ sound=!sound; store.set("sound",sound); renderHome(); };
// TV: there is no reliable way to "send" a web page to every TV, so we use the
// device's own screen mirroring / casting and switch to a layout made for a big screen.
let tvMode = store.get("tv", false) || /[?&]tv=1/.test(location.search);
function applyTV(){ document.body.classList.toggle("tv", tvMode); }
applyTV();
$("#btnTV").onclick=()=>{
  const ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua) || (navigator.platform==="MacIntel" && navigator.maxTouchPoints>1), android=/Android/.test(ua);
  const how = ios ? `<ol><li>Άνοιξε το <b>Κέντρο ελέγχου</b> (σύρε από πάνω δεξιά).</li><li>Πάτα <b>Αντικατοπτρισμός οθόνης</b> και διάλεξε Apple TV ή τηλεόραση με AirPlay.</li><li>Γύρισε το κινητό <b>οριζόντια</b>.</li></ol>`
    : android ? `<ol><li>Σύρε από πάνω για τις <b>γρήγορες ρυθμίσεις</b>.</li><li>Πάτα <b>Μετάδοση οθόνης</b> (ή Smart View / Screen Cast) και διάλεξε την τηλεόραση.</li><li>Γύρισε το κινητό <b>οριζόντια</b>.</li></ol>`
    : `<ol><li>Στον Chrome ή στον Edge: μενού <b>⋮</b> → <b>Μετάδοση…</b> και διάλεξε Chromecast ή smart TV. Ή σύνδεσε την τηλεόραση με καλώδιο HDMI.</li><li>Πάτα <b>Πλήρης οθόνη</b> παρακάτω.</li></ol>`;
  modal(`<div class="tvhead">Στην τηλεόραση</div>
    <div class="tvhelp">${how}Η <b>Λειτουργία TV</b> βάζει τις απαντήσεις σε δύο στήλες, δείχνει πάντα τη σκάλα με τα ποσά και μεγαλώνει τα γράμματα για να διαβάζονται από τον καναπέ.</div>
    <div class="row"><span>Λειτουργία TV</span><button class="switch ${tvMode?"on":""}" id="swTV" aria-label="Λειτουργία TV"></button></div>
    <div class="tvrow">${document.fullscreenEnabled?`<button class="btn yes" id="btnFS">Πλήρης οθόνη</button>`:""}</div>
    <div class="tvsep">Κινητό ή tablet ως χειριστήριο</div>
    <div class="tvhelp">Άνοιξε το παιχνίδι στην τηλεόραση, στον υπολογιστή που είναι συνδεδεμένος με αυτήν ή σε μια καρτέλα που μεταδίδεις. Πάτα <b>Σύνδεση χειριστηρίου</b> και σκάναρε τον κωδικό με το κινητό.</div>
    <div class="tvrow"><button class="btn yes" id="btnHostRemote">Σύνδεση χειριστηρίου</button><button class="btn no" id="btnBeRemote">Αυτό είναι το χειριστήριο</button></div>
    <div class="tvrow"><button class="btn no" data-close>Κλείσιμο</button></div>`);
  $("#btnHostRemote").onclick=()=>remoteHost();
  $("#btnBeRemote").onclick=()=>{ $("#modalBox").innerHTML=`<div class="tvhead">Χειριστήριο</div>
    <div class="tvhelp">Γράψε τον κωδικό που δείχνει η τηλεόραση.</div>
    <input id="rcode" class="codein" maxlength="5" autocomplete="off" inputmode="numeric" pattern="[0-9]*" placeholder="00000">
    <div class="tvrow"><button class="btn yes" id="rgo">Σύνδεση</button><button class="btn no" data-close>Άκυρο</button></div>`;
    document.querySelectorAll("[data-close]").forEach(b=>b.onclick=closeModal);
    $("#rgo").onclick=()=>{ const c=$("#rcode").value.replace(/\D/g,""); if(c.length===5){ closeModal(); remoteClient(c); } };
    $("#rcode").focus(); };
  $("#swTV").onclick=e=>{ tvMode=!tvMode; store.set("tv",tvMode); applyTV(); e.target.classList.toggle("on",tvMode); };
  const fs=$("#btnFS"); if(fs) fs.onclick=()=>{ document.documentElement.requestFullscreen().catch(()=>{}); if(!tvMode){ tvMode=true; store.set("tv",true); applyTV(); } closeModal(); };
};
// ---------------------------------------------------------------------------
// Phone as a remote. The TV page and the phone talk directly over WebRTC
// (PeerJS, using its free public broker only to find each other). The TV runs
// the game; the phone gets a simple picture of what is on screen and sends
// back which button was pressed.
const RTC_PREFIX = "wwtbam-tv-";
const loadScript = src => new Promise((ok, bad)=>{ if(document.querySelector(`script[src="${src}"]`)) return ok();
  const sc=document.createElement("script"); sc.src=src; sc.onload=ok; sc.onerror=bad; document.head.appendChild(sc); });
const PEERJS = "https://cdn.jsdelivr.net/npm/peerjs@1.4.7/dist/peerjs.min.js";   // 1.4.x still runs on older TV browsers
const QRLIB = "https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js";
let rtc = {peer:null, conn:null, code:"", obs:null, timer:null};

async function remoteHost(){
  try{ ac(); }catch(e){}                         // unlock sound on the TV with this click
  tvMode=true; store.set("tv",true); applyTV();
  const code=String(10000+rnd(90000)), id=RTC_PREFIX+code;
  const url=location.origin+location.pathname+"?remote="+code;
  // show the code straight away; the connection is set up behind it
  $("#modalBox").innerHTML=`<div class="tvhead">Σύνδεση χειριστηρίου</div>
    <div class="qr" id="qrBox"></div>
    <div class="tvhelp" style="text-align:center">Σκάναρε με την κάμερα του κινητού<br>ή γράψε τον κωδικό <b class="code">${code}</b></div>
    <div class="tvnote" id="rtcStat">Ετοιμάζω τη σύνδεση…</div>
    <div class="tvrow"><button class="btn no" data-close>Κλείσιμο</button></div>`;
  document.querySelectorAll("[data-close]").forEach(b=>b.onclick=closeModal);
  const stat=t=>{ const e=$("#rtcStat"); if(e) e.textContent=t; };
  loadScript(QRLIB).then(()=>{ const q=qrcode(0,"M"); q.addData(url); q.make(); const box=$("#qrBox"); if(box) box.innerHTML=q.createSvgTag({cellSize:6, margin:2, scalable:true}); })
    .catch(()=>{ const box=$("#qrBox"); if(box) box.remove(); });
  if(!window.RTCPeerConnection){ stat("Ο browser αυτής της συσκευής δεν υποστηρίζει απευθείας σύνδεση (WebRTC)."); return; }
  try{ await loadScript(PEERJS); }catch(e){ stat("Δεν φόρτωσε η σύνδεση. Έλεγξε το ίντερνετ."); return; }
  if(typeof Peer!=="function"){ stat("Ο browser αυτής της συσκευής είναι πολύ παλιός για τη σύνδεση."); return; }
  if(rtc.peer) try{ rtc.peer.destroy(); }catch(e){}
  try{ rtc.peer=new Peer(id); }catch(e){ stat("Πρόβλημα σύνδεσης: "+e.message); return; }
  rtc.code=code;
  const slow=setTimeout(()=>stat("Η σύνδεση αργεί… Έλεγξε ότι η συσκευή έχει ίντερνετ."), 12000);
  rtc.peer.on("open",()=>{ clearTimeout(slow); stat("Έτοιμο. Περιμένω το κινητό…"); });
  rtc.peer.on("error",e=>{ clearTimeout(slow); stat("Πρόβλημα σύνδεσης ("+(e.type||"σφάλμα")+"). Δοκίμασε ξανά."); });
  rtc.peer.on("connection",c=>{
    if(rtc.conn) try{ rtc.conn.close(); }catch(e){}
    rtc.conn=c;
    c.on("open",()=>{ closeModal(); toast("Το χειριστήριο συνδέθηκε"); watchScreen(); sendSnap(); });
    c.on("data",d=>{ if(d && d.click){ const el=document.querySelector('[data-rid="'+d.click+'"]'); if(el && !el.disabled) el.click(); } });
    c.on("close",()=>toast("Το χειριστήριο αποσυνδέθηκε"));
  });
}

function toast(t){ const d=document.createElement("div"); d.className="toast"; d.textContent=t; document.body.appendChild(d); setTimeout(()=>d.remove(),2600); }

// what the phone needs to draw: visible text and the buttons it may press
let ridN=0;
const rid = el => el.dataset.rid || (el.dataset.rid = "r"+(++ridN));
const shown = el => el && el.getClientRects().length>0 && !el.closest(".hidden");   // offsetParent is null for fixed elements
function snapshot(){
  const scr=["home","game","end","study"].find(id=>!$("#"+id).classList.contains("hidden"));
  const st={scr};
  const cel=$("#celebrate"); if(cel){ st.win={t:cel.querySelector(".camt").textContent, go:cel.classList.contains("done")?rid(cel.querySelector(".cgo")):null}; return st; }
  if(!$("#modal").classList.contains("hidden")){
    const box=$("#modalBox");
    st.modal={title:(box.querySelector(".tvhead")||{}).textContent||"",
      text:[...box.querySelectorAll(".speech,.tvnote,p,#pt")].filter(shown).map(e=>e.textContent.trim()).join(" · "),
      bars:[...box.querySelectorAll(".bar span")].map(e=>e.textContent),
      btns:[...box.querySelectorAll("button")].filter(b=>shown(b) && !b.closest(".row")).map(b=>({id:rid(b), t:b.innerText.trim().replace(/\s+/g," ")}))};
  }
  if(scr==="game"){
    st.num=$("#qNum").textContent; st.q=$("#qText").textContent;
    st.ans=[...document.querySelectorAll(".ans")].map((b,i)=>({id:rid(b), l:LET[i], t:b.querySelector("span:last-child").textContent,
      c:["gone","sel","ok","bad"].filter(k=>b.classList.contains(k)).join(" "), d:b.disabled}));
    st.ll=["ll5050","llAud","llPhone","llSwap"].map(id=>{ const b=$("#"+id); return {id:rid(b), n:b.parentElement.querySelector("span").textContent, used:b.classList.contains("used")}; });
    if(shown($("#confirm"))) st.confirm={yes:rid($("#btnYes")), no:rid($("#btnNo"))};
    if($("#btnNext").classList.contains("auto")) st.after={next:rid($("#btnNext")), label:$("#btnNext").textContent};
    if(shown($("#hostTip"))) st.tip={t:$("#hostTip span").textContent, b:shown($("#tipBtn"))?{id:rid($("#tipBtn")), t:$("#tipBtn").textContent}:null};
    st.walk=$("#btnWalk").disabled ? null : rid($("#btnWalk"));
  } else if(scr==="home"){ st.start=rid($("#btnStart")); }
  else if(scr==="end"){ st.title=($("#end h2,#end .win")||{}).textContent||""; st.btns=[...document.querySelectorAll("#end button")].filter(shown).map(b=>({id:rid(b), t:b.innerText.trim()})); }
  return st;
}
function sendSnap(){
  const st=snapshot();
  if(rtc.conn && rtc.conn.open) try{ rtc.conn.send(st); }catch(e){}
  if(castRx) try{ castRx.sendCustomMessage(CAST_NS, undefined, st); }catch(e){}
}
function watchScreen(){
  if(rtc.obs) return;
  rtc.obs=new MutationObserver(()=>{ clearTimeout(rtc.timer); rtc.timer=setTimeout(sendSnap,120); });
  rtc.obs.observe(document.body,{subtree:true, childList:true, characterData:true, attributes:true, attributeFilter:["class","disabled"]});
}

// ---------------------------------------------------------------------------
// Chromecast (Google Cast): the phone casts the game to the TV like YouTube does.
// The TV loads this page as a Cast receiver (?cast=1) and runs the game; the phone
// becomes the remote, using the same picture/click messages as above.
// CAST_APP_ID comes from the Google Cast SDK Developer Console (custom receiver
// with URL https://wwtbam.github.io/?cast=1). Leave it empty to hide the button.
const CAST_APP_ID = "";
const CAST_NS = "urn:x-cast:io.github.wwtbam";
let castRx = null;

// TV side
if(/[?&]cast=1/.test(location.search)){
  tvMode=true; applyTV(); document.body.classList.add("castrx");
  loadScript("https://www.gstatic.com/cast/sdk/libs/caf_receiver/v3/cast_receiver_framework.js").then(()=>{
    const ctx=cast.framework.CastReceiverContext.getInstance();
    ctx.addCustomMessageListener(CAST_NS, ev=>{
      const d=ev.data||{};
      if(d.hello) sendSnap();
      if(d.click){ const el=document.querySelector('[data-rid="'+d.click+'"]'); if(el && !el.disabled) el.click(); }
    });
    ctx.addEventListener(cast.framework.system.EventType.SENDER_CONNECTED, ()=>setTimeout(sendSnap, 300));
    const opts=new cast.framework.CastReceiverOptions(); opts.disableIdleTimeout=true; opts.maxInactivity=3600;
    opts.customNamespaces={[CAST_NS]: cast.framework.system.MessageType.JSON};
    ctx.start(opts); castRx=ctx; watchScreen();
  }).catch(()=>{});
}

// phone side
function castInit(){
  if(!CAST_APP_ID || /[?&]cast=1/.test(location.search)) return;
  window.__onGCastApiAvailable = ok=>{
    if(!ok || !window.cast || !cast.framework) return;
    const cc=cast.framework.CastContext.getInstance();
    cc.setOptions({receiverApplicationId:CAST_APP_ID, autoJoinPolicy:chrome.cast.AutoJoinPolicy.ORIGIN_SCOPED});
    $("#castRow").classList.remove("hidden");
    $("#castRow").onclick=e=>{ if(e.target.tagName!=="GOOGLE-CAST-LAUNCHER") cc.requestSession().catch(()=>{}); };
    let ui=null;
    cc.addEventListener(cast.framework.CastContextEventType.SESSION_STATE_CHANGED, ev=>{
      const S=cast.framework.SessionState;
      if(ev.sessionState===S.SESSION_STARTED || ev.sessionState===S.SESSION_RESUMED){
        const ses=cc.getCurrentSession(), send=x=>ses.sendMessage(CAST_NS, x).catch(()=>{});
        ui=openRemoteUI("Στην τηλεόραση", ()=>cc.endCurrentSession(true));
        ses.addMessageListener(CAST_NS, (ns,msg)=>{ try{ drawRemote(typeof msg==="string"?JSON.parse(msg):msg, send); }catch(e){} });
        send({hello:1});
      }
      if(ev.sessionState===S.SESSION_ENDED && ui){ ui.remove(); ui=null; keepAwake(false); }
    });
  };
  loadScript("https://www.gstatic.com/cv/js/sender/v1/cast_sender.js?loadCastFramework=1").catch(()=>{});
}
function openRemoteUI(status, onStop){
  const ui=document.createElement("div"); ui.id="remote"; document.body.appendChild(ui);
  ui.innerHTML=`<div class="rhead"><b>Εκατομμυριούχος</b><span id="rstat">${status}</span>${onStop?`<button class="rbtn rstop" id="rstop">Τέλος μετάδοσης</button>`:""}</div>
    <div id="rbody"><p class="rwait">Συνδέομαι με την τηλεόραση…</p></div>`;
  if(onStop) $("#rstop").onclick=onStop;
  keepAwake(true);
  return ui;
}
castInit();

// the phone side (PeerJS)
async function remoteClient(code){
  const id=RTC_PREFIX+code;
  const ui=openRemoteUI("Σύνδεση…");
  try{ await loadScript(PEERJS); }catch(e){ $("#rbody").innerHTML=`<p class="rwait">Δεν φόρτωσε η σύνδεση. Έλεγξε το ίντερνετ.</p>`; return; }
  const peer=new Peer(), send=x=>{ try{ conn.send(x); }catch(e){} };
  let conn=null;
  const fail=msg=>{ $("#rstat").textContent="Εκτός σύνδεσης";
    $("#rbody").innerHTML=`<p class="rwait">${msg}</p><button class="big" id="rretry">Ξανά σύνδεση</button>`;
    $("#rretry").onclick=()=>{ ui.remove(); try{ peer.destroy(); }catch(e){} remoteClient(code); }; };
  peer.on("open",()=>{
    conn=peer.connect(id,{reliable:true});
    conn.on("open",()=>{ $("#rstat").textContent="Συνδεδεμένο"; if(navigator.vibrate) navigator.vibrate(40); });
    conn.on("data",st=>drawRemote(st, send));
    conn.on("close",()=>fail("Η σύνδεση με την τηλεόραση έκλεισε."));
  });
  peer.on("error",e=>fail(e.type==="peer-unavailable" ? "Δεν βρέθηκε τηλεόραση με αυτόν τον κωδικό." : "Πρόβλημα σύνδεσης."));
}
function drawRemote(st, send){
  const b=(id,html,cls="")=>id?`<button class="${cls}" data-r="${id}">${html}</button>`:"";
  let h="";
  if(st.win) h=`<div class="rwin">${esc(st.win.t)}</div>${b(st.win.go,"Συνέχεια","rbig")}`;
  else if(st.modal) h=`<div class="rtitle">${esc(st.modal.title)}</div>${st.modal.bars.some(x=>x)?`<div class="rbars">${st.modal.bars.map((x,i)=>`<span><b>${LET[i]}</b>${esc(x)}</span>`).join("")}</div>`:""}
      ${st.modal.text?`<p class="rtext">${esc(st.modal.text)}</p>`:""}<div class="rbtns">${st.modal.btns.map(x=>b(x.id,esc(x.t),"rbtn")).join("")}</div>`;
  else if(st.scr==="game"){
    h=`<div class="rnum">${esc(st.num)}</div>${st.tip?`<div class="rtip">${esc(st.tip.t)}${st.tip.b?b(st.tip.b.id,esc(st.tip.b.t),"rbtn"):""}</div>`:""}<div class="rq">${esc(st.q)}</div>
      <div class="rans">${st.ans.map(a=>b(a.id,`<i>${a.l}</i>${esc(a.t)}`,"ra "+a.c)).join("")}</div>`;
    if(st.confirm) h+=`<div class="rconf">Τελική απάντηση;${b(st.confirm.yes,"Κλείδωσε","rbig")}${b(st.confirm.no,"Άκυρο","rbtn")}</div>`;
    else if(st.after) h+=b(st.after.next,esc(st.after.label),"rbig");
    else h+=`<div class="rll">${st.ll.map(l=>b(l.used?null:l.id,esc(l.n),"rbtn")||`<span class="rused">${esc(l.n)}</span>`).join("")}</div>${b(st.walk,"Αποχωρώ","rbtn rwalk")}`;
  }
  else if(st.scr==="home") h=`<p class="rwait">Έτοιμοι;</p>${b(st.start,"Ξεκίνα το παιχνίδι","rbig")}`;
  else if(st.scr==="end") h=`<div class="rtitle">${esc(st.title)}</div><div class="rbtns">${st.btns.map(x=>b(x.id,esc(x.t),"rbtn")).join("")}</div>`;
  else h=`<p class="rwait">Δες την τηλεόραση</p>`;
  const body=$("#rbody"); body.innerHTML=h;
  body.querySelectorAll("[data-r]").forEach(x=>x.onclick=()=>{ send({click:x.dataset.r}); if(navigator.vibrate) navigator.vibrate(15); });
}
{ const m=location.search.match(/[?&]remote=(\d{5})/); if(m) setTimeout(()=>remoteClient(m[1]), 300);
  // wwtbam.github.io/?host=1 opens straight to the QR code (handy on a TV browser)
  if(/[?&]host=1/.test(location.search)) setTimeout(()=>{ modal(""); remoteHost(); }, 1700); }

$("#vol").value=store.get("vol",55);
$("#vol").oninput=e=>{ store.set("vol",+e.target.value); try{ ac(); }catch(x){} setVolume(+e.target.value); };
$("#vol").onchange=()=>sfx.ok();
$("#bass").value=store.get("bass",80);
$("#bass").oninput=e=>{ store.set("bass",+e.target.value); try{ ac(); }catch(x){} setBass(+e.target.value); };
$("#bass").onchange=()=>sfx.bad();
$("#swMusic").onclick=()=>{ musicOn=!musicOn; store.set("music",musicOn); renderHome(); if(!musicOn) music.stop(); };
$("#btnStart").onclick=startGame;
$("#btnResume").onclick=resumeGame;
$("#swHaptics").onclick=()=>{ store.set("haptics", !store.get("haptics",true)); renderHome(); buzz(15); };
$("#swTimer").onclick=()=>{ useTimer=!useTimer; store.set("timer", useTimer); renderHome(); };
$("#btnProgress").onclick=showProgress;
const applyFz=v=>document.documentElement.style.setProperty("--fz", v/100);
$("#fz").value=store.get("fz",100); applyFz($("#fz").value);
$("#fz").oninput=e=>{ store.set("fz",+e.target.value); applyFz(+e.target.value); };
$("#btnAgain").onclick=startGame;
$("#btnHome").onclick=()=>{ renderHome(); show("home"); };
$("#btnStudy").onclick=()=>{ renderStudy(); show("study"); };
$("#btnStudyBack").onclick=()=>{ renderHome(); show("home"); };
$("#studyLevel").innerHTML = '<option value="0">Όλα τα επίπεδα</option>' + PRIZES.map((p,i)=>`<option value="${i+1}">Επίπεδο ${i+1} (${fmt(p)})</option>`).join("");
$("#studyLevel").onchange=renderStudy;
$("#studyTopic").innerHTML = '<option value="">Όλα τα θέματα</option>' + TOPICS.map((t,i)=>`<option value="${i}">${t}</option>`).join("");
$("#studyTopic").onchange=renderStudy;
let st_t; $("#studySearch").oninput=()=>{ clearTimeout(st_t); st_t=setTimeout(renderStudy,200); };
$("#btnRevealAll").onclick=()=>{ revealAll=!revealAll; renderStudy(); };
document.querySelectorAll("#studyChips .chip").forEach(c=>c.onclick=()=>{ studyF=c.dataset.f;
  document.querySelectorAll("#studyChips .chip").forEach(x=>x.classList.toggle("on",x===c)); renderStudy(); });
$("#answers").addEventListener("click",e=>{ const b=e.target.closest(".ans"); if(b && !b.disabled) choose(+b.dataset.i); });
$("#btnYes").onclick=lockIn;
$("#btnNo").onclick=()=>{ G.sel=-1; hideConfirm(); document.querySelectorAll(".ans").forEach(b=>b.classList.remove("sel")); };
$("#ll5050").onclick=fifty; $("#llAud").onclick=audience; $("#llPhone").onclick=phone; $("#llSwap").onclick=swap;
const ladderOpen=on=>{ $("#ladder").classList.toggle("open",on); $("#ladderBack").classList.toggle("on",on); };
$("#btnLadder").onclick=()=>ladderOpen(!$("#ladder").classList.contains("open"));
$("#ladder").onclick=()=>{ if(window.innerWidth<=900) ladderOpen(false); };
$("#ladderBack").onclick=()=>ladderOpen(false);
$("#btnWalk").onclick=()=>{
  if(G.locked || !G.lvl) return; G.paused=true;
  modal(`<div class="tvhead">Αποχωρείς;</div><p class="mtext">Φεύγεις με <b>${fmt(PRIZES[G.lvl-1])}</b>.</p>
    <div class="tvrow"><button class="btn yes" id="wYes">Ναι, αποχωρώ</button><button class="btn no" data-close>Συνεχίζω</button></div>`);
  $("#wYes").onclick=()=>{ closeModal(); G.locked=true; hideConfirm(); $("#btnWalk").disabled=true; say(null);
    G.log.push({q:G.q, sel:null, right:true, lvl:G.lvl, walked:true});
    const okIdx=G.opts.findIndex(o=>o.ok); document.querySelectorAll(".ans")[okIdx].classList.add("ok");
    setTimeout(()=>endGame("walk"),1300); };
};
$("#modal").onclick=e=>{ if(e.target.id==="modal" && canClose()) closeModal(); };
document.addEventListener("keydown",e=>{
  if(e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || $("#game").classList.contains("hidden") || !$("#modal").classList.contains("hidden")) return;
  const map={"1":0,"2":1,"3":2,"4":3,"a":0,"b":1,"c":2,"d":3,"α":0,"β":1,"γ":2,"δ":3};
  const k=e.key.toLowerCase();
  if(k in map) choose(map[k]);
  else if(e.key==="Enter"){ if(!$("#confirm").classList.contains("hidden")) lockIn(); else if(autoRun) autoRun(); }
  else if(e.key==="Escape") $("#btnNo").click();
});

renderHome();
// app shortcuts (long-press on the icon): ?go=resume | new | study
{ const go=new URLSearchParams(location.search).get("go");
  if(go){ history.replaceState(null,"",location.pathname);
    if(go==="resume") resumeGame(); else if(go==="new") startGame(); else if(go==="study"){ renderStudy(); show("study"); } } }
})();
