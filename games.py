"""Game templates for Jarvis: one-file HTML5 games that play on phones and PCs.

genres: platformer, runner, shooter, openworld, 3d, human3d (real human characters;
and topdown, built in tools.make_web_game), and builder (the engine's build/remodel
sandbox: paint a map of walls, furniture and decorations, save it, then walk it).
Every game is an original, self-contained page with touch controls, so it also works as an Android APK.
"""
import html as html_lib

GENRES = ("topdown", "platformer", "runner", "shooter", "openworld", "3d", "human3d", "builder")

_SHELL = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="theme-color" content="#101420">
<title>__TITLE__</title>
<style>
html,body{margin:0;height:100%;background:#0b0f19;color:#e8eef9;font-family:system-ui,sans-serif;overflow:hidden;touch-action:none;user-select:none;-webkit-user-select:none}
canvas{display:block;width:100vw;height:100vh}
#hud{position:fixed;top:8px;left:12px;right:12px;display:flex;justify-content:space-between;font-size:16px;z-index:2;pointer-events:none;text-shadow:0 1px 2px #000}
.pad{position:fixed;bottom:18px;z-index:2;display:flex;gap:12px;align-items:center}
.pad.left{left:18px}.pad.right{right:18px}
.btn{width:68px;height:68px;border-radius:50%;background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.35);color:#fff;font-size:24px;display:flex;align-items:center;justify-content:center;touch-action:none}
.btn.small{width:56px;height:56px;font-size:18px}
.btn:active{background:rgba(255,255,255,.35)}
#msg{position:fixed;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;background:rgba(0,0,0,.68);font-size:26px;z-index:3;gap:14px;text-align:center;padding:20px}
#msg button{font-size:20px;padding:12px 22px;border-radius:12px;border:0;background:#3b82f6;color:#fff}
</style></head><body>
<div id="hud"><span id="hudL"></span><span id="hudR"></span></div>
<canvas id="c"></canvas>
__PADS__
<div id="msg"><div id="msgText"></div><button id="next">Play again</button></div>
<script>
const dpr = Math.min(2, window.devicePixelRatio || 1);
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
let W = 0, H = 0;
function resize() {
  canvas.width = Math.floor(innerWidth * dpr);
  canvas.height = Math.floor(innerHeight * dpr);
  W = canvas.width; H = canvas.height;
}
addEventListener('resize', resize);
resize();
function hud(l, r) {
  document.getElementById('hudL').textContent = l;
  document.getElementById('hudR').textContent = r;
}
function showMsg(text, label) {
  document.getElementById('msgText').textContent = text;
  document.getElementById('next').textContent = label || 'Play again';
  document.getElementById('msg').style.display = 'flex';
}
function hideMsg() { document.getElementById('msg').style.display = 'none'; }
function bindBtn(id, down, up) {
  const b = document.getElementById(id);
  if (!b) return;
  b.addEventListener('pointerdown', e => { e.preventDefault(); down && down(); });
  ['pointerup', 'pointerleave', 'pointercancel'].forEach(ev => b.addEventListener(ev, () => up && up()));
}
const keys = {};
addEventListener('keydown', e => { keys[e.key.toLowerCase()] = true; if ([' ', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(e.key.toLowerCase())) e.preventDefault(); });
addEventListener('keyup', e => { keys[e.key.toLowerCase()] = false; });
__GAME__
</script></body></html>
"""


def _page(title, pads, game_js):
    page = _SHELL.replace("__TITLE__", html_lib.escape(title or "Jarvis game"))
    page = page.replace("__PADS__", pads)
    return page.replace("__GAME__", game_js)


# ---------------------------------------------------------------- platformer
_PLATFORMER_PADS = """
<div class="pad left"><div class="btn" id="bL">&#9664;</div><div class="btn" id="bR">&#9654;</div></div>
<div class="pad right"><div class="btn" id="bJ">&#9650;</div></div>
"""

_PLATFORMER = r"""
const solid = [];       // [x, y, w, h] in world pixels
const coins = [];
const WORLD_W = 3600, WORLD_H = 720, GROUND = 640;
let player, camX, score, total, won, started;
function makeLevel() {
  solid.length = 0; coins.length = 0;
  solid.push([-100, GROUND, WORLD_W + 600, 200]);
  // platforms
  const plats = [[420, 520, 160, 20], [700, 430, 160, 20], [980, 540, 140, 20], [1240, 460, 180, 20],
                 [1560, 380, 150, 20], [1840, 500, 200, 20], [2180, 430, 160, 20], [2480, 520, 140, 20],
                 [2760, 420, 180, 20], [3080, 500, 200, 20]];
  for (const p of plats) solid.push(p);
  // coins above platforms
  for (const p of plats) coins.push({ x: p[0] + p[2] / 2 - 12, y: p[1] - 46, got: false });
  for (let i = 0; i < 5; i++) coins.push({ x: 120 + i * 110, y: GROUND - 50, got: false });
  total = coins.length;
}
function reset() {
  makeLevel();
  player = { x: 80, y: GROUND - 60, w: 44, h: 56, vx: 0, vy: 0, onGround: false };
  camX = 0; score = 0; won = false; hideMsg();
}
function hit(a, b) {
  return a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
}
function update(dt) {
  const left = keys['arrowleft'] || keys['a'] || keys['left'];
  const right = keys['arrowright'] || keys['d'] || keys['right'];
  const jump = keys['arrowup'] || keys['w'] || keys[' '] || keys['jump'];
  const speed = 330;
  player.vx = (right ? speed : 0) - (left ? speed : 0);
  if (jump && player.onGround) { player.vy = -720; player.onGround = false; }
  player.vy += 1900 * dt;
  player.x += player.vx * dt;
  if (player.x < 0) player.x = 0;
  if (player.x + player.w > WORLD_W) player.x = WORLD_W - player.w;
  // vertical
  player.y += player.vy * dt;
  player.onGround = false;
  for (const s of solid) {
    const box = { x: s[0], y: s[1], w: s[2], h: s[3] };
    if (hit(player, box)) {
      if (player.vy >= 0 && player.y + player.h - player.vy * dt <= box.y + 12) {
        player.y = box.y - player.h; player.vy = 0; player.onGround = true;
      } else if (player.vy < 0) {
        player.y = box.y + box.h; player.vy = 0;
      }
    }
  }
  // coins
  for (const c of coins) {
    if (!c.got && hit(player, { x: c.x, y: c.y, w: 24, h: 24 })) { c.got = true; score++; }
  }
  if (player.x + player.w > WORLD_W - 60 && !won) {
    won = true;
    showMsg('You reached the flag! Coins ' + score + ' / ' + total, 'Play again');
  }
  camX = Math.max(0, Math.min(WORLD_W - innerWidth, player.x - innerWidth * 0.35));
  hud('Coins ' + score + ' / ' + total, won ? 'Finished!' : 'Reach the flag');
}
function draw() {
  const s = dpr;
  ctx.setTransform(s, 0, 0, s, 0, 0);
  const w = innerWidth, h = innerHeight;
  ctx.fillStyle = '#0b0f19'; ctx.fillRect(0, 0, w, h);
  // sky gradient
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, '#16233a'); g.addColorStop(1, '#0b0f19');
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  ctx.save();
  ctx.translate(-camX * (w / Math.max(1, w)), 0);
  // ground tiles
  ctx.fillStyle = '#1f2d45';
  for (let x = Math.floor(camX / 64) * 64; x < camX + w + 64; x += 64) ctx.fillRect(x, GROUND, 62, h - GROUND + 200);
  for (const p of solid) {
    if (p[1] > GROUND) continue;
    ctx.fillStyle = '#2a3650'; ctx.fillRect(p[0], p[1], p[2], p[3]);
    ctx.fillStyle = '#3d5a80'; ctx.fillRect(p[0], p[1], p[2], 5);
  }
  for (const c of coins) {
    if (c.got) continue;
    ctx.fillStyle = '#fbbf24'; ctx.beginPath(); ctx.arc(c.x + 12, c.y + 12, 11, 0, Math.PI * 2); ctx.fill();
  }
  // flag
  ctx.fillStyle = '#a855f7'; ctx.fillRect(WORLD_W - 70, GROUND - 180, 8, 180);
  ctx.beginPath(); ctx.moveTo(WORLD_W - 62, GROUND - 180); ctx.lineTo(WORLD_W - 2, GROUND - 158); ctx.lineTo(WORLD_W - 62, GROUND - 134); ctx.fill();
  // player
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(player.x, player.y, player.w, player.h);
  ctx.fillStyle = '#bfdbfe'; ctx.fillRect(player.x + 8, player.y + 8, 10, 10); ctx.fillRect(player.x + 26, player.y + 8, 10, 10);
  ctx.restore();
}
let last = 0;
function loop(t) {
  const dt = Math.min(0.033, (t - last) / 1000 || 0); last = t;
  if (!won) update(dt);
  draw();
  requestAnimationFrame(loop);
}
bindBtn('bL', () => keys['arrowleft'] = true, () => keys['arrowleft'] = false);
bindBtn('bR', () => keys['arrowright'] = true, () => keys['arrowright'] = false);
bindBtn('bJ', () => keys['jump'] = true, () => keys['jump'] = false);
document.getElementById('next').onclick = reset;
reset();
requestAnimationFrame(loop);
"""


# ---------------------------------------------------------------- endless runner
_RUNNER_PADS = """
<div class="pad left"><div class="btn small" id="bD">&#9660;</div></div>
<div class="pad right"><div class="btn" id="bJ">&#9650;</div></div>
"""

_RUNNER = r"""
let player, obstacles, score, speed, spawn, dead, groundY, frame;
function reset() {
  player = { x: 0, y: 0, w: 46, h: 56, vy: 0, onGround: true };
  obstacles = []; score = 0; speed = 380; spawn = 1.2; dead = false; frame = 0;
  hideMsg(); hud('Score 0', 'Best ' + (Number(localStorage.getItem('jarvis_runner_best') || 0)));
}
function jump() {
  if (dead) return;
  if (player.onGround) { player.vy = -760; player.onGround = false; }
}
function update(dt) {
  const w = innerWidth, h = innerHeight;
  groundY = h * 0.78;
  if (dead) return;
  frame++;
  speed += 12 * dt;
  score += dt * 10;
  const jumpKey = keys['arrowup'] || keys['w'] || keys[' '] || keys['jump'] || keys['arrowdown'] || keys['s'];
  if (jumpKey && player.onGround) jump();
  // faster fall when holding down
  player.vy += (keys['arrowdown'] || keys['s'] ? 3600 : 2100) * dt;
  player.y += player.vy * dt;
  if (player.y >= 0) { player.y = 0; player.vy = 0; player.onGround = true; }
  player.x = w * 0.18;
  spawn -= dt;
  if (spawn <= 0) {
    spawn = Math.max(0.55, 1.35 - speed / 1600) + Math.random() * 0.5;
    const tall = Math.random() < 0.35;
    obstacles.push({ x: w + 40, w: tall ? 34 : 46 + Math.random() * 30, h: tall ? 92 : 54 });
  }
  const ph = 56;
  for (const o of obstacles) {
    o.x -= speed * dt;
    if (player.x + 46 > o.x && player.x < o.x + o.w && groundY + o.h > groundY - ph) {
      const py = groundY - ph + player.y;
      if (py + ph > groundY - o.h) {
        dead = true;
        const best = Math.max(Number(localStorage.getItem('jarvis_runner_best') || 0), Math.floor(score));
        localStorage.setItem('jarvis_runner_best', String(best));
        showMsg('Game over! Score ' + Math.floor(score), 'Run again');
      }
    }
  }
  obstacles = obstacles.filter(o => o.x + o.w > -50);
  hud('Score ' + Math.floor(score), 'Best ' + localStorage.getItem('jarvis_runner_best'));
}
function draw() {
  const s = dpr, w = innerWidth, h = innerHeight;
  ctx.setTransform(s, 0, 0, s, 0, 0);
  const g = ctx.createLinearGradient(0, 0, 0, h);
  g.addColorStop(0, '#101a2e'); g.addColorStop(1, '#1a2540');
  ctx.fillStyle = g; ctx.fillRect(0, 0, w, h);
  const gy = h * 0.78;
  ctx.fillStyle = '#1f2d45'; ctx.fillRect(0, gy, w, h - gy);
  ctx.fillStyle = '#3d5a80'; ctx.fillRect(0, gy, w, 5);
  // stars / speed lines
  ctx.fillStyle = 'rgba(148,163,184,.5)';
  for (let i = 0; i < 12; i++) {
    const y = (i * 53) % (gy - 20);
    const x = (w - ((frame * (speed * 0.6) + i * 97) % (w + 100)));
    ctx.fillRect(x, 10 + y, 16, 2);
  }
  for (const o of obstacles) {
    ctx.fillStyle = o.h > 60 ? '#e11d48' : '#f59e0b';
    ctx.fillRect(o.x, gy - o.h, o.w, o.h);
  }
  const px = w * 0.18, py = gy - 56 + player.y;
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(px, py, 46, 56);
  ctx.fillStyle = '#bfdbfe'; ctx.fillRect(px + 28, py + 10, 12, 12);
  ctx.fillStyle = '#22c55e'; ctx.fillRect(px, py + 46, 46, 10);
}
let last = 0;
function loop(t) {
  const dt = Math.min(0.033, (t - last) / 1000 || 0); last = t;
  update(dt); draw();
  requestAnimationFrame(loop);
}
bindBtn('bJ', () => keys['jump'] = true, () => keys['jump'] = false);
bindBtn('bD', () => keys['arrowdown'] = true, () => keys['arrowdown'] = false);
canvas.addEventListener('pointerdown', e => { e.preventDefault(); keys['jump'] = true; });
canvas.addEventListener('pointerup', () => { keys['jump'] = false; });
document.getElementById('next').onclick = reset;
reset();
requestAnimationFrame(loop);
"""


# ---------------------------------------------------------------- space shooter
_SHOOTER = r"""
let ship, bullets, enemies, ebullets, particles, score, lives, spawn, timeLeft, over, wave;
function reset() {
  ship = { x: innerWidth / 2, y: innerHeight - 120, w: 46, h: 46 };
  bullets = []; enemies = []; ebullets = []; particles = [];
  score = 0; lives = 3; spawn = 1; timeLeft = 0; over = false; wave = 1;
  hideMsg();
}
function shoot() {
  bullets.push({ x: ship.x + ship.w / 2, y: ship.y, vy: -720 });
}
function update(dt) {
  const w = innerWidth, h = innerHeight;
  if (over) return;
  timeLeft += dt;
  if (keys['arrowleft'] || keys['a']) ship.x -= 460 * dt;
  if (keys['arrowright'] || keys['d']) ship.x += 460 * dt;
  ship.x = Math.max(0, Math.min(w - ship.w, ship.x));
  ship.y = h - 130;
  // auto fire
  if (!ship.cool || timeLeft - ship.cool > 0.2) { ship.cool = timeLeft; shoot(); }
  for (const b of bullets) b.y += b.vy * dt;
  bullets = bullets.filter(b => b.y > -20);
  spawn -= dt;
  if (spawn <= 0) {
    spawn = Math.max(0.35, 1.05 - wave * 0.06) + Math.random() * 0.4;
    const r = Math.random();
    enemies.push({ x: 30 + Math.random() * (w - 90), y: -50, w: 44, h: 40, vy: 90 + wave * 12 + Math.random() * 60,
                   sway: Math.random() * 6, t: 0, hp: r < 0.2 ? 3 : 1, color: r < 0.2 ? '#a855f7' : '#ef4444' });
  }
  for (const e of enemies) {
    e.t += dt; e.y += e.vy * dt; e.x += Math.sin(e.t * 2 + e.sway) * 40 * dt;
    e.x = Math.max(0, Math.min(w - e.w, e.x));
    if (Math.random() < 0.004 && e.y > 0) ebullets.push({ x: e.x + e.w / 2, y: e.y + e.h, vy: 240 });
  }
  for (const eb of ebullets) eb.y += eb.vy * dt;
  ebullets = ebullets.filter(b => b.y < h + 20);
  // hits
  for (const b of bullets) {
    for (const e of enemies) {
      if (e.dead) continue;
      if (b.x > e.x && b.x < e.x + e.w && b.y > e.y && b.y < e.y + e.h) {
        b.dead = true; e.hp--;
        if (e.hp <= 0) { e.dead = true; score += e.color === '#a855f7' ? 30 : 10; wave = 1 + Math.floor(score / 120);
          for (let i = 0; i < 8; i++) particles.push({ x: e.x + e.w / 2, y: e.y + e.h / 2, vx: (Math.random() - .5) * 220, vy: (Math.random() - .5) * 220, life: .5 }); }
      }
    }
  }
  bullets = bullets.filter(b => !b.dead);
  enemies = enemies.filter(e => !e.dead && e.y < h + 60);
  // enemy hits on ship or bottom
  for (const e of enemies) {
    const hitShip = ship.x < e.x + e.w && ship.x + ship.w > e.x && ship.y < e.y + e.h && ship.y + ship.h > e.y;
    if (hitShip || e.y > h - 60) {
      e.dead = true;
      if (hitShip) {
        lives--;
        if (lives <= 0) { over = true; showMsg('Game over! Score ' + score, 'Play again'); }
      }
    }
  }
  enemies = enemies.filter(e => !e.dead);
  for (const eb of ebullets) {
    if (ship.x < eb.x && ship.x + ship.w > eb.x - 8 && ship.y < eb.y && ship.y + ship.h > eb.y - 8) {
      eb.dead = true; lives--;
      if (lives <= 0) { over = true; showMsg('Game over! Score ' + score, 'Play again'); }
    }
  }
  ebullets = ebullets.filter(b => !b.dead);
  for (const p of particles) { p.x += p.vx * dt; p.y += p.vy * dt; p.life -= dt; }
  particles = particles.filter(p => p.life > 0);
  hud('Score ' + score + '  Wave ' + wave, 'Lives ' + '♥'.repeat(Math.max(0, lives)));
}
function draw() {
  const s = dpr, w = innerWidth, h = innerHeight;
  ctx.setTransform(s, 0, 0, s, 0, 0);
  ctx.fillStyle = '#050812'; ctx.fillRect(0, 0, w, h);
  ctx.fillStyle = 'rgba(255,255,255,.35)';
  for (let i = 0; i < 40; i++) {
    const x = (i * 131) % w, y = (i * 71 + timeLeft * 30 * (1 + i % 3)) % h;
    ctx.fillRect(x, h - y, 2, 2);
  }
  ctx.fillStyle = '#38bdf8';
  for (const b of bullets) ctx.fillRect(b.x - 2, b.y - 12, 4, 12);
  ctx.fillStyle = '#fb7185';
  for (const b of ebullets) ctx.fillRect(b.x - 3, b.y, 6, 10);
  for (const e of enemies) { ctx.fillStyle = e.color; ctx.fillRect(e.x, e.y, e.w, e.h); ctx.fillStyle = '#fee2e2'; ctx.fillRect(e.x + 8, e.y + 10, 8, 6); ctx.fillRect(e.x + e.w - 16, e.y + 10, 8, 6); }
  ctx.fillStyle = '#fbbf24';
  for (const p of particles) ctx.fillRect(p.x, p.y, 4, 4);
  // ship
  const px = ship.x, py = ship.y;
  ctx.fillStyle = '#3b82f6';
  ctx.beginPath(); ctx.moveTo(px + 23, py); ctx.lineTo(px + 46, py + 46); ctx.lineTo(px + 23, py + 36); ctx.lineTo(px, py + 46); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#93c5fd'; ctx.fillRect(px + 18, py + 16, 10, 12);
}
let last = 0;
function loop(t) {
  const dt = Math.min(0.033, (t - last) / 1000 || 0); last = t;
  update(dt); draw();
  requestAnimationFrame(loop);
}
let dragX = null;
canvas.addEventListener('pointerdown', e => { e.preventDefault(); dragX = e.clientX; });
canvas.addEventListener('pointermove', e => { if (dragX === null) return; const dx = e.clientX - dragX; dragX = e.clientX; ship.x += dx * 1.15; });
canvas.addEventListener('pointerup', () => { dragX = null; });
canvas.addEventListener('pointercancel', () => { dragX = null; });
document.getElementById('next').onclick = reset;
reset();
requestAnimationFrame(loop);
"""


# ---------------------------------------------------------------- open world (top-down delivery driver)
_OPENWORLD_PADS = r"""
<div class="pad left" style="left:18px">
  <div style="display:flex;flex-direction:column;gap:8px;align-items:center">
    <div class="btn small" id="bU">&#9650;</div>
    <div style="display:flex;gap:8px"><div class="btn small" id="bL">&#9664;</div><div class="btn small" id="bD">&#9660;</div><div class="btn small" id="bR">&#9654;</div></div>
  </div>
</div>
"""

_OPENWORLD = r"""
const MAP = 2400;
let car, spots, buildings, score, timeLeft, over, target, combo;
function reset() {
  car = { x: MAP / 2, y: MAP / 2, angle: -Math.PI / 2, speed: 0 };
  buildings = []; spots = []; score = 0; timeLeft = 75; over = false; combo = 0;
  const rng = mulberry(42);
  for (let i = 0; i < 46; i++) {
    const w = 120 + rng() * 160, h = 110 + rng() * 150;
    const x = 80 + rng() * (MAP - 300), y = 80 + rng() * (MAP - 300);
    if (Math.abs(x - MAP / 2) < 200 && Math.abs(y - MAP / 2) < 200) continue;
    buildings.push({ x, y, w, h, c: ['#1e293b', '#243247', '#1c2a40'][i % 3] });
  }
  for (let i = 0; i < 8; i++) spots.push({ x: 150 + rng() * (MAP - 300), y: 150 + rng() * (MAP - 300), got: false });
  target = spots.find(s => !s.got);
  hideMsg();
}
function mulberry(a) {
  return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}
function inBuilding(x, y) {
  for (const b of buildings) if (x > b.x && x < b.x + b.w && y > b.y && y < b.y + b.h) return true;
  return false;
}
function update(dt) {
  if (over) return;
  timeLeft -= dt;
  if (timeLeft <= 0) { over = true; showMsg('Time up! Deliveries: ' + score, 'Drive again'); return; }
  const up = keys['arrowup'] || keys['w'] || keys['up'];
  const down = keys['arrowdown'] || keys['s'] || keys['down'];
  const left = keys['arrowleft'] || keys['a'] || keys['left'];
  const right = keys['arrowright'] || keys['d'] || keys['right'];
  if (left) car.angle -= 2.8 * dt;
  if (right) car.angle += 2.8 * dt;
  const acc = up ? 320 : (down ? -220 : 0);
  car.speed += acc * dt;
  car.speed *= Math.pow(0.6, dt * (up || down ? 0.4 : 2.2));
  car.speed = Math.max(-140, Math.min(360, car.speed));
  const nx = car.x + Math.cos(car.angle) * car.speed * dt;
  const ny = car.y + Math.sin(car.angle) * car.speed * dt;
  // collision with buildings (simple axis check, keep sliding)
  if (nx > 20 && nx < MAP - 20 && !inBuilding(nx, car.y)) car.x = nx; else car.speed *= 0.3;
  if (ny > 20 && ny < MAP - 20 && !inBuilding(car.x, ny)) car.y = ny; else car.speed *= 0.3;
  if (target && Math.hypot(car.x - target.x, car.y - target.y) < 46) {
    target.got = true; score++; timeLeft += 14;
    for (let i = 0; i < 4; i++) if (!spots.some(s => s.got === false)) spots.push({ x: 100 + Math.random() * (MAP - 200), y: 100 + Math.random() * (MAP - 200), got: false });
    target = spots.find(s => !s.got);
  }
  hud('Deliveries ' + score, 'Time ' + Math.ceil(timeLeft) + 's');
}
function draw() {
  const s = dpr, w = innerWidth, h = innerHeight;
  ctx.setTransform(s, 0, 0, s, 0, 0);
  ctx.fillStyle = '#0d1424'; ctx.fillRect(0, 0, w, h);
  // road grid
  ctx.strokeStyle = '#16233a'; ctx.lineWidth = 2;
  const camX = car.x - w / 2, camY = car.y - h / 2;
  for (let x = Math.floor(camX / 200) * 200; x < camX + w + 200; x += 200) {
    ctx.beginPath(); ctx.moveTo(x - camX, 0); ctx.lineTo(x - camX, h); ctx.stroke();
  }
  for (let y = Math.floor(camY / 200) * 200; y < camY + h + 200; y += 200) {
    ctx.beginPath(); ctx.moveTo(0, y - camY); ctx.lineTo(w, y - camY); ctx.stroke();
  }
  // world border
  ctx.strokeStyle = '#334155'; ctx.lineWidth = 6; ctx.strokeRect(-camX, -camY, MAP, MAP);
  for (const b of buildings) {
    ctx.fillStyle = b.c; ctx.fillRect(b.x - camX, b.y - camY, b.w, b.h);
    ctx.fillStyle = 'rgba(255,255,255,.05)'; ctx.fillRect(b.x - camX, b.y - camY, b.w, 8);
  }
  for (const sp of spots) {
    if (sp.got) continue;
    const pulse = 12 + Math.sin(performance.now() / 220) * 4;
    ctx.fillStyle = '#fbbf24'; ctx.beginPath(); ctx.arc(sp.x - camX, sp.y - camY, pulse, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#fef3c7'; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(sp.x - camX, sp.y - camY, pulse + 10, 0, Math.PI * 2); ctx.stroke();
  }
  // mission arrow to target
  if (target) {
    const ang = Math.atan2(target.y - car.y, target.x - car.x);
    ctx.save(); ctx.translate(w / 2, 60); ctx.rotate(ang);
    ctx.fillStyle = '#22c55e'; ctx.beginPath(); ctx.moveTo(18, 0); ctx.lineTo(-8, -10); ctx.lineTo(-8, 10); ctx.closePath(); ctx.fill();
    ctx.restore();
    const dist = Math.hypot(target.x - car.x, target.y - car.y);
    ctx.fillStyle = '#94a3b8'; ctx.font = (14 * dpr) + 'px system-ui'; ctx.textAlign = 'center';
    ctx.fillText(Math.round(dist / 10) + ' m', w / 2, 100);
  }
  // car
  ctx.save(); ctx.translate(w / 2, h / 2); ctx.rotate(car.angle + Math.PI / 2);
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(-17, -30, 34, 60);
  ctx.fillStyle = '#bfdbfe'; ctx.fillRect(-12, -18, 24, 16);
  ctx.fillStyle = '#fde68a'; ctx.fillRect(-14, -32, 8, 6); ctx.fillRect(6, -32, 8, 6);
  ctx.restore();
}
bindBtn('bU', () => keys['arrowup'] = true, () => keys['arrowup'] = false);
bindBtn('bD', () => keys['arrowdown'] = true, () => keys['arrowdown'] = false);
bindBtn('bL', () => keys['arrowleft'] = true, () => keys['arrowleft'] = false);
bindBtn('bR', () => keys['arrowright'] = true, () => keys['arrowright'] = false);
let last = 0;
function loop(t) {
  const dt = Math.min(0.033, (t - last) / 1000 || 0); last = t;
  update(dt); draw();
  requestAnimationFrame(loop);
}
document.getElementById('next').onclick = reset;
reset();
requestAnimationFrame(loop);
"""


# ---------------------------------------------------------------- 3D first-person maze (raycaster)
_3D = r"""
const MAPW = 15, MAPH = 15;
let map, px, py, ang, gems, total, exitX, exitY, won, steps;
const MAZE = [
  '###############',
  '#......#......#',
  '#.##.#.#.###..#',
  '#.#..#...#.#..#',
  '#.#.###.##.#..#',
  '#...#.....#...#',
  '###.#.#####.###',
  '#...#.#...#...#',
  '#.###.#.#.###.#',
  '#...#...#...#.#',
  '#.#.#####.#.#.#',
  '#.#.......#.#.#',
  '#.#####.###.#.#',
  '#.......#....E#',
  '###############'];
function reset() {
  map = MAZE.map(r => r.split(''));
  gems = []; total = 0;
  for (let y = 0; y < MAPH; y++) for (let x = 0; x < MAPW; x++) {
    if (map[y][x] === '.') {
      const h = ((x * 31 + y * 17) % 7);
      if (h === 0 || h === 3) { gems.push({ x, y, got: false }); total++; }
    }
    if (map[y][x] === 'E') { exitX = x + 0.5; exitY = y + 0.5; }
  }
  px = 1.5; py = 1.5; ang = 0; won = false; steps = 0;
  hideMsg();
}
function solid(x, y) {
  const cx = Math.floor(x), cy = Math.floor(y);
  if (cx < 0 || cy < 0 || cx >= MAPW || cy >= MAPH) return true;
  return map[cy][cx] === '#';
}
function move(fwd, strafe) {
  const sp = 2.6 * 0.016;
  const nx = px + Math.cos(ang) * fwd * sp + Math.cos(ang + Math.PI / 2) * strafe * sp;
  const ny = py + Math.sin(ang) * fwd * sp + Math.sin(ang + Math.PI / 2) * strafe * sp;
  if (!solid(nx, py)) px = nx;
  if (!solid(px, ny)) py = ny;
}
function update() {
  if (won) return;
  const dt = 1 / 60;
  if (keys['arrowleft'] || keys['a']) ang -= 2.4 * dt;
  if (keys['arrowright'] || keys['d']) ang += 2.4 * dt;
  if (keys['arrowup'] || keys['w']) move(1, 0);
  if (keys['arrowdown'] || keys['s']) move(-1, 0);
  if (keys['q']) move(0, -1);
  if (keys['e']) move(0, 1);
  for (const g of gems) {
    if (!g.got && Math.hypot(px - (g.x + 0.5), py - (g.y + 0.5)) < 0.55) { g.got = true; steps++; }
  }
  if (Math.hypot(px - exitX, py - exitY) < 0.6) {
    won = true;
    showMsg('You escaped the 3D maze! Gems ' + steps + ' / ' + total, 'Play again');
  }
}
function draw() {
  const s = dpr, w = innerWidth, h = innerHeight;
  ctx.setTransform(s, 0, 0, s, 0, 0);
  // ceiling and floor
  ctx.fillStyle = '#0b1220'; ctx.fillRect(0, 0, w, h / 2);
  ctx.fillStyle = '#111a2c'; ctx.fillRect(0, h / 2, w, h / 2);
  const cols = 160, cw = w / cols;
  const FOV = Math.PI / 3;
  for (let i = 0; i < cols; i++) {
    const a = ang - FOV / 2 + (i / cols) * FOV;
    const dx = Math.cos(a), dy = Math.sin(a);
    let dist = 0;
    let hit = false;
    while (dist < 20) {
      dist += 0.04;
      if (solid(px + dx * dist, py + dy * dist)) { hit = true; break; }
    }
    if (!hit) continue;
    const corr = dist * Math.cos(a - ang);
    const lh = Math.min(h, (h / Math.max(0.15, corr)) * 0.9);
    const shade = Math.max(30, 190 - corr * 22);
    const side = solid(px + dx * (dist - 0.06), py + dy * (dist - 0.06)) ? 0.8 : 1;
    ctx.fillStyle = 'rgb(' + Math.round(shade * 0.75 * side) + ',' + Math.round(shade * 0.9 * side) + ',' + Math.round(shade * 1.15 * side) + ')';
    ctx.fillRect(i * cw, h / 2 - lh / 2, cw + 1, lh);
  }
  // gems drawn as sprites sorted far to near
  const planes = [];
  for (const g of gems) {
    if (g.got) continue;
    const gx = g.x + 0.5 - px, gy = g.y + 0.5 - py;
    const dist = Math.hypot(gx, gy);
    const rel = Math.atan2(gy, gx) - ang;
    let r = Math.atan2(Math.sin(rel), Math.cos(rel));
    if (Math.abs(r) < FOV / 2 && dist > 0.2) {
      planes.push({ r, dist, kind: 'gem' });
    }
  }
  // exit portal marker
  {
    const gx = exitX - px, gy = exitY - py;
    const dist = Math.hypot(gx, gy);
    const rel = Math.atan2(gy, gx) - ang;
    let r = Math.atan2(Math.sin(rel), Math.cos(rel));
    if (Math.abs(r) < FOV / 2 && dist > 0.2) planes.push({ r, dist, kind: 'exit' });
  }
  planes.sort((a, b) => b.dist - a.dist);
  for (const p of planes) {
    const x = w / 2 + Math.tan(p.r) * (w / 2) / Math.tan(FOV / 2);
    const size = Math.min(220, (h / Math.max(0.3, p.dist)) * 0.45);
    if (p.kind === 'gem') {
      const pulse = size * (0.75 + Math.sin(performance.now() / 250) * 0.1);
      ctx.fillStyle = '#fbbf24'; ctx.beginPath();
      ctx.moveTo(x, h / 2 - pulse / 2); ctx.lineTo(x + pulse / 2, h / 2); ctx.lineTo(x, h / 2 + pulse / 2); ctx.lineTo(x - pulse / 2, h / 2); ctx.closePath(); ctx.fill();
    } else {
      const grd = ctx.createLinearGradient(x - size / 2, 0, x + size / 2, 0);
      grd.addColorStop(0, '#22c55e'); grd.addColorStop(1, '#a855f7');
      ctx.fillStyle = grd; ctx.fillRect(x - size / 2, h / 2 - size, size, size * 2);
    }
  }
  hud('Gems ' + steps + ' / ' + total, 'Find the green exit');
}
bindBtn('bL', () => keys['arrowleft'] = true, () => keys['arrowleft'] = false);
bindBtn('bR', () => keys['arrowright'] = true, () => keys['arrowright'] = false);
bindBtn('bU', () => keys['arrowup'] = true, () => keys['arrowup'] = false);
bindBtn('bD', () => keys['arrowdown'] = true, () => keys['arrowdown'] = false);
// touch drag to turn
let lastX = null;
canvas.addEventListener('pointerdown', e => { e.preventDefault(); lastX = e.clientX; });
canvas.addEventListener('pointermove', e => { if (lastX === null) return; ang += (e.clientX - lastX) * 0.006; lastX = e.clientX; });
canvas.addEventListener('pointerup', () => { lastX = null; });
canvas.addEventListener('pointercancel', () => { lastX = null; });
let acc = 0, lastT = performance.now();
function loop(t) {
  acc += Math.min(0.05, (t - lastT) / 1000); lastT = t;
  while (acc > 1 / 60) { update(); acc -= 1 / 60; }
  draw();
  requestAnimationFrame(loop);
}
document.getElementById('next').onclick = reset;
reset();
requestAnimationFrame(loop);
"""

_PAD3D = r"""
<div class="pad left"><div class="btn" id="bU">&#9650;</div><div class="btn" id="bD">&#9660;</div></div>
<div class="pad right"><div class="btn" id="bL">&#9664;</div><div class="btn" id="bR">&#9654;</div></div>
"""



# ---------------------------------------------------------------- builder
_BUILDER_PADS = """
<div class="pad left"><div class="btn" id="bU">&#9650;</div><div class="btn" id="bL">&#9664;</div><div class="btn" id="bR">&#9654;</div><div class="btn" id="bD">&#9660;</div></div>
<div class="pad right"><div class="btn small" id="bMode">&#128736;</div><div class="btn small" id="bSave">&#128190;</div><div class="btn small" id="bClear">&#129529;</div></div>
<div id="palBox" style="position:fixed;bottom:104px;left:50%;transform:translateX(-50%);display:flex;gap:6px;z-index:2;flex-wrap:wrap;justify-content:center;max-width:96vw"></div>
"""

_BUILDER = r"""
// Builder / remodel sandbox. engine_pipeline.design_map makes these maps from
// Solo's words — an injected map is exactly the one described, never random.
const INJECTED_MAP = /*__ENGINE_MAP__*/null;
const DEFAULT_MAP = {
  width: 14, height: 10, door: "bottom", name: "Cozy Room",
  grid: ["##############", "#............#", "#..t..c......#", "#............#",
         "#..b....k....#", "#............#", "#..s....p....#", "#............#",
         "#.....@......#", "######D#######"],
  legend: {"#": {label: "Wall", color: "#5b3a8e"}, ".": {label: "Floor", color: "#f6ead2"},
           "D": {label: "Door", color: "#e8a91c"}, "@": {label: "You start here", color: "#d43a2f"},
           "t": {label: "Table", color: "#b08968"}, "c": {label: "Chair", color: "#d4a373"},
           "b": {label: "Bed", color: "#7fb2d9"}, "k": {label: "Bookshelf", color: "#8a5a33"},
           "s": {label: "Sofa", color: "#c1554e"}, "p": {label: "Plant", color: "#57a639"}},
  pieces: {table: 1, chair: 1, bed: 1, bookshelf: 1, sofa: 1, plant: 1}
};
let bMap = INJECTED_MAP || JSON.parse(JSON.stringify(DEFAULT_MAP));
try {
  const saved = localStorage.getItem('jarvisBuilderMap');
  if (!INJECTED_MAP && saved) bMap = JSON.parse(saved);
} catch (e) {}
let bGrid = bMap.grid.map(row => row.split(''));
let bMode = 'edit', bSel = 't', bPlayer = null;
function bFindStart() {
  for (let y = 0; y < bGrid.length; y++) for (let x = 0; x < bGrid[y].length; x++)
    if (bGrid[y][x] === '@') return { x, y };
  return { x: 1, y: 1 };
}
bPlayer = bFindStart();
function bCell() {
  return Math.max(8, Math.floor(Math.min(W / bMap.width, (H - 190) / bMap.height)));
}
function bDraw() {
  ctx.fillStyle = '#0b0f19'; ctx.fillRect(0, 0, W, H);
  const ts = bCell(), ox = Math.floor((W - ts * bMap.width) / 2), oy = 64 * dpr;
  for (let y = 0; y < bMap.height; y++) for (let x = 0; x < bMap.width; x++) {
    const ch = bGrid[y][x], info = bMap.legend[ch] || bMap.legend['.'];
    ctx.fillStyle = info.color; ctx.fillRect(ox + x * ts + 1, oy + y * ts + 1, ts - 2, ts - 2);
    if (ch !== '.' && ch !== '#') {
      ctx.fillStyle = 'rgba(0,0,0,.55)'; ctx.font = 'bold ' + Math.floor(ts * 0.52) + 'px sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(ch === 'D' ? '🚪' : ch === '@' ? '•' : ch.toUpperCase(), ox + x * ts + ts / 2, oy + y * ts + ts / 2);
    }
  }
  if (bMode === 'walk') {
    ctx.font = Math.floor(ts * 0.9) + 'px serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('🐻', ox + bPlayer.x * ts + ts / 2, oy + bPlayer.y * ts + ts / 2);
  }
  const sel = (bMap.legend[bSel] || {}).label || bSel;
  hud(bMode === 'edit' ? '🛠 Build mode — painting: ' + sel : '🚶 Walk mode — reach the door!', bMap.name || 'Jarvis Builder');
}
function bPaint(cx, cy) {
  const ts = bCell(), ox = Math.floor((W - ts * bMap.width) / 2), oy = 64 * dpr;
  const x = Math.floor((cx * dpr - ox) / ts), y = Math.floor((cy * dpr - oy) / ts);
  if (x < 0 || y < 0 || x >= bMap.width || y >= bMap.height) return;
  if (bMode === 'walk') { bStep(Math.sign(x - bPlayer.x), Math.sign(y - bPlayer.y)); return; }
  if (bSel === '@') {
    const s = bFindStart(); if (bGrid[s.y][s.x] === '@') bGrid[s.y][s.x] = '.';
  }
  bGrid[y][x] = bSel;
  if (bSel === '@') bPlayer = { x, y };
  bDraw();
}
function bStep(dx, dy) {
  if (bMode !== 'walk') return;
  if (dx && dy) dy = 0;
  const nx = bPlayer.x + dx, ny = bPlayer.y + dy;
  if (nx < 0 || ny < 0 || nx >= bMap.width || ny >= bMap.height) return;
  if (bGrid[ny][nx] === '#') return;
  bPlayer = { x: nx, y: ny };
  if (bGrid[ny][nx] === 'D') showMsg('You did it — the room is remodeled!', 'Keep building');
  bDraw();
}
function bBuildPalette() {
  const box = document.getElementById('palBox');
  box.innerHTML = '';
  for (const ch of Object.keys(bMap.legend)) {
    if (ch === '@') continue;
    const info = bMap.legend[ch];
    const b = document.createElement('button');
    b.textContent = (ch === 'D' ? '🚪 ' : '') + info.label;
    b.style.cssText = 'border-radius:999px;border:2px solid ' + (bSel === ch ? '#fff' : 'rgba(255,255,255,.25)') +
      ';background:' + info.color + ';color:#111;font-size:13px;padding:6px 10px;cursor:pointer';
    b.addEventListener('pointerdown', e => { e.preventDefault(); bSel = ch; bMode = 'edit'; bBuildPalette(); bDraw(); });
    box.appendChild(b);
  }
}
canvas.addEventListener('pointerdown', e => bPaint(e.clientX, e.clientY));
bindBtn('bU', () => bStep(0, -1)); bindBtn('bD', () => bStep(0, 1));
bindBtn('bL', () => bStep(-1, 0)); bindBtn('bR', () => bStep(1, 0));
bindBtn('bMode', () => { bMode = bMode === 'edit' ? 'walk' : 'edit'; if (bMode === 'walk') bPlayer = bFindStart(); bDraw(); });
bindBtn('bSave', () => {
  try { localStorage.setItem('jarvisBuilderMap', JSON.stringify({ ...bMap, grid: bGrid.map(r => r.join('')) })); } catch (e) {}
  hud('💾 Saved this map on this device', '');
});
bindBtn('bClear', () => {
  for (let y = 1; y < bMap.height - 1; y++) for (let x = 1; x < bMap.width - 1; x++) bGrid[y][x] = '.';
  bDraw();
});
setInterval(() => {
  if (keys['arrowup'] || keys['w']) bStep(0, -1);
  if (keys['arrowdown'] || keys['s']) bStep(0, 1);
  if (keys['arrowleft'] || keys['a']) bStep(-1, 0);
  if (keys['arrowright'] || keys['d']) bStep(1, 0);
}, 140);
bBuildPalette();
bDraw();
addEventListener('resize', bDraw);
"""

TEMPLATES = {
    "platformer": (_PLATFORMER_PADS, _PLATFORMER),
    "runner": (_RUNNER_PADS, _RUNNER),
    "shooter": ("", _SHOOTER),
    "openworld": (_OPENWORLD_PADS, _OPENWORLD),
    "3d": (_PAD3D, _3D),
    "builder": (_BUILDER_PADS, _BUILDER),
}


def _human3d_page(title=""):
    """Real human characters game: MakeHuman CC0 models (human_kit/),
    customize skin/hair/clothes/shoes/body, Idle/Walk/Run, NPCs to talk to.
    The kit is embedded so the created game is one self-contained file."""
    import os
    kit_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "human_kit")
    parts = []
    for name in ("three.min.js", "GLTFLoader.js", "SkeletonUtils.js",
                 "pako.min.js", "human-woman.js", "human-man.js", "human_game.js"):
        with open(os.path.join(kit_dir, name), encoding="utf-8") as fh:
            parts.append("<script>" + fh.read().replace("</script>", "<\\/script>") + "</script>")
    safe = html_lib.escape(title or "Jarvis real human game")
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{safe}</title><style>body{{margin:0;background:#120202;"
            "color:#ffe9e6;font-family:sans-serif;text-align:center}"
            "button{background:#ff2a2a;color:#fff;border:0;padding:10px 14px;"
            "border-radius:6px}canvas{max-width:96vw}</style></head><body>"
            f"<h1>{safe}</h1><p>Real human characters (MakeHuman CC0) — "
            "customize skin, hair, clothes, shoes and body. Made with Jarvis, "
            "free in the Bear Den.</p>" + "".join(parts) + "</body></html>")


def make_page(genre, title=""):
    """Return one complete HTML page for a game genre, or None for an unknown genre."""
    genre = (genre or "").strip().lower()
    if genre in ("human3d", "human", "realistic", "city3d"):
        return _human3d_page(title)
    if genre not in TEMPLATES:
        return None
    pads, js = TEMPLATES[genre]
    return _page(title or f"Jarvis {genre} game", pads, js)
