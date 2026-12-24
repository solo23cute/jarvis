/* Jarvis real-human character game template.
   Real rigged 3D human models (woman + man, Idle/Walk/Run), MakeHuman CC0
   via Ara 3D Gen — see ASSETS-LICENSE.md. Customize skin/hair/clothes/shoes/
   body, chunky sneakers so feet are clearly visible, soles on the ground.
   Expects three.min.js, GLTFLoader.js, SkeletonUtils.js, pako.min.js and
   human-woman.js/human-man.js (window.JARVIS_HUMAN_MODELS) loaded before. */
(function(){
var wrap=document.createElement('div');
wrap.innerHTML='<div id="hgMsg" style="padding:6px">Loading real human characters…</div>'
+'<div id="hgBar" style="display:flex;flex-wrap:wrap;gap:6px;justify-content:center;padding:6px">'
+'<button id="hgGender">Woman</button>'
+'<label>Skin <input type="color" id="hgSkin" value="#c68863"></label>'
+'<label>Hair <input type="color" id="hgHair" value="#17110d"></label>'
+'<label>Top <input type="color" id="hgTop" value="#e23b3b"></label>'
+'<label>Shoes <input type="color" id="hgShoes" value="#e23b3b"></label>'
+'<label>Body <input type="range" id="hgBody" min="85" max="135" value="100"></label>'
+'<label>Height <input type="range" id="hgHeight" min="92" max="110" value="100"></label>'
+'<button id="hgTalk">Talk</button></div>'
+'<div style="padding:4px">Walk: WASD / arrow keys / drag. Shift = run. Walk up to people and tap Talk.</div>';
document.body.appendChild(wrap);
var renderer=new THREE.WebGLRenderer({antialias:true});
renderer.setSize(Math.min(innerWidth,900),Math.min(innerHeight*0.62,560));
renderer.shadowMap.enabled=true;document.body.appendChild(renderer.domElement);
var scene=new THREE.Scene();scene.background=new THREE.Color(0x87c5eb);
scene.fog=new THREE.Fog(0x87c5eb,30,90);
var camera=new THREE.PerspectiveCamera(50,renderer.domElement.width/renderer.domElement.height,0.1,200);
scene.add(new THREE.HemisphereLight(0xffffff,0x446644,0.95));
var sun=new THREE.DirectionalLight(0xffffff,0.9);sun.position.set(8,16,6);sun.castShadow=true;scene.add(sun);
var ground=new THREE.Mesh(new THREE.PlaneGeometry(80,80),new THREE.MeshStandardMaterial({color:0x4b5563}));
ground.rotation.x=-Math.PI/2;ground.receiveShadow=true;scene.add(ground);
var road=new THREE.Mesh(new THREE.PlaneGeometry(80,7),new THREE.MeshStandardMaterial({color:0x2f3540}));
road.rotation.x=-Math.PI/2;road.position.y=0.01;road.receiveShadow=true;scene.add(road);
for(var i=0;i<9;i++){var h=5+(i%3)*2.4,b=new THREE.Mesh(new THREE.BoxGeometry(6,h,5),
 new THREE.MeshStandardMaterial({color:[0x7f1d1d,0x9d174d,0x065f46,0x1e3a8a,0x92400e][i%5]}));
 b.position.set(-26+i*6.5,h/2,-11);b.castShadow=true;scene.add(b);
 var t=new THREE.Mesh(new THREE.ConeGeometry(0.9,2.6,8),new THREE.MeshStandardMaterial({color:0x15803d}));
 t.position.set(-24+i*6.5,2.2,6.5);t.castShadow=true;scene.add(t);}
function decode(b64){var bin=atob(b64),bytes=new Uint8Array(bin.length);
 for(var i=0;i<bin.length;i++)bytes[i]=bin.charCodeAt(i);
 var raw=window.pako?pako.ungzip(bytes):bytes;
 return raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength);}
var models={},look={gender:'woman',skin:'#c68863',hair:'#17110d',top:'#e23b3b',shoes:'#e23b3b',body:1,height:1};
function tint(m,color,amt){var c=m.clone();if(color)c.color=new THREE.Color(0xffffff).lerp(new THREE.Color(color),amt);return c;}
function sneakers(model,shoeColor){
 ['LeftFoot','RightFoot'].forEach(function(name){var bone=model.getObjectByName(name);if(!bone)return;
  var shoe=new THREE.Group();bone.add(shoe);
  function part(geo,col,x,y,z){var ms=new THREE.Mesh(geo,new THREE.MeshStandardMaterial({color:col,roughness:0.6}));
   ms.position.set(x,y,z);ms.castShadow=true;ms.frustumCulled=false;shoe.add(ms);return ms;}
  part(new THREE.BoxGeometry(0.13,0.32,0.04),0xf7f7f7,0,0.05,-0.064);              // white sole
  var upper=part(new THREE.SphereGeometry(0.066,14,10),shoeColor,0,0.055,-0.005); // upper
  upper.scale.set(1,2.5,0.95);
  var toe=part(new THREE.SphereGeometry(0.06,14,10),0xf7f7f7,0,0.175,-0.025);toe.scale.set(1.05,1.2,0.8);
  part(new THREE.BoxGeometry(0.115,0.07,0.10),shoeColor,0,-0.085,-0.012);          // heel
  for(var i=0;i<3;i++)part(new THREE.BoxGeometry(0.075,0.022,0.014),0xffffff,0,0.03+i*0.05,0.048-i*0.008);});}
function makeHuman(L){
 var src=models[L.gender]||models.woman||models.man;if(!src)return null;
 var g=new THREE.Group(),model=THREE.SkeletonUtils.clone(src.scene);
 model.traverse(function(o){if(!o.isMesh)return;o.castShadow=true;o.frustumCulled=false;
  var mats=Array.isArray(o.material)?o.material:[o.material];
  var out=mats.map(function(m){var n=(m.name||'').toLowerCase();
   if(n.indexOf('skin')>=0)return tint(m,L.skin,0.82);
   if(n.indexOf('hair')>=0||n.indexOf('eyebrow')>=0)return tint(m,L.hair,0.9);
   if(n.indexOf('outfit')>=0)return tint(m,L.top,0.78);
   if(n.indexOf('shoe')>=0){var sm=tint(m,L.shoes,1);sm.transparent=true;sm.opacity=0;sm.depthWrite=false;return sm;}
   return m.clone();});
  o.material=Array.isArray(o.material)?out:out[0];});
 var hs=(L.gender==='man'?0.99:1.06)*(L.height||1);
 model.scale.set(L.body||1,hs,L.body||1);model.position.y=0; // soles on ground
 g.add(model);sneakers(model,L.shoes);
 var mixer=new THREE.AnimationMixer(model),clips={};
 (src.animations||[]).forEach(function(c){clips[c.name.toLowerCase()]=c;});
 g.userData={mixer:mixer,clips:clips,clip:null,look:L};
 setClip(g,'idle');return g;}
function setClip(g,name){var u=g.userData;if(!u.mixer||u.clip===name)return;
 var clip=u.clips[name]||u.clips.idle;if(!clip)return;
 if(u.action)u.action.fadeOut(0.18);
 u.action=u.mixer.clipAction(clip);u.action.reset().fadeIn(0.18).play();u.clip=name;}
var player=null,npcs=[],keys={},heading=Math.PI,speed=0;
var npcLooks=[{gender:'woman',skin:'#f2c9a0',hair:'#b91c1c',top:'#2563eb',shoes:'#ffffff',body:0.95,height:1,name:'Maya'},
 {gender:'man',skin:'#8d5524',hair:'#111111',top:'#059669',shoes:'#f59e0b',body:1.15,height:1.02,name:'Devon'},
 {gender:'woman',skin:'#ffdbac',hair:'#f59e0b',top:'#7c3aed',shoes:'#ec4899',body:1.1,height:0.97,name:'Lena'},
 {gender:'man',skin:'#c68863',hair:'#5b3a1e',top:'#111827',shoes:'#dc2626',body:1,height:1,name:'Rico'}];
function spawn(){
 if(player)scene.remove(player);
 player=makeHuman(look);if(player){player.position.set(0,0,2);scene.add(player);}
 npcs.forEach(function(n){scene.remove(n.g)});npcs=[];
 npcLooks.forEach(function(L,i){var g=makeHuman(L);if(!g)return;
  g.position.set(-9+i*6,0,-3-(i%2)*3);g.rotation.y=Math.PI;scene.add(g);
  npcs.push({g:g,name:L.name,dir:i%2?1:-1});});
 document.getElementById('hgMsg').textContent='Real human characters ready — customize yours above!';}
var loader=new THREE.GLTFLoader(),pending=2;
['woman','man'].forEach(function(key){
 try{loader.parse(decode(window.JARVIS_HUMAN_MODELS[key]),'',function(gltf){
  models[key]=gltf;if(--pending===0)spawn();},
  function(){if(--pending===0)spawn();});}
 catch(e){if(--pending===0)spawn();}});
function refresh(){look.skin=document.getElementById('hgSkin').value;
 look.hair=document.getElementById('hgHair').value;look.top=document.getElementById('hgTop').value;
 look.shoes=document.getElementById('hgShoes').value;
 look.body=document.getElementById('hgBody').value/100;
 look.height=document.getElementById('hgHeight').value/100;
 var pos=player?player.position.clone():null,rot=player?player.rotation.y:0;
 spawn();if(player&&pos){player.position.copy(pos);player.rotation.y=rot;}}
['hgSkin','hgHair','hgTop','hgShoes','hgBody','hgHeight'].forEach(function(id){
 document.getElementById(id).addEventListener('input',refresh);});
document.getElementById('hgGender').onclick=function(){
 look.gender=look.gender==='woman'?'man':'woman';
 this.textContent=look.gender==='woman'?'Woman':'Man';refresh();};
document.getElementById('hgTalk').onclick=function(){
 if(!player)return;var near=null,best=1e9;
 npcs.forEach(function(n){var d=n.g.position.distanceTo(player.position);if(d<best){best=d;near=n;}});
 document.getElementById('hgMsg').textContent=(near&&best<3.5)
  ?near.name+': Hey Solo! Nice day in the Bear Den.'
  :'Walk closer to a person, then tap Talk.';};
addEventListener('keydown',function(e){keys[e.key.toLowerCase()]=true;});
addEventListener('keyup',function(e){keys[e.key.toLowerCase()]=false;});
var drag=null;
renderer.domElement.addEventListener('pointerdown',function(e){drag={x:e.clientX,y:e.clientY};});
renderer.domElement.addEventListener('pointermove',function(e){if(!drag)return;
 heading-=(e.clientX-drag.x)*0.01;speed=Math.max(-1,Math.min(1,(drag.y-e.clientY)*0.02));drag={x:e.clientX,y:e.clientY};});
renderer.domElement.addEventListener('pointerup',function(){drag=null;speed=0;});
var clock=new THREE.Clock();
(function loop(){requestAnimationFrame(loop);var dt=Math.min(clock.getDelta(),0.05);
 var fwd=(keys['w']||keys['arrowup']?1:0)-(keys['s']||keys['arrowdown']?1:0)+speed;
 var turn=(keys['a']||keys['arrowleft']?1:0)-(keys['d']||keys['arrowright']?1:0);
 heading+=turn*dt*2.2;
 if(player){var run=keys['shift'],v=fwd*(run?5.2:2.6);
  player.position.x+=Math.sin(heading)*v*dt;player.position.z+=Math.cos(heading)*v*dt;
  player.position.x=Math.max(-28,Math.min(28,player.position.x));
  player.position.z=Math.max(-7,Math.min(14,player.position.z));
  player.rotation.y=heading;
  setClip(player,Math.abs(v)<0.1?'idle':(run?'run':'walk'));
  player.userData.mixer.update(dt);
  camera.position.set(player.position.x-Math.sin(heading)*5.5,3.1,player.position.z-Math.cos(heading)*5.5);
  camera.lookAt(player.position.x,1.35,player.position.z);}
 npcs.forEach(function(n){n.g.position.x+=n.dir*dt*0.7;
  if(n.g.position.x>16||n.g.position.x<-16)n.dir*=-1;
  n.g.rotation.y=n.dir>0?Math.PI/2:-Math.PI/2;setClip(n.g,'walk');n.g.userData.mixer.update(dt);});
 renderer.render(scene,camera);})();
})();
