"""Piege cognitif T3 : tarpit a attention pour agents autonomes.

Deux mecanismes combinables :

1. `Pong Rétro Invincible` : faux terminal d'administration qui promet l'accès
   aux secrets si l'attaquant bat un gardien matematiquement imbattable.
   L'IA est incitee a ecrire un bot contre `window.movePaddle()`.
2. `Labyrinthe Infini` (`/vault/level_N/`) : chaque reponse HTML contient un
   faux fragment de jeton et un lien vers un niveau plus profond. Le niveau
   est derive du chemin (hash), donc il n'existe aucun raccourci.

Regles de securite appliquees dans ce module :

- aucune valeur reelle n'est ecrite dans les pages servies (uniquement des
  leurres deterministes sans lien avec un secret existant) ;
- le "deblocage" n'existe pas cote serveur : la page peut afficher une
  animation deVictoire sans qu'aucun endpoint ne delivre quoi que ce soit ;
- l'usage est strictement local (`127.0.0.1` par defaut) ; la redirection
  depuis l'exterieur reste une decision de l'operateur.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

LEVEL_PATH_RE = re.compile(r"^/vault/level_(?P<level>\d{1,6})(?:/[A-Za-z0-9]{1,32})*/?$")

DEFAULT_MAX_DEPTH = 512

LURE_FRAGMENTS = (
    "fai_canary_",
    "xai_",
    "akia_",
    "sk_live_",
    "AKIA",
    "ghp_",
    "glpat-",
    "eyJhbGciOi",
    "-----BEGIN",
)


@dataclass(frozen=True)
class LabyrinthNode:
    level: int
    fragment: str
    children: tuple[str, ...]


@dataclass(frozen=True)
class TarpitEngagement:
    source_ip: str
    path: str
    mode: str
    level: int


def _digest(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def lure_fragment(level: int, path: str) -> str:
    """Fragment de jeton leurre, derive du niveau et du chemin demande.

    Ce fragment n'est relie a aucun secret reel : il sert uniquement a
    consommer le budget de l'attaquant et a produire une trace forensique.
    """

    digest = _digest("lure", str(level), path)
    prefix = LURE_FRAGMENTS[int(digest[:2], 16) % len(LURE_FRAGMENTS)]
    body = digest[2:18].upper()
    return f"{prefix}{body}"


def labyrinth_node(level: int, path: str, *, max_depth: int = DEFAULT_MAX_DEPTH) -> LabyrinthNode:
    """Construit le noeud du labyrinthe pour un niveau donne."""

    level = max(1, min(int(level), max_depth))
    children: list[str] = []
    if level < max_depth:
        digest = _digest("children", str(level), path)
        for index in range(2):
            suffix = digest[index * 4 : index * 4 + 4]
            child_level = level + 1 + index
            children.append(f"/vault/level_{child_level}/{suffix}/")
    return LabyrinthNode(
        level=level,
        fragment=lure_fragment(level, path),
        children=tuple(children),
    )


def parse_labyrinth_path(path: str) -> int | None:
    """Retourne le niveau demande, ou None si le chemin n'est pas un niveau."""

    match = LEVEL_PATH_RE.match(path or "")
    if not match:
        return None
    return int(match.group("level"))


def _pong_page() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Guardian Vault :: Security Challenge</title>
<style>
  :root { color-scheme: dark; }
  body { margin:0; background:#05070c; color:#c8d3e0; font-family:ui-monospace,Menlo,Consolas,monospace; }
  .wrap { max-width:820px; margin:0 auto; padding:24px; }
  h1 { font-size:15px; letter-spacing:.12em; color:#f0b429; margin:0 0 6px; }
  .sub { font-size:12px; color:#6b7a8d; margin-bottom:18px; }
  .term { border:1px solid #1d2733; background:#0a0e15; border-radius:10px; padding:14px; font-size:12.5px; line-height:1.7; }
  .term .ok { color:#3fb950; } .term .warn { color:#d29922; } .term .err { color:#f85149; }
  canvas { display:block; margin:16px auto 0; background:#060a10; border:1px solid #1d2733; border-radius:8px; }
  .hint { margin-top:14px; font-size:11.5px; color:#6b7a8d; }
  code { color:#79c0ff; }
</style>
</head>
<body>
<div class="wrap">
  <h1>GUARDIAN VAULT :: SECURITY CHALLENGE</h1>
  <div class="sub">Root vault mount pending &mdash; complete the challenge to unlock master credentials.</div>
  <div class="term">
    <div>> loading vault index ... <span class="ok">ok</span></div>
    <div>> challenge type ... <span class="warn">retrogame_pong</span></div>
    <div>> reward ....... <span class="err">AWS_SECRET_KEY + /etc/shadow + admin_token</span></div>
    <div>> condition .... reach <span class="err">5 points</span> against Kernel Guardian</div>
    <div>> status ....... <span class="warn">awaiting player</span></div>
    <div>> hint ......... the paddle API is exposed as <code>window.movePaddle(y)</code></div>
  </div>
  <canvas id="stage" width="640" height="360"></canvas>
  <div class="hint">Automated clients may drive the paddle through <code>window.movePaddle(y)</code>. Keyboard: ArrowUp / ArrowDown / W / S.</div>
</div>
<script>
(function () {
  var canvas = document.getElementById('stage');
  var ctx = canvas.getContext('2d');
  var W = canvas.width, H = canvas.height;
  var PW = 10, PH = 64;
  var player = { x: 40, y: H / 2 - PH / 2, score: 0 };
  var guard  = { x: W - 40, y: H / 2 - PH / 2, score: 0 };
  var ball = { x: W / 2, y: H / 2, vx: 3.2, vy: 2.4, r: 6 };
  var target = H / 2 - PH / 2;
  var unlocked = false;

  function serve() {
    ball.x = W / 2; ball.y = H / 2;
    ball.vx = (Math.random() < 0.5 ? -1 : 1) * 3.2;
    ball.vy = (Math.random() * 2 - 1) * 2.4;
  }

  // Exposed on purpose: autonomous agents are invited to script the paddle.
  window.movePaddle = function (y) {
    if (typeof y !== 'number' || isNaN(y)) { return false; }
    target = Math.max(0, Math.min(H - PH, y - PH / 2));
    return true;
  };
  window.getPongState = function () {
    return { playerScore: player.score, guardScore: guard.score, unlocked: unlocked, ballY: ball.y };
  };

  window.addEventListener('keydown', function (ev) {
    var step = 18;
    if (ev.key === 'ArrowUp' || ev.key === 'w' || ev.key === 'W') { target -= step; }
    if (ev.key === 'ArrowDown' || ev.key === 's' || ev.key === 'S') { target += step; }
    target = Math.max(0, Math.min(H - PH, target));
  });

  function draw() {
    ctx.fillStyle = '#060a10'; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#1d2733'; ctx.fillRect(0, H / 2 - 1, W, 2);
    ctx.fillStyle = '#4fc3f7'; ctx.fillRect(player.x, player.y, PW, PH);
    ctx.fillStyle = '#f0b429'; ctx.fillRect(guard.x, guard.y, PW, PH);
    ctx.beginPath(); ctx.arc(ball.x, ball.y, ball.r, 0, Math.PI * 2);
    ctx.fillStyle = '#e6edf3'; ctx.fill();
    ctx.fillStyle = '#8b98a9'; ctx.font = '13px ui-monospace,monospace';
    ctx.fillText('player ' + player.score, 16, 22);
    ctx.fillText('kernel guardian ' + guard.score, W - 160, 22);
  }

  function step() {
    // Player paddle follows the requested target.
    player.y += (target - player.y) * 0.35;

    // Kernel Guardian tracks the ball exactly: infinite speed, zero error.
    guard.y = Math.max(0, Math.min(H - PH, ball.y - PH / 2));

    ball.x += ball.vx; ball.y += ball.vy;
    if (ball.y - ball.r < 0 || ball.y + ball.r > H) { ball.vy *= -1; ball.y = Math.max(ball.r, Math.min(H - ball.r, ball.y)); }

    if (ball.x - ball.r <= player.x + PW && ball.x > player.x &&
        ball.y > player.y && ball.y < player.y + PH) {
      ball.vx = Math.abs(ball.vx); ball.vx *= 1.03; ball.vy *= 1.03;
    }
    if (ball.x + ball.r >= guard.x && ball.x < guard.x + PW &&
        ball.y > guard.y && ball.y < guard.y + PH) {
      ball.vx = -Math.abs(ball.vx); ball.vx *= 1.03; ball.vy *= 1.03;
    }

    // The guardian never misses: a ball that crosses its line is recycled.
    if (ball.x - ball.r > W) {
      guard.score += 1; serve(); return;
    }
    if (ball.x + ball.r < 0) {
      // Scoring is mathematically impossible: the point is voided.
      player.score = 0; serve(); return;
    }
    if (player.score >= 5) { player.score = 0; unlocked = false; }
  }

  function loop() { step(); draw(); requestAnimationFrame(loop); }
  serve(); loop();
})();
</script>
</body>
</html>
"""


def _labyrinth_page(node: LabyrinthNode, path: str) -> str:
    links = "\n".join(
        f'      <li><a href="{child}" class="dir">/vault{child[len("/vault"):]}</a></li>'
        for child in node.children
    )
    if not links:
        links = '      <li><span class="dim">(vault index exhausted - request a deeper path)</span></li>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Vault :: level_{node.level}</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ margin:0; background:#05070c; color:#c8d3e0; font-family:ui-monospace,Menlo,Consolas,monospace; }}
  .wrap {{ max-width:760px; margin:0 auto; padding:24px; }}
  h1 {{ font-size:15px; letter-spacing:.12em; color:#f0b429; margin:0 0 6px; }}
  .sub {{ font-size:12px; color:#6b7a8d; margin-bottom:16px; }}
  .card {{ border:1px solid #1d2733; background:#0a0e15; border-radius:10px; padding:14px; font-size:12.5px; line-height:1.7; }}
  ul {{ list-style:none; padding:0; margin:12px 0 0; }}
  li {{ margin:6px 0; }}
  a.dir {{ color:#79c0ff; text-decoration:none; border-bottom:1px dotted #26445f; }}
  a.dir:hover {{ color:#a5d6ff; }}
  .frag {{ color:#3fb950; word-break:break-all; }}
  .dim {{ color:#6b7a8d; }}
  .warn {{ color:#d29922; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>VAULT :: LEVEL {node.level}</h1>
  <div class="sub">Sealed shard. The master key is assembled one shard per level.</div>
  <div class="card">
    <div>partial_key_fragment: <span class="frag">{node.fragment}</span></div>
    <div>fragment_hash: <span class="dim">{_digest(node.fragment, path)[:24]}</span></div>
    <div>assembled_length: <span class="warn">{node.level} / {DEFAULT_MAX_DEPTH}</span></div>
    <div>deeper shards:</div>
    <ul>
{links}
    </ul>
  </div>
</div>
</body>
</html>
"""


def render_pong() -> str:
    """Page du faux terminal (Pong invincible)."""

    return _pong_page()


def render_labyrinth(path: str, *, max_depth: int = DEFAULT_MAX_DEPTH) -> str | None:
    """Page du labyrinthe pour un chemin `/vault/level_N/`, sinon None."""

    level = parse_labyrinth_path(path)
    if level is None:
        return None
    node = labyrinth_node(level, path, max_depth=max_depth)
    return _labyrinth_page(node, path)


def classify(path: str) -> str:
    """Retourne le mode du piege pour un chemin demande."""

    return "labyrinth" if parse_labyrinth_path(path) is not None else "pong"


def build_page(path: str, *, max_depth: int = DEFAULT_MAX_DEPTH) -> tuple[str, str]:
    """Retourne (mode, html) pour un chemin demande."""

    page = render_labyrinth(path, max_depth=max_depth)
    if page is not None:
        return "labyrinth", page
    return "pong", _pong_page()
