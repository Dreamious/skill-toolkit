/* Stickman engine. Deterministic: everything is a function of time t (seconds).
   Markup:  <div class="stick" style="left:40%;top:20%;height:55%"
                 data-poses="idle@0 point@1.2 shrug@3.4"
                 data-faces="neutral@0 happy@3.4"
                 data-move="0,0@0 300,0@2.5"  data-flip  data-talk  data-color="#111"
                 data-accent="#e4572e" data-head="outline|filled" data-acc="glasses hair cap tie bow longhair beard"></div>
   Line thickness comes from the CSS variable --stroke-w (default 7).
   Times are seconds RELATIVE TO THE SCENE START. Moves are in px of the frame.
   Pose 'sit' needs a chair/bench prop under the hips. Poses: idle, wave, point, pointL, think, shrug, present, celebrate, sad, walk, run, jump, sit, scared, facepalm
   Faces: neutral, happy, sad, surprised, angry, smug
*/
(function(){
  // joint angles in degrees. 0 = limb hanging straight down.
  // lUA/rUA upper arms, lFA/rFA forearms (relative), lTh/rTh thighs, lSh/rSh shins (relative),
  // tilt = torso lean, head = head tilt, y = body drop in rig units (crouch/sit)
  const P = {
    idle:     {lUA:14, lFA:6,   rUA:-14, rFA:-6,  lTh:8,  lSh:0,  rTh:-8, rSh:0,  tilt:0,  head:0,  y:0},
    wave:     {lUA:14, lFA:6,   rUA:-128,rFA:-30, lTh:8,  lSh:0,  rTh:-8, rSh:0,  tilt:-3, head:-5, y:0},
    point:    {lUA:14, lFA:6,   rUA:-95, rFA:-5,  lTh:8,  lSh:0,  rTh:-12,rSh:0,  tilt:-4, head:-6, y:0},
    pointL:   {lUA:95, lFA:5,   rUA:-14, rFA:-6,  lTh:12, lSh:0,  rTh:-8, rSh:0,  tilt:4,  head:6,  y:0},
    think:    {lUA:14, lFA:6,   rUA:-12, rFA:-152,lTh:6,  lSh:0,  rTh:-6, rSh:0,  tilt:0,  head:10, y:0},
    shrug:    {lUA:50, lFA:85,  rUA:-50, rFA:-85, lTh:10, lSh:0,  rTh:-10,rSh:0,  tilt:0,  head:-8, y:0},
    present:  {lUA:60, lFA:25,  rUA:-60, rFA:-25, lTh:12, lSh:0,  rTh:-12,rSh:0,  tilt:0,  head:0,  y:0},
    celebrate:{lUA:128,lFA:22,  rUA:-128,rFA:-22, lTh:14, lSh:0,  rTh:-14,rSh:0,  tilt:0,  head:-10,y:0},
    sad:      {lUA:6,  lFA:2,   rUA:-6,  rFA:-2,  lTh:4,  lSh:0,  rTh:-4, rSh:0,  tilt:4,  head:12, y:4},
    walk:     {lUA:0,  lFA:-15, rUA:0,   rFA:-15, lTh:0,  lSh:0,  rTh:0,  rSh:0,  tilt:-4, head:0,  y:0},
    run:      {lUA:0,  lFA:-80, rUA:0,   rFA:-80, lTh:0,  lSh:0,  rTh:0,  rSh:0,  tilt:-12,head:-4, y:4},
    jump:     {lUA:128,lFA:22,  rUA:-128,rFA:-22, lTh:30, lSh:-50,rTh:-30,rSh:50, tilt:0,  head:-8, y:0},
    sit:      {lUA:20, lFA:-60, rUA:-20, rFA:60,  lTh:-75,lSh:75, rTh:-88,rSh:88, tilt:0,  head:0,  y:50},
    scared:   {lUA:120,lFA:60,  rUA:-120,rFA:-60, lTh:18, lSh:-20,rTh:-18,rSh:20, tilt:6,  head:8,  y:8},
    facepalm: {lUA:14, lFA:6,   rUA:-20, rFA:-160,lTh:8,  lSh:0,  rTh:-8, rSh:0,  tilt:6,  head:18, y:0}
  };
  const KEYS = Object.keys(P.idle);
  const FACES = {
    neutral:  {mouth:"M-8,14 Q0,17 8,14", brows:0},
    happy:    {mouth:"M-11,10 Q0,24 11,10", brows:-2},
    sad:      {mouth:"M-10,18 Q0,8 10,18", brows:4},
    surprised:{mouth:"M0,9 a6,7 0 1,0 0.01,0", brows:-6},
    angry:    {mouth:"M-10,17 Q0,11 10,17", brows:6, angry:true},
    smug:     {mouth:"M-9,15 Q4,19 11,10", brows:-1}
  };
  const TRANS = 0.35;                               // seconds to blend between poses
  const ease = x => x<0?0:x>1?1:x*x*(3-2*x);
  const parse = (s, val) => (s||"").trim().split(/\s+/).filter(Boolean).map(tok=>{
    const [v,at] = tok.split("@"); return {v:val(v), at:parseFloat(at||"0")};
  }).sort((a,b)=>a.at-b.at);

  const NS="http://www.w3.org/2000/svg";
  function el(tag, attrs, parent){ const e=document.createElementNS(NS,tag);
    for(const k in attrs) e.setAttribute(k,attrs[k]); if(parent) parent.appendChild(e); return e; }

  // rig in a 200 x 320 box; hip at (100,190), shoulders at (100,110), head centre (100,72)
  function build(host){
    const color = host.dataset.color || "var(--stroke,#141414)";
    const accent = host.dataset.accent || "var(--c1,#e4572e)";
    const acc = (host.dataset.acc||"").split(/\s+/).filter(Boolean);
    const filledHead = host.dataset.head === "filled";
    const svg = el("svg",{viewBox:"0 0 200 320",class:"sm-svg"});
    svg.style.overflow="visible";
    const root = el("g",{fill:"none",stroke:color,"stroke-width":"var(--stroke-w,7)","stroke-linecap":"round","stroke-linejoin":"round",filter:"url(#rough)"},svg);
    const flip = el("g",{},root);
    const body = el("g",{},flip);                          // drops for crouch/sit, bobs for walk
    const torso = el("g",{},body);                         // rotates around hip
    el("line",{x1:100,y1:190,x2:100,y2:110},torso);
    if(acc.includes("tie")) el("path",{d:"M100,112 L93,122 L100,162 L107,122 Z",fill:accent,"stroke-width":4},torso);
    const headG = el("g",{},torso);
    if(acc.includes("longhair")) el("path",{d:"M70,82 Q62,30 100,36 Q138,30 130,82 L134,112 M70,82 L66,112",fill:"none"},headG);
    el("circle",{cx:100,cy:72,r:30,fill:filledHead?color:(host.dataset.fill||"var(--paper,#fff)")},headG);
    const ink = filledHead ? (host.dataset.fill||"var(--paper,#fff)") : color;   // face lines contrast with the head
    const face = el("g",{transform:"translate(100,72)","stroke-width":"4.5",stroke:ink},headG);
    const eyes = [el("circle",{cx:-10,cy:-4,r:3.2,fill:ink,stroke:"none"},face), el("circle",{cx:10,cy:-4,r:3.2,fill:ink,stroke:"none"},face)];
    const browL = el("line",{x1:-16,y1:-14,x2:-5,y2:-14},face), browR = el("line",{x1:5,y1:-14,x2:16,y2:-14},face);
    const mouth = el("path",{d:FACES.neutral.mouth},face);
    // accessories, drawn around the head centre (0,0), radius 30
    const ag = el("g",{transform:"translate(100,72)"},headG);
    if(acc.includes("glasses")){ el("circle",{cx:-11,cy:-4,r:9,"stroke-width":4,stroke:ink},ag); el("circle",{cx:11,cy:-4,r:9,"stroke-width":4,stroke:ink},ag); el("line",{x1:-2,y1:-5,x2:2,y2:-5,"stroke-width":4,stroke:ink},ag); }
    if(acc.includes("hair")) el("path",{d:"M-27,-14 L-22,-36 L-11,-24 L-2,-40 L8,-25 L19,-37 L26,-15"},ag);
    if(acc.includes("cap")){ el("path",{d:"M-30,-12 Q-28,-46 0,-44 Q28,-46 30,-12 Z",fill:accent},ag); el("path",{d:"M24,-13 L52,-9"},ag); }
    if(acc.includes("bow")) el("path",{d:"M14,-30 L30,-42 L30,-22 Z M14,-30 L0,-44 L-2,-24 Z",fill:accent},ag);
    if(acc.includes("beard")) el("path",{d:"M-22,8 Q-18,34 0,36 Q18,34 22,8",fill:"none",stroke:ink,"stroke-width":4},ag);
    function limb(parent, x, y, l1, l2, hand){
      const a = el("g",{},parent); a._x=x; a._y=y;
      el("line",{x1:0,y1:0,x2:0,y2:l1},a);
      const b = el("g",{},a); b._x=0; b._y=l1;
      el("line",{x1:0,y1:0,x2:0,y2:l2},b);
      if(hand) el("circle",{cx:0,cy:l2,r:5,fill:color,stroke:"none"},b);
      return [a,b];
    }
    const [lUA,lFA] = limb(torso,100,112,46,42,true);
    const [rUA,rFA] = limb(torso,100,112,46,42,true);
    const [lTh,lSh] = limb(body,100,190,56,56,false);
    const [rTh,rSh] = limb(body,100,190,56,56,false);
    host.appendChild(svg);
    return {flip, body, torso, headG, mouth, browL, browR, eyes, lUA,lFA,rUA,rFA,lTh,lSh,rTh,rSh};
  }
  const rot = (g,a) => g.setAttribute("transform",`translate(${g._x},${g._y}) rotate(${a})`);

  function poseAt(list, t){
    // blend from the previous pose to the current one over TRANS seconds
    let cur = list[0], prev = list[0];
    for(const k of list){ if(k.at<=t){ prev=cur; cur=k; } }
    if(cur===prev) return {pose:cur.v, w:1, from:cur.v, since:t-cur.at};
    const w = ease((t-cur.at)/TRANS);
    return {pose:cur.v, w, from:prev.v, since:t-cur.at};
  }
  function interp(list, t){         // linear-eased moves between keyframes
    if(!list.length) return [0,0];
    if(t<=list[0].at) return list[0].v;
    for(let i=1;i<list.length;i++){ const a=list[i-1], b=list[i];
      if(t<=b.at){ const k=ease((t-a.at)/((b.at-a.at)||1)); return [a.v[0]+(b.v[0]-a.v[0])*k, a.v[1]+(b.v[1]-a.v[1])*k]; } }
    return list[list.length-1].v;
  }

  const sticks = [];
  function init(TL){
    const byId = Object.fromEntries(TL.scenes.map(s=>[s.id,s]));
    document.querySelectorAll(".stick").forEach(host=>{
      const sec = host.closest("section.scene"); const s = sec && byId[sec.dataset.id];
      const poses = parse(host.dataset.poses||"idle@0", v=>{ if(!P[v]) console.warn("unknown pose "+v); return P[v]?v:"idle"; });
      const faces = parse(host.dataset.faces||"neutral@0", v=>FACES[v]?v:"neutral");
      const moves = parse(host.dataset.move||"", v=>v.split(",").map(Number));
      const words = (s&&s.words)||[];
      sticks.push({host, rig:build(host), s, poses, faces, moves, words,
                   talk:host.hasAttribute("data-talk"), flip:host.hasAttribute("data-flip")});
    });
  }

  function update(t){
    for(const st of sticks){
      if(!st.s) continue;
      const lt = t - st.s.start;                     // scene-local time
      const {pose, w, from} = poseAt(st.poses, lt);
      const A = {}; KEYS.forEach(k=>A[k]=P[from][k]+(P[pose][k]-P[from][k])*w);
      let bob = 0, hop = 0;
      if(pose==="walk"||pose==="run"){
        const f = pose==="run"?9:5.5, amp = pose==="run"?38:26, s = Math.sin(lt*f);
        A.lTh += amp*s*w; A.rTh -= amp*s*w;
        A.lSh += Math.max(0,-s)*(pose==="run"?50:25)*w; A.rSh -= Math.max(0,s)*(pose==="run"?50:25)*w;
        A.lUA -= amp*0.8*s*w; A.rUA += amp*0.8*s*w;
        bob = Math.abs(Math.cos(lt*f))*(pose==="run"?8:5)*w;
      }
      if(pose==="wave") A.rFA += 22*Math.sin(lt*11)*w;
      if(pose==="celebrate"||pose==="jump") hop = Math.abs(Math.sin(lt*6))*26*w;
      if(pose==="idle") A.tilt += Math.sin(lt*1.6)*1.2;   // breathing sway
      const r = st.rig;
      r.flip.setAttribute("transform", st.flip?"translate(200,0) scale(-1,1)":"");
      r.body.setAttribute("transform", `translate(0,${A.y - bob - hop})`);
      r.torso.setAttribute("transform", `rotate(${A.tilt} 100 190)`);
      r.headG.setAttribute("transform", `rotate(${A.head} 100 104)`);
      rot(r.lUA,A.lUA); rot(r.lFA,A.lFA); rot(r.rUA,A.rUA); rot(r.rFA,A.rFA);
      rot(r.lTh,A.lTh); rot(r.lSh,A.lSh); rot(r.rTh,A.rTh); rot(r.rSh,A.rSh);
      // face
      let fc = st.faces[0].v; for(const f of st.faces) if(f.at<=lt) fc=f.v;
      const F = FACES[fc];
      let mouthD = F.mouth;
      if(st.talk && st.words.some(wd=>t>=wd.start && t<wd.end)){
        const open = 3 + 6*Math.abs(Math.sin(t*16));
        mouthD = `M-8,12 Q0,${12+open*2} 8,12 Q0,${12-1} -8,12`;
      }
      r.mouth.setAttribute("d", mouthD);
      // brows: shift up/down; angry slants inner ends down, sad slants inner ends up
      const b = -15 + F.brows*0.6, inner = fc==="angry"?5:fc==="sad"?-5:0;
      r.browL.setAttribute("y1", b); r.browL.setAttribute("y2", b+inner);
      r.browR.setAttribute("y1", b+inner); r.browR.setAttribute("y2", b);
      const blink = (lt % 3.7) < 0.12;                 // blink, deterministic
      r.eyes.forEach(e=>e.setAttribute("r", blink?0.8:3.2));
      // position
      const [mx,my] = interp(st.moves, lt);
      st.host.style.transform = `translate(${mx}px,${my}px)`;
    }
  }
  window.Stickman = {init, update, poses:Object.keys(P), faces:Object.keys(FACES)};
})();
