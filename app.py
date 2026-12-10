# Khel Adda - 2 player online games + live chat
# Sirf yahi ek file chahiye. Website (HTML) isi ke andar hai.
# Sirf Python standard library. Koi pip install nahi chahiye.
import json, os, random, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

PORT = int(os.environ.get("SERVER_PORT") or os.environ.get("PORT") or 8080)
CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
cv = threading.Condition()
users, codes = {}, {}


def push(uid, msg):
    u = users.get(uid)
    if u:
        u["q"].append(msg)
        cv.notify_all()


def unpair(uid):
    u = users.get(uid)
    if u and u["partner"]:
        p = users.get(u["partner"])
        if p:
            p["partner"] = None
            push(p["id"], {"t": "left"})
        u["partner"] = None


def remove(uid):
    unpair(uid)
    u = users.pop(uid, None)
    if u:
        codes.pop(u["code"], None)


def janitor():
    while True:
        time.sleep(10)
        with cv:
            now = time.time()
            for uid in [k for k, u in users.items() if now - u["seen"] > 45]:
                remove(uid)


def handle_post(path, data):
    if path == "/api/new":
        uid = os.urandom(8).hex()
        code = "".join(random.choices(CHARS, k=5))
        while code in codes:
            code = "".join(random.choices(CHARS, k=5))
        users[uid] = {"id": uid, "code": code, "partner": None, "q": [], "seen": time.time()}
        codes[code] = uid
        return {"id": uid, "code": code}
    uid = data.get("id")
    u = users.get(uid)
    if not u:
        return {"error": "gone"}
    u["seen"] = time.time()
    if path == "/api/join":
        tid = codes.get(str(data.get("code", "")).upper().strip())
        if not tid:
            return {"error": "Ye code nahi mila. Code check karo."}
        if tid == uid:
            return {"error": "Apna nahi, dost ka code daalo."}
        if users[tid]["partner"]:
            return {"error": "Ye dost abhi kisi aur ke saath khel raha hai."}
        unpair(uid)
        u["partner"], users[tid]["partner"] = tid, uid
        push(tid, {"t": "paired", "role": 0})
        push(uid, {"t": "paired", "role": 1})
        return {"ok": True}
    if path == "/api/send":
        if not u["partner"]:
            return {"error": "Koi dost juda nahi hai."}
        push(u["partner"], {"t": "data", "d": data.get("d")})
        return {"ok": True}
    if path == "/api/leave":
        remove(uid)
        return {"ok": True}
    return {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_body(self, body, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def reply(self, obj):
        self.send_body(json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/poll":
            uid = parse_qs(url.query).get("id", [""])[0]
            with cv:
                u = users.get(uid)
                if not u:
                    msgs = None
                else:
                    end = time.time() + 20
                    while not u["q"] and time.time() < end and uid in users:
                        u["seen"] = time.time()
                        cv.wait(end - time.time())
                    msgs, u["q"] = u["q"], []
                    u["seen"] = time.time()
            return self.reply({"gone": True} if msgs is None else {"msgs": msgs})
        self.send_body(HTML.encode("utf-8"), "text/html; charset=utf-8")

    def do_POST(self):
        n = min(int(self.headers.get("Content-Length") or 0), 65536)
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            data = {}
        with cv:
            result = handle_post(urlparse(self.path).path, data)
        self.reply(result)


HTML = r"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Khel Adda</title>
<link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Nunito:wght@600;800&display=swap" rel="stylesheet">
<style>
:root{color-scheme:dark;--bg:#160E2A;--card:#251846;--card2:#33225F;--ink:#F6F1FF;--soft:#A99BC9;--gold:#FFC94D;--p0:#FF5D8F;--p1:#36E2D4}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:radial-gradient(circle at 15% 0,#3A1F6E 0,transparent 55%),var(--bg);color:var(--ink);font:600 16px/1.4 Nunito,system-ui,sans-serif;padding:max(16px,env(safe-area-inset-top)) 14px max(16px,env(safe-area-inset-bottom))}
h1,h2,.brand,#status,.score,.code{font-family:"Lilita One",Nunito,sans-serif;font-weight:400;margin:0}
button{font:inherit;font-weight:800;cursor:pointer;border:0;border-radius:14px;padding:11px 16px;background:var(--gold);color:#2A1A00}
button.ghost{background:var(--card2);color:var(--ink)}
button:disabled{opacity:.35;cursor:default}
button:focus-visible,input:focus-visible{outline:3px solid var(--p1);outline-offset:2px}
input{font:inherit;border:2px solid var(--card2);background:var(--bg);color:var(--ink);border-radius:14px;padding:11px 14px;width:100%}
.hide{display:none!important}
.wrap{max-width:1060px;margin:0 auto}
.top{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}
.brand{font-size:1.9rem;color:var(--gold)}
.panel{background:var(--card);border-radius:22px;padding:18px}
.soft{color:var(--soft)}.center{text-align:center}
.c0{color:var(--p0)}.c1{color:var(--p1)}
#intro{position:fixed;inset:0;z-index:9;background:var(--bg);display:grid;place-items:center;transition:opacity .5s}
#intro.out{opacity:0;pointer-events:none}
.logo{display:flex;gap:12px;justify-content:center;margin-bottom:20px}
.tile{width:68px;height:68px;border-radius:18px;display:grid;place-items:center;font:2.6rem "Lilita One";animation:pop .6s cubic-bezier(.3,1.6,.5,1) both}
.tile:nth-child(1){background:var(--p0);animation-delay:.1s}
.tile:nth-child(2){background:var(--gold);color:#2A1A00;animation-delay:.35s}
.tile:nth-child(3){background:var(--p1);color:#04302C;animation-delay:.6s}
.introTitle{font-size:3.4rem;text-align:center;animation:rise .7s .9s both}
.bar{width:230px;height:8px;border-radius:9px;background:var(--card2);margin:20px auto 0;overflow:hidden}
.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--p0),var(--gold),var(--p1));animation:fill 2.7s .2s linear both}
@keyframes pop{from{transform:scale(0) rotate(-45deg)}}
@keyframes rise{from{opacity:0;transform:translateY(24px)}}
@keyframes fill{from{width:0}to{width:100%}}
@media (prefers-reduced-motion:reduce){.tile,.introTitle{animation:none}}
#lobby{max-width:440px;margin:5vh auto 0;text-align:center}
.code{font-size:3.4rem;letter-spacing:10px;color:var(--gold);margin:6px 0}
.row{display:flex;gap:8px;margin-top:10px}
#joinCode{text-align:center;letter-spacing:6px;text-transform:uppercase;font-size:1.3rem}
#lobbyMsg{min-height:1.4em;margin:10px 0 0}
#room{display:grid;gap:14px}
@media(min-width:860px){#room{grid-template-columns:1fr 330px}}
.menu{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin-top:12px}
.gcard{background:var(--card2);color:var(--ink);padding:18px 10px;border-radius:18px}
.gcard b{display:block;font-size:2.3rem;margin-bottom:4px}
.ghead{display:flex;justify-content:space-between;align-items:center;gap:8px}
#status{font-size:1.5rem;text-align:center;margin:12px 0}
.grid{display:grid;gap:6px;max-width:440px;margin:0 auto}
.cell{aspect-ratio:1;padding:0;background:var(--bg);color:var(--ink);border-radius:12px;font:2.6rem "Lilita One";display:grid;place-items:center}
.cell.p0{color:var(--p0)}.cell.p1{color:var(--p1)}
.disc .cell{border-radius:50%}
.disc .cell.p0{background:var(--p0)}.disc .cell.p1{background:var(--p1)}
.hl{box-shadow:0 0 0 4px var(--gold)}
.mem .cell{font-size:2rem;background:var(--card2);border-radius:12px}
.mem .cell.open{background:var(--bg)}.mem .cell.done{opacity:.35}
.big{font-size:3rem;margin:10px 0}
.btns{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:12px}
.score{display:flex;justify-content:center;gap:28px;font-size:1.4rem;margin-bottom:6px}
.chat{display:flex;flex-direction:column;height:500px}
@media(max-width:859px){.chat{height:360px}}
#msgs{flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:6px;margin:10px 0}
.m{max-width:82%;padding:7px 12px;border-radius:16px;overflow-wrap:anywhere}
.m.me{align-self:flex-end;background:var(--gold);color:#2A1A00;border-bottom-right-radius:4px}
.m.them{align-self:flex-start;background:var(--card2);border-bottom-left-radius:4px}
.m.sys{align-self:center;color:var(--soft);font-size:.85rem}
#room.solo{grid-template-columns:1fr!important}#room.solo .chat{display:none}
.rwrap{position:relative;max-width:520px;margin:10px auto 0}
#rc{display:block;width:100%;border-radius:18px;background:#1d3b22;touch-action:none}
.pad{display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;margin-top:10px;user-select:none}
.pad button{padding:16px 0;font-size:1.4rem;touch-action:none}
.res{position:absolute;inset:0;background:rgba(10,6,22,.86);border-radius:18px;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:6px;padding:20px}
.res ol{font:1.2rem "Lilita One";margin:8px 0;padding-left:28px}
</style>
</head>
<body>
<div id="intro"><div>
  <div class="logo"><div class="tile">X</div><div class="tile">★</div><div class="tile">O</div></div>
  <h1 class="introTitle">Khel Adda</h1>
  <div class="bar"><i></i></div>
</div></div>

<div class="wrap">
  <div class="top"><div class="brand">Khel Adda</div><div id="who" class="soft"></div></div>

  <section id="lobby" class="panel">
    <input id="myName" maxlength="12" placeholder="Apna naam likho" style="text-align:center;margin-bottom:16px">
    <div class="soft">Tumhara code</div>
    <div class="code" id="myCode">…</div>
    <p class="soft">Ye code dost ko bhejo, ya dost ka code yahan daalo</p>
    <div class="row">
      <input id="joinCode" maxlength="5" placeholder="CODE" autocomplete="off">
      <button id="joinBtn">Judo</button>
    </div>
    <p id="lobbyMsg" class="soft"></p>
    <button class="ghost" id="soloBtn" style="width:100%">Akele khelo (computer ke saath)</button>
  </section>

  <section id="room" class="hide">
    <div class="panel" id="gameArea"></div>
    <div class="panel chat">
      <h2>Live chat</h2>
      <div id="msgs"></div>
      <form class="row" id="chatForm" style="margin:0">
        <input id="chatInput" maxlength="300" placeholder="Message likho…" autocomplete="off">
        <button type="submit">Bhejo</button>
      </form>
    </div>
  </section>
</div>

<script>
const $ = id => document.getElementById(id);
const rnd = n => Math.floor(Math.random() * n);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const post = (p, b) => fetch('/api/' + p, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(b)}).then(r => r.json());
let ID, ME, G = null, S = null, SOLO = false, FN = 'Dost', botT, R = null;
const myName = () => ($('myName').value.trim() || 'Tum').slice(0, 12);
const OPP = () => SOLO ? 'Computer' : FN;

/* ---------- Games ---------- */
function findLine(b, w, h, n, i) {
  const x = i % w, y = Math.floor(i / w), p = b[i];
  for (const [dx, dy] of [[1,0],[0,1],[1,1],[1,-1]]) {
    const L = [i];
    for (const s of [1, -1]) {
      let cx = x + dx*s, cy = y + dy*s;
      while (cx >= 0 && cx < w && cy >= 0 && cy < h && b[cy*w+cx] === p) { L.push(cy*w+cx); cx += dx*s; cy += dy*s; }
    }
    if (L.length >= n) return L;
  }
  return null;
}
function gridGame(name, icon, w, h, need, gravity, cls) {
  return { name, icon,
    init: () => ({ b: Array(w*h).fill(null), turn: rnd(2), win: null, line: [] }),
    view: s => `<div class="grid ${cls}" style="grid-template-columns:repeat(${w},1fr)">` +
      s.b.map((v, i) => `<button class="cell ${v === null ? '' : 'p'+v} ${s.line.includes(i) ? 'hl' : ''}" onclick="act(${i})">${!cls && v !== null ? 'XO'[v] : ''}</button>`).join('') + '</div>',
    ai(s) {
      const mv = [];
      if (gravity) { for (let c = 0; c < w; c++) if (s.b[c] === null) mv.push(c); } else s.b.forEach((v, i) => v === null && mv.push(i));
      const land = m => { if (!gravity) return m; for (let r = h-1; r >= 0; r--) if (s.b[r*w+m] === null) return r*w+m; };
      for (const p of [1, 0]) for (const m of mv) { const i = land(m), b = s.b.slice(); b[i] = p; if (findLine(b, w, h, need, i)) return m; }
      let best = mv[0], bs = -1e9;
      for (const m of mv) { const i = land(m), x = i % w, y = Math.floor(i / w);
        let sc = Math.random()*2 - Math.abs(x - (w-1)/2) - Math.abs(y - (h-1)/2) * .5;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const X = x+dx, Y = y+dy; if (X >= 0 && X < w && Y >= 0 && Y < h && s.b[Y*w+X] !== null) sc += 1.5; }
        if (sc > bs) { bs = sc; best = m; } }
      return best;
    },
    act(s, i) {
      if (gravity) { const c = i % w; i = -1; for (let r = h-1; r >= 0; r--) if (s.b[r*w+c] === null) { i = r*w+c; break; } }
      if (i < 0 || s.b[i] !== null) return;
      s.b[i] = s.turn;
      const L = findLine(s.b, w, h, need, i);
      if (L) { s.win = s.turn; s.line = L; } else if (s.b.every(v => v !== null)) s.win = 'draw'; else s.turn ^= 1;
      return 1;
    } };
}
const score = s => `<div class="score"><span class="c${ME}">Tum ${s.sc[ME]}</span><span class="c${ME^1}">${OPP()} ${s.sc[ME^1]}</span></div>`;
const RPS = ['✊','✋','✌️'], DIE = ['⚀','⚁','⚂','⚃','⚄','⚅'], EM = ['🍕','🚀','🐯','🎸','⚽','🌈','🍩','👑'];

const GAMES = {
  race: { name:'Turbo Race', icon:'🏎️', race:1 },
  ttt: gridGame('Zero Kata', '⭕', 3, 3, 3, false, ''),
  c4: gridGame('Char Line', '🔴', 7, 6, 4, true, 'disc'),
  gomoku: gridGame('Paanch Line', '⚫', 10, 10, 5, false, 'disc'),
  rps: { name:'Pathar Kagaz Kainchi', icon:'✊', free:1,
    init: () => ({ pick:[null,null], sc:[0,0], last:null, round:1, win:null }),
    settle(s) {
      if (s.pick[0] === null || s.pick[1] === null) return;
      const [a, b] = s.pick, r = (a - b + 3) % 3;
      if (r) s.sc[r - 1]++;
      s.last = [a, b, r]; s.pick = [null, null]; s.round++;
      if (s.sc[0] >= 3) s.win = 0; else if (s.sc[1] >= 3) s.win = 1;
    },
    merge(l, s) { if (l.round === s.round && l.pick[ME] !== null) s.pick[ME] = l.pick[ME]; this.settle(s); return s; },
    act(s, a) { if (s.pick[ME] !== null) return; s.pick[ME] = a; if (SOLO) s.pick[1] = rnd(3); this.settle(s); return 1; },
    status: s => s.pick[ME] !== null ? 'Dost ka intezaar…' : 'Apna haath chuno',
    view: s => { const l = s.last;
      return score(s) + (l ? `<div class="center big">${RPS[l[ME]]} vs ${RPS[l[ME^1]]}</div><p class="center soft">${l[2] === 0 ? 'Ye round barabar' : (l[2] === 1) === (ME === 0) ? 'Ye round tumhara' : 'Ye round dost ka'}</p>` : '<p class="center soft">Pehle 3 round jeeto</p>') +
        `<div class="btns">${RPS.map((e, i) => `<button class="ghost" style="font-size:2.4rem" onclick="act(${i})">${e}</button>`).join('')}</div>`; } },
  mem: { name:'Memory Jodi', icon:'🃏',
    init: () => ({ c:[...EM, ...EM].sort(() => Math.random() - .5), open:[], done:[], sc:[0,0], turn:rnd(2), win:null }),
    view: s => score(s) + `<div class="grid mem" style="grid-template-columns:repeat(4,1fr)">` + s.c.map((e, i) => {
      const o = s.open.includes(i) || s.done.includes(i);
      return `<button class="cell ${o ? 'open' : ''} ${s.done.includes(i) ? 'done' : ''}" onclick="act(${i})">${o ? e : ''}</button>`; }).join('') + '</div>',
    ai: s => { const c = []; s.c.forEach((_, i) => { if (!s.done.includes(i) && !(s.open.length < 2 && s.open.includes(i))) c.push(i); }); return c[rnd(c.length)]; },
    act(s, i) {
      if (s.done.includes(i)) return;
      if (s.open.length === 2) s.open = [];
      if (s.open.includes(i)) return;
      s.open.push(i);
      if (s.open.length === 2) {
        const [a, b] = s.open;
        if (s.c[a] === s.c[b]) { s.done.push(a, b); s.sc[s.turn]++; s.open = [];
          if (s.done.length === 16) s.win = s.sc[0] === s.sc[1] ? 'draw' : s.sc[0] > s.sc[1] ? 0 : 1; }
        else s.turn ^= 1;
      }
      return 1;
    } },
  pig: { name:'Dice Race', icon:'🎲',
    init: () => ({ sc:[0,0], cur:0, die:null, turn:rnd(2), win:null }),
    view: s => score(s) + `<p class="center soft">50 pehle banao. 1 aaya to is baari ke points gaye.</p><div class="center" style="font-size:5rem">${s.die ? DIE[s.die-1] : '🎲'}</div><p class="center">Is baari: ${s.cur}</p><div class="btns"><button onclick="act('roll')">Roll karo</button><button class="ghost" onclick="act('hold')">Points rakh lo</button></div>`,
    ai: s => s.cur < 15 && s.sc[1] + s.cur < 50 ? 'roll' : 'hold',
    act(s, a) {
      if (a === 'roll') { const d = 1 + rnd(6); s.die = d; if (d === 1) { s.cur = 0; s.turn ^= 1; } else s.cur += d; }
      else { if (!s.cur) return; s.sc[s.turn] += s.cur; s.cur = 0; if (s.sc[s.turn] >= 50) s.win = s.turn; else s.turn ^= 1; }
      return 1;
    } },
  nim: { name:'Teeli Nim', icon:'🥢',
    init: () => ({ n:21, turn:rnd(2), win:null }),
    view: s => `<p class="center soft">1 se 3 teeli uthao. Aakhri teeli uthane wala haarega.</p><div class="center" style="font-size:1.8rem;line-height:1.6">${'🥢'.repeat(s.n)}</div><p class="center">${s.n} bachi hain</p><div class="btns">${[1,2,3].map(k => `<button onclick="act(${k})" ${k > s.n ? 'disabled' : ''}>${k} uthao</button>`).join('')}</div>`,
    ai: s => Math.min((s.n - 1) % 4 || 1 + rnd(3), s.n),
    act(s, k) { if (k > s.n) return; s.n -= k; if (s.n === 0) s.win = s.turn ^ 1; else s.turn ^= 1; return 1; } }
};

/* ---------- Game flow ---------- */
function statusText() {
  if (S.win !== null) return S.win === 'draw' ? 'Barabari 🤝' : S.win === ME ? 'Tum jeet gaye! 🏆' : OPP() + ' jeet gaya 😅';
  const g = GAMES[G];
  if (g.status) return g.status(S);
  return S.turn === ME ? 'Tumhari baari' : OPP() + ' ki baari';
}
function draw() {
  stopRace();
  const a = $('gameArea');
  if (!G) {
    a.innerHTML = `<h2>Game chuno</h2><p class="soft">Jo bhi chunoge, dost ki screen par bhi khul jayega.</p><div class="menu">` +
      Object.entries(GAMES).map(([k, g]) => `<button class="gcard" onclick="choose('${k}')"><b>${g.icon}</b>${g.name}</button>`).join('') + '</div>';
    return;
  }
  const g = GAMES[G];
  if (g.race) return raceView(a);
  a.innerHTML = `<div class="ghead"><h2>${g.icon} ${g.name}</h2><button class="ghost" onclick="toMenu()">Saare games</button></div>
    <div id="status">${statusText()}</div>${g.view(S)}` +
    (S.win !== null ? `<div class="btns"><button onclick="choose(G)">Dobara khelo</button></div>` : '');
}
function choose(k) { G = k; S = GAMES[k].init ? GAMES[k].init() : {seed: rnd(1e9)}; send({t:'game', g:k, s:S}); draw(); bot(); }
function toMenu() { G = null; S = null; send({t:'menu'}); draw(); }
function act(a) {
  const g = GAMES[G];
  if (!S || S.win !== null || (!g.free && S.turn !== ME)) return;
  const s = structuredClone(S);
  if (g.act(s, a)) { S = s; send({t:'state', s}); draw(); bot(); }
}

/* ---------- Network ---------- */
function send(d) { if (!SOLO) post('send', {id: ID, d}); }
function handle(m) {
  if (m.t === 'paired') {
    ME = m.role; SOLO = false; FN = 'Dost'; G = null; S = null; $('msgs').innerHTML = '';
    $('lobby').classList.add('hide'); $('room').classList.remove('hide');
    $('who').innerHTML = `Tum <span class="c${ME}">${'XO'[ME]} ●</span>`;
    addMsg('Dost jud gaya! Game chuno aur chat karo.', 'sys'); draw(); send({t:'hi', n: myName()});
  }
  if (m.t === 'left') {
    G = null; stopRace();
    $('room').classList.add('hide'); $('lobby').classList.remove('hide'); $('who').textContent = '';
    lobbyMsg('Dost chala gaya. Naye code se phir judo.');
  }
  if (m.t === 'data') {
    const d = m.d;
    if (d.t === 'chat') addMsg(d.m, 'them');
    if (d.t === 'hi') { FN = String(d.n).slice(0, 12); addMsg(FN + ' aa gaya!', 'sys'); }
    if (d.t === 'car' && R) R.fr = {x: d.x, d: d.d};
    if (d.t === 'game') { G = d.g; S = d.s; draw(); }
    if (d.t === 'menu') { G = null; S = null; draw(); }
    if (d.t === 'state' && G) { const g = GAMES[G]; S = g.merge ? g.merge(S, d.s) : d.s; draw(); }
  }
}
async function register() { const r = await post('new', {}); ID = r.id; $('myCode').textContent = r.code; }
async function poll() {
  for (;;) {
    try {
      const r = await fetch('/api/poll?id=' + ID).then(r => r.json());
      if (r.gone) { await register(); continue; }
      r.msgs.forEach(handle);
    } catch (e) { await sleep(1500); }
  }
}
function lobbyMsg(t) { $('lobbyMsg').textContent = t; }

$('joinBtn').onclick = async () => {
  const code = $('joinCode').value.trim().toUpperCase();
  if (code.length !== 5) return lobbyMsg('5 akshar ka code daalo.');
  lobbyMsg('Jod rahe hain…');
  const r = await post('join', {id: ID, code});
  if (r.error) lobbyMsg(r.error);
};
$('joinCode').onkeydown = e => { if (e.key === 'Enter') $('joinBtn').click(); };

/* ---------- Chat ---------- */
function addMsg(text, who) {
  const div = document.createElement('div');
  div.className = 'm ' + who;
  div.textContent = String(text).slice(0, 300);
  $('msgs').appendChild(div);
  $('msgs').scrollTop = $('msgs').scrollHeight;
}
$('chatForm').onsubmit = e => {
  e.preventDefault();
  const t = $('chatInput').value.trim();
  if (!t) return;
  send({t:'chat', m:t}); addMsg(t, 'me'); $('chatInput').value = '';
};


/* ---------- Solo mode ---------- */
$('soloBtn').onclick = () => {
  SOLO = true; ME = 0; G = null; S = null;
  $('lobby').classList.add('hide'); $('room').classList.remove('hide'); $('room').classList.add('solo');
  $('who').innerHTML = '<button class="ghost" onclick="location.reload()">Lobby</button>';
  draw();
};
function bot() { if (!SOLO) return; clearTimeout(botT); botT = setTimeout(botTick, 650); }
function botTick() {
  if (!G || !S || S.win !== null) return;
  const g = GAMES[G];
  if (g.free || g.race || S.turn !== 1) return;
  const s = structuredClone(S);
  if (g.act(s, g.ai(s))) { S = s; draw(); }
  bot();
}

/* ---------- Turbo Race ---------- */
const RACE_T = 360, LANES = 4, LW = 72, PX = 7, COL = ['#FF5D8F', '#36E2D4', '#FFC94D', '#8C6CFF', '#FF8A3D', '#4ADE80', '#60A5FA'];
function stopRace() { if (R) { cancelAnimationFrame(R.raf); removeEventListener('keydown', R.kd); removeEventListener('keyup', R.ku); R = null; } }
function seeded(a) { return () => { a = (a * 1664525 + 1013904223) % 4294967296; return a / 4294967296; }; }
function raceView(a) {
  a.innerHTML = `<div class="ghead"><h2>🏎️ Turbo Race</h2><button class="ghost" onclick="toMenu()">Saare games</button></div>
  <div class="rwrap"><canvas id="rc"></canvas><div id="res"></div></div>
  <div class="pad"><button class="ghost" data-k="l">◀</button><button class="ghost" data-k="b">🛑</button><button data-k="n">🔥</button><button class="ghost" data-k="r">▶</button></div>
  <p class="center soft">Keyboard: ← → steer, ↑ nitro, ↓ brake. 6 minute race, sabse aage raho.</p>`;
  startRace(S.seed);
}
function startRace(seed) {
  const cv = $('rc'), ctx = cv.getContext('2d');
  const W = cv.width = Math.min(cv.parentElement.clientWidth, 520), H = cv.height = Math.max(420, Math.min(innerHeight - 260, 640));
  const rand = seeded(seed), RX = (W - LANES * LW) / 2, RW = LANES * LW, lx = l => RX + LW * l + LW / 2;
  const used = SOLO ? [0] : [0, 1];
  const bots = ['Blaze', 'Viper', 'Ghost', 'Nitro', 'Storm'].map((n, i) => ({ n, c: COL[i + 2], v: 63 + rand() * 9, ph: rand() * 6, off: -(i + 1) * 14, ln: Array.from({length: 50}, () => Math.floor(rand() * LANES)) }));
  const traffic = Array.from({length: 140}, (_, i) => ({ d0: 180 + i * 150 + rand() * 90, l: Math.floor(rand() * LANES), c: ['#d8dee9', '#a3b1c6', '#f1f5f9'][i % 3] }));
  const me = { x: lx(ME === 0 ? 1 : 2), d: 0, v: 0, nitro: 100, hit: 0, n: myName(), c: COL[ME] };
  const keys = {}, t0 = performance.now();
  let last = t0, sent = 0, done = false;
  R = { raf: 0, fr: null, frs: null };
  const map = { ArrowLeft: 'l', a: 'l', ArrowRight: 'r', d: 'r', ArrowUp: 'n', w: 'n', ArrowDown: 'b', s: 'b' };
  R.kd = e => { if (map[e.key]) { keys[map[e.key]] = 1; e.preventDefault(); } };
  R.ku = e => { if (map[e.key]) keys[map[e.key]] = 0; };
  addEventListener('keydown', R.kd); addEventListener('keyup', R.ku);
  document.querySelectorAll('.pad button').forEach(b => {
    b.onpointerdown = e => { e.preventDefault(); keys[b.dataset.k] = 1; };
    b.onpointerup = b.onpointerleave = b.onpointercancel = () => keys[b.dataset.k] = 0;
  });
  const botAt = (b, t) => { t = Math.max(t, 0); const k = Math.floor(t / 8), f = Math.min(1, (t % 8) / 1.5);
    const from = k ? b.ln[(k - 1) % 50] : b.ln[0], to = b.ln[k % 50];
    return { d: b.off + b.v * t + 8 * Math.sin(t * .15 + b.ph), x: lx(from) + (lx(to) - lx(from)) * f }; };
  const sy = d => H - 140 - (d - me.d) * PX;

  function carShape(x, y, c, name, mine, small) {
    ctx.save(); ctx.translate(x, y); if (small) ctx.scale(.9, .9);
    ctx.fillStyle = 'rgba(0,0,0,.35)'; ctx.beginPath(); ctx.roundRect(-16, -26, 38, 62, 12); ctx.fill();
    ctx.fillStyle = c; ctx.beginPath(); ctx.roundRect(-19, -32, 38, 64, 13); ctx.fill();
    const g = ctx.createLinearGradient(-19, 0, 19, 0);
    g.addColorStop(0, 'rgba(0,0,0,.4)'); g.addColorStop(.35, 'rgba(255,255,255,.18)'); g.addColorStop(.6, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,0,0,.45)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.roundRect(-19, -32, 38, 64, 13); ctx.fill();
    ctx.fillStyle = '#0c1424'; ctx.beginPath(); ctx.roundRect(-14, -17, 28, 13, 5); ctx.fill(); ctx.beginPath(); ctx.roundRect(-13, 11, 26, 10, 4); ctx.fill();
    if (!small) { ctx.fillStyle = 'rgba(255,255,255,.55)'; ctx.fillRect(-5, -31, 3, 62); ctx.fillRect(2, -31, 3, 62); }
    ctx.fillStyle = '#FFF4B8'; ctx.fillRect(-16, -33, 9, 4); ctx.fillRect(7, -33, 9, 4);
    ctx.fillStyle = '#ff2a3a'; ctx.fillRect(-16, 30, 9, 3); ctx.fillRect(7, 30, 9, 3);
    ctx.fillStyle = '#111'; for (const [a, b] of [[-22, -22], [18, -22], [-22, 10], [18, 10]]) ctx.fillRect(a, b, 4, 13);
    if (name) { ctx.font = '15px "Lilita One", sans-serif'; const tw = ctx.measureText(name).width + 14;
      ctx.fillStyle = mine ? '#FFC94D' : 'rgba(12,8,28,.8)'; ctx.beginPath(); ctx.roundRect(-tw / 2, -60, tw, 22, 9); ctx.fill();
      ctx.fillStyle = mine ? '#2A1A00' : '#fff'; ctx.textAlign = 'center'; ctx.fillText(name, 0, -44); }
    ctx.restore();
  }

  function frame(now) {
    const dt = Math.min(.05, (now - last) / 1000); last = now;
    const t = (now - t0) / 1000 - 3, live = t >= 0 && !done;
    if (live) {
      const nitro = keys.n && me.nitro > 0, target = keys.b ? 15 : nitro ? 92 : 72;
      me.v += (target - me.v) * dt * (target > me.v ? .55 : 2.2);
      me.nitro = Math.max(0, Math.min(100, me.nitro + (nitro ? -28 : 7) * dt));
      me.x += ((keys.r ? 1 : 0) - (keys.l ? 1 : 0)) * (150 + me.v * 2.5) * dt;
      me.x = Math.max(RX + 20, Math.min(RX + RW - 20, me.x));
      me.d += me.v * dt; me.hit = Math.max(0, me.hit - dt);
    }
    const bs = bots.map(b => ({ ...b, ...botAt(b, t) }));
    const tr = traffic.map(c => ({ ...c, d: c.d0 + 30 * Math.max(t, 0), x: lx(c.l) }));
    if (live && !me.hit) for (const o of [...bs, ...tr]) if (Math.abs(o.d - me.d) < 8 && Math.abs(o.x - me.x) < 36) {
      me.v *= .45; me.hit = .8; me.x += me.x < o.x ? -18 : 18; break; }
    if (R.fr) { const f = R.fr; R.frs = R.frs ? { x: R.frs.x + (f.x - R.frs.x) * .2, d: R.frs.d + (f.d - R.frs.d) * .2 } : { ...f }; }
    if (!SOLO && now - sent > 150 && live) { sent = now; send({ t: 'car', x: (me.x - RX) / RW, d: me.d }); }

    // scenery
    const grass = ctx.createLinearGradient(0, 0, W, 0); grass.addColorStop(0, '#16351c'); grass.addColorStop(.5, '#24552c'); grass.addColorStop(1, '#16351c');
    ctx.fillStyle = grass; ctx.fillRect(0, 0, W, H);
    for (let k = Math.floor(me.d / 20) - 2; k < me.d / 20 + H / PX / 20 + 2; k++) if (k % 2) { ctx.fillStyle = 'rgba(255,255,255,.04)'; ctx.fillRect(0, sy(k * 20 + 20), W, 20 * PX); }
    const road = ctx.createLinearGradient(RX, 0, RX + RW, 0); road.addColorStop(0, '#26262e'); road.addColorStop(.5, '#34343e'); road.addColorStop(1, '#26262e');
    ctx.fillStyle = road; ctx.fillRect(RX, 0, RW, H);
    for (let k = Math.floor(me.d / 4) - 2; k < me.d / 4 + H / PX / 4 + 2; k++) {
      ctx.fillStyle = k % 2 ? '#e63946' : '#f1f1f1'; const y = sy(k * 4 + 4);
      ctx.fillRect(RX - 10, y, 10, 4 * PX); ctx.fillRect(RX + RW, y, 10, 4 * PX);
    }
    ctx.fillStyle = 'rgba(255,255,255,.75)';
    for (let k = Math.floor(me.d / 12) - 2; k < me.d / 12 + H / PX / 12 + 2; k++) for (let l = 1; l < LANES; l++) ctx.fillRect(RX + LW * l - 2, sy(k * 12 + 6), 4, 6 * PX);
    if (t < 0) { ctx.fillStyle = '#fff'; for (let i = 0; i < RW / 12; i++) ctx.fillRect(RX + i * 12, sy(4) + (i % 2) * 6, 6, 6); }

    // cars
    for (const c of tr) { const y = sy(c.d); if (y > -60 && y < H + 60) carShape(c.x, y, c.c, '', 0, 1); }
    for (const b of bs) { const y = sy(b.d); if (y > -80 && y < H + 80) carShape(b.x, y, b.c, b.n, 0); }
    if (R.frs) { const y = sy(R.frs.d); if (y > -80 && y < H + 80) carShape(RX + R.frs.x * RW, y, COL[ME ^ 1], FN, 0); }
    if (keys.n && me.nitro > 0 && live) { ctx.fillStyle = 'rgba(255,200,77,.8)'; for (let i = 0; i < 3; i++) ctx.fillRect(me.x - 8 + i * 6, H - 104 + Math.random() * 6, 4, 14 + Math.random() * 16); }
    carShape(me.x + (me.hit ? (Math.random() - .5) * 6 : 0), H - 140, me.c, me.n, 1);

    // HUD
    const all = [{ n: me.n, d: me.d, mine: 1 }, ...bs.map(b => ({ n: b.n, d: b.d }))];
    if (R.frs) all.push({ n: FN, d: R.frs.d });
    all.sort((a, b) => b.d - a.d);
    const pos = all.findIndex(r => r.mine) + 1, left = Math.max(0, RACE_T - Math.max(t, 0));
    ctx.fillStyle = 'rgba(12,8,28,.72)'; ctx.beginPath(); ctx.roundRect(10, 10, W - 20, 54, 14); ctx.fill();
    ctx.font = '24px "Lilita One", sans-serif'; ctx.textAlign = 'left'; ctx.fillStyle = '#FFC94D';
    ctx.fillText(`P${pos}/${all.length}`, 22, 46);
    ctx.textAlign = 'center'; ctx.fillStyle = '#fff';
    ctx.fillText(`${Math.floor(left / 60)}:${String(Math.floor(left % 60)).padStart(2, '0')}`, W / 2, 46);
    ctx.textAlign = 'right'; ctx.fillText(`${Math.round(me.v * 3.6)} km/h`, W - 22, 46);
    ctx.fillStyle = 'rgba(12,8,28,.72)'; ctx.fillRect(16, H - 26, W - 32, 12);
    ctx.fillStyle = '#FFC94D'; ctx.fillRect(18, H - 24, (W - 36) * me.nitro / 100, 8);
    if (t < 0) { ctx.font = '96px "Lilita One", sans-serif'; ctx.textAlign = 'center'; ctx.fillStyle = '#FFC94D'; ctx.fillText(Math.ceil(-t), W / 2, H / 2); }
    else if (t < .8) { ctx.font = '80px "Lilita One", sans-serif'; ctx.textAlign = 'center'; ctx.fillStyle = '#36E2D4'; ctx.fillText('GO!', W / 2, H / 2); }

    if (t >= RACE_T && !done) {
      done = true;
      $('res').innerHTML = `<div class="res"><h2 style="font-size:2.2rem;color:#FFC94D">${pos === 1 ? 'Tum jeet gaye! 🏆' : 'Race khatam — P' + pos}</h2><ol>${all.map(r => `<li${r.mine ? ' style="color:#FFC94D"' : ''}>${r.n} — ${(r.d / 1000).toFixed(2)} km</li>`).join('')}</ol><div class="btns"><button onclick="choose('race')">Dobara race</button><button class="ghost" onclick="toMenu()">Saare games</button></div></div>`;
    }
    if (!done) R.raf = requestAnimationFrame(frame);
  }
  R.raf = requestAnimationFrame(frame);
}

addEventListener('pagehide', () => ID && navigator.sendBeacon('/api/leave', JSON.stringify({id: ID})));
setTimeout(() => $('intro').classList.add('out'), 3000);
register().then(poll);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    threading.Thread(target=janitor, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Khel Adda chal raha hai port {PORT} par")
    server.serve_forever()
