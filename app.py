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
    <div class="soft">Tumhara code</div>
    <div class="code" id="myCode">…</div>
    <p class="soft">Ye code dost ko bhejo, ya dost ka code yahan daalo</p>
    <div class="row">
      <input id="joinCode" maxlength="5" placeholder="CODE" autocomplete="off">
      <button id="joinBtn">Judo</button>
    </div>
    <p id="lobbyMsg" class="soft"></p>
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
let ID, ME, G = null, S = null;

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
    act(s, i) {
      if (gravity) { const c = i % w; i = -1; for (let r = h-1; r >= 0; r--) if (s.b[r*w+c] === null) { i = r*w+c; break; } }
      if (i < 0 || s.b[i] !== null) return;
      s.b[i] = s.turn;
      const L = findLine(s.b, w, h, need, i);
      if (L) { s.win = s.turn; s.line = L; } else if (s.b.every(v => v !== null)) s.win = 'draw'; else s.turn ^= 1;
      return 1;
    } };
}
const score = s => `<div class="score"><span class="c${ME}">Tum ${s.sc[ME]}</span><span class="c${ME^1}">Dost ${s.sc[ME^1]}</span></div>`;
const RPS = ['✊','✋','✌️'], DIE = ['⚀','⚁','⚂','⚃','⚄','⚅'], EM = ['🍕','🚀','🐯','🎸','⚽','🌈','🍩','👑'];

const GAMES = {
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
    act(s, a) { if (s.pick[ME] !== null) return; s.pick[ME] = a; this.settle(s); return 1; },
    status: s => s.pick[ME] !== null ? 'Dost ka intezaar…' : 'Apna haath chuno',
    view: s => { const l = s.last;
      return score(s) + (l ? `<div class="center big">${RPS[l[ME]]} vs ${RPS[l[ME^1]]}</div><p class="center soft">${l[2] === 0 ? 'Ye round barabar' : (l[2] === 1) === (ME === 0) ? 'Ye round tumhara' : 'Ye round dost ka'}</p>` : '<p class="center soft">Pehle 3 round jeeto</p>') +
        `<div class="btns">${RPS.map((e, i) => `<button class="ghost" style="font-size:2.4rem" onclick="act(${i})">${e}</button>`).join('')}</div>`; } },
  mem: { name:'Memory Jodi', icon:'🃏',
    init: () => ({ c:[...EM, ...EM].sort(() => Math.random() - .5), open:[], done:[], sc:[0,0], turn:rnd(2), win:null }),
    view: s => score(s) + `<div class="grid mem" style="grid-template-columns:repeat(4,1fr)">` + s.c.map((e, i) => {
      const o = s.open.includes(i) || s.done.includes(i);
      return `<button class="cell ${o ? 'open' : ''} ${s.done.includes(i) ? 'done' : ''}" onclick="act(${i})">${o ? e : ''}</button>`; }).join('') + '</div>',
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
    act(s, a) {
      if (a === 'roll') { const d = 1 + rnd(6); s.die = d; if (d === 1) { s.cur = 0; s.turn ^= 1; } else s.cur += d; }
      else { if (!s.cur) return; s.sc[s.turn] += s.cur; s.cur = 0; if (s.sc[s.turn] >= 50) s.win = s.turn; else s.turn ^= 1; }
      return 1;
    } },
  nim: { name:'Teeli Nim', icon:'🥢',
    init: () => ({ n:21, turn:rnd(2), win:null }),
    view: s => `<p class="center soft">1 se 3 teeli uthao. Aakhri teeli uthane wala haarega.</p><div class="center" style="font-size:1.8rem;line-height:1.6">${'🥢'.repeat(s.n)}</div><p class="center">${s.n} bachi hain</p><div class="btns">${[1,2,3].map(k => `<button onclick="act(${k})" ${k > s.n ? 'disabled' : ''}>${k} uthao</button>`).join('')}</div>`,
    act(s, k) { if (k > s.n) return; s.n -= k; if (s.n === 0) s.win = s.turn ^ 1; else s.turn ^= 1; return 1; } }
};

/* ---------- Game flow ---------- */
function statusText() {
  if (S.win !== null) return S.win === 'draw' ? 'Barabari 🤝' : S.win === ME ? 'Tum jeet gaye! 🏆' : 'Dost jeet gaya 😅';
  const g = GAMES[G];
  if (g.status) return g.status(S);
  return S.turn === ME ? 'Tumhari baari' : 'Dost ki baari';
}
function draw() {
  const a = $('gameArea');
  if (!G) {
    a.innerHTML = `<h2>Game chuno</h2><p class="soft">Jo bhi chunoge, dost ki screen par bhi khul jayega.</p><div class="menu">` +
      Object.entries(GAMES).map(([k, g]) => `<button class="gcard" onclick="choose('${k}')"><b>${g.icon}</b>${g.name}</button>`).join('') + '</div>';
    return;
  }
  const g = GAMES[G];
  a.innerHTML = `<div class="ghead"><h2>${g.icon} ${g.name}</h2><button class="ghost" onclick="toMenu()">Saare games</button></div>
    <div id="status">${statusText()}</div>${g.view(S)}` +
    (S.win !== null ? `<div class="btns"><button onclick="choose(G)">Dobara khelo</button></div>` : '');
}
function choose(k) { G = k; S = GAMES[k].init(); send({t:'game', g:k, s:S}); draw(); }
function toMenu() { G = null; S = null; send({t:'menu'}); draw(); }
function act(a) {
  const g = GAMES[G];
  if (!S || S.win !== null || (!g.free && S.turn !== ME)) return;
  const s = structuredClone(S);
  if (g.act(s, a)) { S = s; send({t:'state', s}); draw(); }
}

/* ---------- Network ---------- */
function send(d) { post('send', {id: ID, d}); }
function handle(m) {
  if (m.t === 'paired') {
    ME = m.role; G = null; S = null; $('msgs').innerHTML = '';
    $('lobby').classList.add('hide'); $('room').classList.remove('hide');
    $('who').innerHTML = `Tum <span class="c${ME}">${'XO'[ME]} ●</span>`;
    addMsg('Dost jud gaya! Game chuno aur chat karo.', 'sys'); draw();
  }
  if (m.t === 'left') {
    $('room').classList.add('hide'); $('lobby').classList.remove('hide'); $('who').textContent = '';
    lobbyMsg('Dost chala gaya. Naye code se phir judo.');
  }
  if (m.t === 'data') {
    const d = m.d;
    if (d.t === 'chat') addMsg(d.m, 'them');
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
