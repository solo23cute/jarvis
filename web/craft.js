/* Jarvis craft: builds working phone apps with the built-in brain, with no internet and no link.
   Every app is one HTML file with CSS and JavaScript inside, made new by Jarvis. */
(function () {
  "use strict";

  function craftPage(title, body, script) {
    var safe = String(title || "Jarvis App").replace(/[<>&"]/g, "");
    return '<!DOCTYPE html>\n<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + safe + '</title>\n' +
      '<style>\n*{box-sizing:border-box}body{margin:0;min-height:100vh;background:#0b0f19;color:#e8eef9;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:16px;gap:10px;text-align:center}\n' +
      'button{font:inherit;padding:12px 16px;border-radius:12px;border:1px solid #2a3550;background:#151c2e;color:#e8eef9;cursor:pointer}\n' +
      'button:active{transform:scale(.97)}input,textarea{font:inherit;padding:12px;border-radius:12px;border:1px solid #2a3550;background:#0f1524;color:#e8eef9;width:100%;max-width:420px}\n' +
      'textarea{min-height:110px;resize:vertical}.card{width:100%;max-width:420px;display:flex;flex-direction:column;gap:10px}.row{display:flex;gap:8px;align-items:center;justify-content:space-between;background:#121a2c;padding:10px 12px;border-radius:12px;text-align:left}.big{font-size:44px;font-variant-numeric:tabular-nums}h1,h2,h3{margin:4px 0}p{color:#9fb0cc;margin:4px 0}\n' +
      '</style></head><body>' + body + '<script>' + (script || '') + '</' + 'script></body></html>';
  }

  function craftCalculator() {
    var keys = ['7', '8', '9', '/', '4', '5', '6', '*', '1', '2', '3', '-', '0', '.', '=', '+', 'C', '<'];
    var body = '<h2>Calculator</h2><div class="card"><input id="d" readonly value="0" style="text-align:right;font-size:32px"><div id="keys" style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px">' +
      keys.map(function (k) { return '<button data-k="' + k + '">' + k + '</button>'; }).join('') + '</div></div>';
    var js = 'var d=document.getElementById("d"),cur="0",expr="";function show(){d.value=expr||cur}document.getElementById("keys").onclick=function(e){var k=e.target.dataset.k;if(!k)return;if(k==="C"){cur="0";expr="";}else if(k==="<"){cur=cur.length>1?cur.slice(0,-1):"0";}else if(k==="="){try{var r=Function("return "+expr+cur)();if(!isFinite(r))throw 0;cur=String(Math.round(r*1e10)/1e10);expr="";}catch(x){cur="Error";expr="";}}else if("/+-*".indexOf(k)>=0){expr+=cur+k;cur="0";}else if(k==="."){if(cur.indexOf(".")<0)cur+=".";}else{cur=(cur==="0"||cur==="Error")?k:cur+k;}show();};';
    return { title: "Calculator", html: craftPage("Calculator", body, js) };
  }

  function craftNotes() {
    var body = '<h2>My Notes</h2><div class="card"><textarea id="n" placeholder="Write a note..."></textarea><button id="s">Save note</button><div id="list"></div></div>';
    var js = 'var K="jarvis_craft_notes",n=document.getElementById("n"),l=document.getElementById("list");function all(){try{return JSON.parse(localStorage.getItem(K)||"[]")}catch(e){return[]}}function draw(){l.innerHTML="";all().forEach(function(t,i){var r=document.createElement("div");r.className="row";var s=document.createElement("span");s.textContent=t;var b=document.createElement("button");b.textContent="X";b.onclick=function(){var a=all();a.splice(i,1);try{localStorage.setItem(K,JSON.stringify(a))}catch(e){}draw()};r.appendChild(s);r.appendChild(b);l.appendChild(r);});}document.getElementById("s").onclick=function(){var v=n.value.trim();if(!v)return;var a=all();a.unshift(v);try{localStorage.setItem(K,JSON.stringify(a.slice(0,100)))}catch(e){};n.value="";draw()};draw();';
    return { title: "My Notes", html: craftPage("My Notes", body, js) };
  }

  function craftTodo() {
    var body = '<h2>My To-Do List</h2><div class="card"><div style="display:flex;gap:8px"><input id="t" placeholder="Add a task..."><button id="a">Add</button></div><div id="list"></div></div>';
    var js = 'var K="jarvis_craft_todo",all=function(){try{return JSON.parse(localStorage.getItem(K)||"[]")}catch(e){return[]}},save=function(x){try{localStorage.setItem(K,JSON.stringify(x))}catch(e){}};function draw(){var l=document.getElementById("list");l.innerHTML="";all().forEach(function(it,i){var r=document.createElement("div");r.className="row";var b=document.createElement("button");b.textContent=it.done?"Done":"Open";b.onclick=function(){var x=all();x[i].done=!x[i].done;save(x);draw()};var s=document.createElement("span");s.textContent=it.t;s.style.textDecoration=it.done?"line-through":"none";var d=document.createElement("button");d.textContent="X";d.onclick=function(){var x=all();x.splice(i,1);save(x);draw()};r.appendChild(b);r.appendChild(s);r.appendChild(d);l.appendChild(r);});}document.getElementById("a").onclick=function(){var v=document.getElementById("t").value.trim();if(!v)return;var x=all();x.push({t:v,done:false});save(x);document.getElementById("t").value="";draw()};draw();';
    return { title: "My To-Do List", html: craftPage("My To-Do List", body, js) };
  }

  function craftTimer() {
    var body = '<h2>Stopwatch</h2><div class="big" id="d">00:00.0</div><div class="card" style="flex-direction:row;justify-content:center"><button id="s">Start</button><button id="r">Reset</button></div>';
    var js = 'var t=0,iv=null,d=document.getElementById("d"),s=document.getElementById("s");function show(){var m=Math.floor(t/60000),se=Math.floor(t%60000/1000),x=Math.floor(t%1000/100);d.textContent=(m<10?"0":"")+m+":"+(se<10?"0":"")+se+"."+x}document.getElementById("s").onclick=function(){if(iv){clearInterval(iv);iv=null;s.textContent="Start"}else{var last=Date.now();iv=setInterval(function(){var now=Date.now();t+=now-last;last=now;show()},50);s.textContent="Stop"}}document.getElementById("r").onclick=function(){if(iv){clearInterval(iv);iv=null;s.textContent="Start"}t=0;show()};show();';
    return { title: "Stopwatch", html: craftPage("Stopwatch", body, js) };
  }

  function craftQuiz() {
    var body = '<h2>Quick Quiz</h2><div class="card" id="q"></div>';
    var js = 'var qs=[{q:"What color is the sky on a clear day?",a:["Blue","Green","Red"],c:0},{q:"How many days are in a week?",a:["5","7","10"],c:1},{q:"Which one is a phone app?",a:["Jarvis","Spoon","Cloud"],c:0}],i=0,score=0,el=document.getElementById("q");function draw(){el.innerHTML="";if(i>=qs.length){var h=document.createElement("h3");h.textContent="You got "+score+" of "+qs.length+" right!";el.appendChild(h);var b=document.createElement("button");b.textContent="Play again";b.onclick=function(){i=0;score=0;draw()};el.appendChild(b);return}var p=document.createElement("p");p.textContent=qs[i].q;el.appendChild(p);qs[i].a.forEach(function(a,k){var b=document.createElement("button");b.textContent=a;b.onclick=function(){if(k===qs[i].c)score++;i++;draw()};el.appendChild(b)})}draw();';
    return { title: "Quick Quiz", html: craftPage("Quick Quiz", body, js) };
  }

  function craftDice() {
    var body = '<h2>Dice & Coin</h2><div class="big" id="d">-</div><p id="c">Tap a button to roll.</p><div class="card" style="flex-direction:row;justify-content:center"><button id="r">Roll dice</button><button id="f">Flip coin</button></div>';
    var js = 'var d=document.getElementById("d"),c=document.getElementById("c");document.getElementById("r").onclick=function(){d.textContent=String(1+Math.floor(Math.random()*6));c.textContent="Dice roll"};document.getElementById("f").onclick=function(){d.textContent=Math.random()<0.5?"Heads":"Tails";c.textContent="Coin flip"};';
    return { title: "Dice & Coin", html: craftPage("Dice & Coin", body, js) };
  }

  function craftConverter() {
    var body = '<h2>Unit Converter</h2><div class="card"><select id="k"><option value="len">Length (m to ft)</option><option value="kg">Weight (kg to lb)</option><option value="temp">Temperature (C to F)</option></select><input id="v" type="number" inputmode="decimal" placeholder="Type a number"><button id="g">Convert</button><div class="big" id="o">-</div></div>';
    var js = 'var k=document.getElementById("k"),v=document.getElementById("v"),o=document.getElementById("o");document.getElementById("g").onclick=function(){var n=parseFloat(v.value);if(isNaN(n)){o.textContent="Type a number";return}var t=k.value;o.textContent=t==="len"?(n*3.28084).toFixed(2)+" ft":t==="kg"?(n*2.20462).toFixed(2)+" lb":(n*9/5+32).toFixed(2)+" F"};';
    return { title: "Unit Converter", html: craftPage("Unit Converter", body, js) };
  }

  function craftFlashcards() {
    var body = '<h2>Flashcards</h2><div class="card"><div class="row"><span id="q">Tap Show to see the answer.</span></div><div style="display:flex;gap:8px;justify-content:center"><button id="s">Show answer</button><button id="n">Next card</button></div><input id="t" placeholder="Add a card: question | answer"><button id="a">Add card</button></div>';
    var js = 'var K="jarvis_craft_cards",cards=[{q:"What is the capital of France?",a:"Paris"},{q:"How many sides does a hexagon have?",a:"Six"},{q:"What does CPU stand for?",a:"Central Processing Unit"}],i=0,showA=false;try{var s=JSON.parse(localStorage.getItem(K)||"null");if(s&&s.length)cards=s}catch(e){}var q=document.getElementById("q");function draw(){q.textContent=showA?cards[i].a:cards[i].q}document.getElementById("s").onclick=function(){showA=!showA;draw()};document.getElementById("n").onclick=function(){i=(i+1)%cards.length;showA=false;draw()};document.getElementById("a").onclick=function(){var v=document.getElementById("t").value.split("|");if(v.length<2||!v[0].trim()||!v[1].trim())return;cards.push({q:v[0].trim(),a:v[1].trim()});try{localStorage.setItem(K,JSON.stringify(cards))}catch(e){}document.getElementById("t").value="";i=cards.length-1;showA=false;draw()};draw();';
    return { title: "Flashcards", html: craftPage("Flashcards", body, js) };
  }

  function craftLanding(orig) {
    var m = String(orig || "").match(/\b(?:for|about|called|named)\s+([A-Za-z0-9 &'.-]{2,40})/i);
    var topic = m && m[1] ? m[1].trim().replace(/\b(app|website|web page|site|page)\b/gi, "").trim() || "My Page" : "My Page";
    var safe = topic.replace(/[<>&"]/g, "");
    var body = '<h1>' + safe + '</h1><p>Welcome to ' + safe + '. This page was crafted on your phone with Jarvis.</p><div class="card"><h3>What we do</h3><p>Share your best work, your story, and ways to reach you.</p><h3>Why it matters</h3><p>Simple, fast and made for phones.</p><h3>Contact</h3><p>Tap below to send a message.</p><button id="c">Say hello</button><p id="msg"></p></div>';
    var js = 'document.getElementById("c").onclick=function(){document.getElementById("msg").textContent="Thanks! Add your own contact link here."};';
    return { title: safe, html: craftPage(safe, body, js) };
  }

  /** Build a working app offline for common asks. Returns {title, html} or null. */
  function offlineCraft(orig) {
    var low = String(orig || "").toLowerCase();
    if (/calc|math|sum|multiply|divide/.test(low)) return craftCalculator();
    if (/note|journal|diary|memo/.test(low)) return craftNotes();
    if (/to-?do|task list|shopping list|checklist/.test(low)) return craftTodo();
    if (/timer|stopwatch|stop watch/.test(low)) return craftTimer();
    if (/quiz|trivia|test me/.test(low)) return craftQuiz();
    if (/dice|coin|flip|random number/.test(low)) return craftDice();
    if (/convert|converter|unit|temperature|celsius|fahrenheit|kg|pounds/.test(low)) return craftConverter();
    if (/flash ?card|study|spelling|vocab/.test(low)) return craftFlashcards();
    if (/landing|website|web ?page|portfolio|business page|home ?page/.test(low)) return craftLanding(orig);
    return null;
  }

  var api = { offlineCraft: offlineCraft, craftPage: craftPage };
  if (typeof window !== "undefined") window.JarvisCraft = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
