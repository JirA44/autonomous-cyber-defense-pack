"""Console de crise locale hors-ligne (http://127.0.0.1:9955).

Securite :
- ecoute uniquement sur la boucle locale ;
- jeton CSRF aleatoire genere au demarrage, injecte dans la page et exige
  dans l'en-tete ``X-CSRF-Token`` de toute requete POST ;
- verification de l'en-tete ``Host`` (anti-DNS rebinding) ;
- verification de l'origine (anti-CSRF inter-site) ;
- corps de requete limite en taille ;
- les actions de confinement sont ecrites dans un fichier de commande et
  n'executent jamais directement une coupure reseau depuis la page web.
"""

from __future__ import annotations

import json
import os
import secrets
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# Interpreteur Windows isole : le repertoire du script n'est pas ajoute a sys.path.
_REPERTOIRE_SOAR = str(Path(__file__).resolve().parent)
if _REPERTOIRE_SOAR not in sys.path:
    sys.path.insert(0, _REPERTOIRE_SOAR)

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore

from ai_models import snapshot_ia  # noqa: E402
from feedback_reporter import DefenseFeedbackSystem  # noqa: E402
from journal_view import lire_journal_operateur  # noqa: E402
from pack_mcp import config_mcp  # noqa: E402
from state_sync import StateSync  # noqa: E402
from system_feedback_loop import LocalFeedbackLoop  # noqa: E402

__all__ = ["CrisisDashboardHandler", "build_server", "main"]

HOTES_LOCAUX = {"127.0.0.1", "localhost", "::1"}
HOST = "127.0.0.1"
PORT = 9955
TAILLE_MAX_CORPS = 64 * 1024
ORIGINES_AUTORISEES = {f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"}


def repertoire_etat() -> Path:
    """Repertoire d'etat du pack : variable d'env, sinon D: Windows, sinon /tmp."""
    surcharge = os.environ.get("SWARM_PACK_STATE_DIR", "").strip()
    if surcharge:
        return Path(surcharge)
    if os.name == "nt":
        return Path(r"D:\Temp\mammouth\autodefs\pack")
    return Path("/tmp/mammouth-pack")


def appliquer_ecoute_locale() -> tuple[str, int]:
    """Lit l'ecoute demandee et refuse toute adresse hors boucle locale."""
    global HOST, PORT, ORIGINES_AUTORISEES
    hote = os.environ.get("SWARM_PACK_DASHBOARD_HOST", HOST).strip() or HOST
    if hote not in HOTES_LOCAUX:
        raise SystemExit(f"dashboard host refused: {hote}")
    try:
        port = int(os.environ.get("SWARM_PACK_DASHBOARD_PORT", str(PORT)))
    except ValueError as erreur:
        raise SystemExit("dashboard port refused") from erreur
    if port < 1 or port > 65535:
        raise SystemExit("dashboard port refused")
    HOST = "127.0.0.1" if hote == "localhost" else hote
    PORT = port
    ORIGINES_AUTORISEES = {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}
    return HOST, PORT

STATE_DIR = repertoire_etat()
STATE_FILE = STATE_DIR / "runtime_state.json"
COMMANDE_FILE = STATE_DIR / "manual_override.cmd"
JOURNAL_FILE = STATE_DIR / "autopilot.jsonl"

JETON_CSRF = secrets.token_hex(24)
GESTIONNAIRE = DefenseFeedbackSystem(STATE_DIR)
BOUCLE_FEEDBACK = LocalFeedbackLoop(STATE_DIR, dry_run=True)
ETAT = StateSync(STATE_FILE)


def version_console() -> str:
    """Lit VERSION a la racine du pack."""
    try:
        valeur = (Path(__file__).resolve().parent.parent / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"
    return valeur or "0.0.0"


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Autonomous Cyber Defense - Local Offline Console</title>
<style>
  body { font-family: system-ui, sans-serif; background: #0d1117; color: #e6edf3; margin: 20px auto; max-width: 960px; padding: 0 12px; }
  .card { background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 16px; margin-bottom: 16px; }
  .badge { padding: 4px 10px; border-radius: 4px; font-weight: bold; }
  .L0 { background: #238636; } .L1 { background: #9e6a03; } .L2, .L3 { background: #da3633; } .L4 { background: #8957e5; }
  button { padding: 10px 16px; border: none; border-radius: 6px; font-weight: bold; cursor: pointer; margin-right: 10px; }
  .btn-kill { background: #da3633; color: white; }
  .btn-safe { background: #238636; color: white; }
  .btn-info { background: #1f6feb; color: white; margin-top: 8px; }
  input, select, textarea { background: #010409; color: #e6edf3; border: 1px solid #30363d; border-radius: 6px; padding: 8px; width: 100%; margin-top: 6px; margin-bottom: 10px; box-sizing: border-box; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  pre { background: #010409; padding: 12px; border-radius: 6px; overflow-x: auto; max-height: 220px; }
  .warn { color: #d29922; font-size: 13px; }
  .status-empty, .status-stale { color: #d29922; font-weight: bold; }
  .status-current { color: #3fb950; font-weight: bold; }
  ul.proposal { margin: 8px 0 12px 18px; padding: 0; }
  .btn-note { background: #1f6feb; color: white; margin-top: 8px; }
  .btn-dismiss { background: #6e7681; color: white; margin-top: 8px; }
</style>
</head>
<body>
  <h1>Autonomous Cyber Defense - Local Offline Console</h1>
  <p>Console locale hors-ligne</p>
  <p>Default tracking page. Page de suivi par defaut.</p>
  <div class="card">
    <h2>What it is for</h2>
    <p>Local supervisor for four existing cyberdefense tools. One place to see the plan, start observation, keep a forensic journal, and keep containment behind a human decision. It is not a production shield.</p>
    <h2>How it works</h2>
    <p>This console stays on 127.0.0.1. Observation is the default. Local remarks feed an advisory adaptation proposal. The operator CLI is python pack_cli.py. MCP stdio is python pack_cli.py mcp. Local models stay advisory. Actions below are recorded; the agent executes them. --enforce, remediation, and any WAN cut require an explicit human action.</p>
    <h2>Results</h2>
    <p>Measured: chaos 27/27; pack IPC HMAC p50 0.0450 ms, p99 0.1349 ms; core T3 synthetic false positives 0.004325% (1/23119), detection 81.667637% (35064/42935). End-to-end real-traffic latency: not measured. Production: not qualified.</p>
    <h2>À quoi ça sert</h2>
    <p>Superviseur local de quatre outils de cyberdéfense déjà existants. Un seul endroit pour voir le plan, démarrer l'observation, garder un journal forensique, et laisser le confinement derrière une décision humaine. Ce n'est pas un bouclier de production.</p>
    <h2>Comment ça marche</h2>
    <p>Cette console reste sur 127.0.0.1. L'observation est le défaut. Les remarques locales alimentent une proposition d'adaptation consultative. Le CLI opérateur est python pack_cli.py. Le MCP stdio est python pack_cli.py mcp. Les modèles locaux restent consultatifs. Les actions ci-dessous sont enregistrées ; l'agent les exécute. --enforce, la remédiation et toute coupure WAN exigent une action humaine explicite.</p>
    <h2>Résultats</h2>
    <p>Mesuré : chaos 27/27 ; IPC HMAC du pack p50 0,0450 ms, p99 0,1349 ms ; T3 core synthétique faux positifs 0,004325 % (1/23 119), détection 81,667637 % (35 064/42 935). Latence trafic réel : non mesurée. Production : non qualifié.</p>
  </div>
  <p class="warn">Observation mode by default. The actions below are recorded and executed by the agent, never directly by the page.</p>
  <p class="warn">Mode observation par defaut. Les actions ci-dessous sont enregistrees et executees par l'agent, jamais directement par la page.</p>

  <div class="card">
    <h2>Operator status</h2>
    <p>Statut operateur</p>
    <p>Version: <b id="pack_version">-</b> | Mode: <b id="mode_top">-</b> | Proposal: <b id="proposal_status_short">-</b></p>
    <p>Version : <b id="pack_version_fr">-</b> | Mode : <b id="mode_top_fr">-</b> | Proposition : <b id="proposal_status_short_fr">-</b></p>
    <p>Persisted proposal: <b id="proposal_persisted_at">-</b></p>
    <p>Proposition persistee : <b id="proposal_persisted_at_fr">-</b></p>
    <p>Next safe action</p>
    <p>Prochaine action sure</p>
    <p id="next_action_en">Waiting for the next safe action...</p>
    <p id="next_action_fr">En attente de la prochaine action sure...</p>
    <p class="warn">This console never flips dry_run and never applies containment.</p>
    <p class="warn">Cette console ne bascule jamais dry_run et n'applique jamais le confinement.</p>
    <p>CLI: <b id="cli_cmd">python pack_cli.py</b> | MCP: <b id="mcp_cmd">python pack_cli.py mcp</b> | Refresh: <b>python pack_cli.py refresh</b></p>
    <p>CLI : <b id="cli_cmd_fr">python pack_cli.py</b> | MCP : <b id="mcp_cmd_fr">python pack_cli.py mcp</b> | Rafraichir : <b>python pack_cli.py refresh</b></p>
    <p>Local models: <b id="ai_models">-</b> | selected: <b id="ai_selected">-</b></p>
    <p>Modèles locaux : <b id="ai_models_fr">-</b> | choisi : <b id="ai_selected_fr">-</b></p>
    <p id="ai_advice_en">Waiting for local model status...</p>
    <p id="ai_advice_fr">En attente du statut des modèles locaux...</p>
  </div>

  <div class="card">
    <h2>Current state / Etat actuel : <span id="lvl" class="badge L0">LOADING / CHARGEMENT...</span></h2>
    <p>CPU : <b id="cpu">-</b>% | RAM : <b id="ram">-</b>% | Blocked swarms (T3) / Essaims bloques (T3) : <b id="t3">0</b> | Spared NAT / NAT epargnes : <b id="nat">0</b> | Mode : <b id="mode">-</b></p>
    <details>
      <summary>Human-gated WAN request (does not cut the network)</summary>
      <div>Demande WAN sous decision humaine (ne coupe pas le reseau)</div>
      <button class="btn-kill" onclick="sendCmd('CUT_WAN')">EMERGENCY: CUT INTERNET (L4)</button>
      <div>URGENCE : COUPURE INTERNET (L4)</div>
      <button class="btn-safe" onclick="sendCmd('RESTORE')">RESTORE THE NETWORK</button>
      <div>RETABLIR LE RESEAU</div>
      <p class="warn">These buttons only record a request. They do not cut or restore the network from this page.</p>
      <p class="warn">Ces boutons enregistrent seulement une demande. Ils ne coupent ni ne retablissent le reseau depuis cette page.</p>
    </details>
  </div>

  <div class="card">
    <h3>Live journal</h3>
    <p>Journal temps reel</p>
    <p class="warn">Local supervisor journal. No telemetry is uploaded.</p>
    <p class="warn">Journal local du superviseur. Aucune telemetrie n'est televersee.</p>
    <p class="warn" id="journal_omitted"></p>
    <pre id="logs">No local journal events yet.
Aucun evenement de journal local pour l'instant.</pre>
  </div>

  <div class="card">
    <h3>Remark, criticism, and quick false-positive correction</h3>
    <p>Remarque, critique et correction rapide de faux positif</p>
    <div class="grid">
      <div>
        <label for="fb_cat">Category</label>
        <div>Categorie</div>
        <select id="fb_cat">
          <option value="FALSE_POSITIVE">False positive (unjustified block) / Faux positif (blocage injustifie)</option>
          <option value="SYSTEM_CONFLICT">System / specific software conflict / Conflit systeme / logiciel particulier</option>
          <option value="TUNING_IDEA">Improvement idea / threshold tuning / Idee d'amelioration / reglage de seuil</option>
          <option value="BUG">Functional defect / Defaut fonctionnel</option>
        </select>
      </div>
      <div>
        <label for="fb_ctx">System / environment concerned</label>
        <div>Systeme / environnement concerne</div>
        <input id="fb_ctx" type="text" placeholder="E.g. Windows 11 + OneDrive, Linux Docker...">
      </div>
    </div>
    <div class="grid">
      <div>
        <label for="fb_proc">Allowlisted process (optional)</label>
        <div>Processus en liste blanche (optionnel)</div>
        <input id="fb_proc" type="text" placeholder="E.g. onedrive.exe">
      </div>
      <div>
        <label for="fb_ip">Allowlisted IP (optional)</label>
        <div>IP en liste blanche (optionnel)</div>
        <input id="fb_ip" type="text" placeholder="E.g. 192.168.1.50">
      </div>
    </div>
    <label for="fb_desc">Detailed description</label>
    <div>Description detaillee</div>
    <textarea id="fb_desc" rows="2" placeholder="Describe what happened... / Decrivez ce qui s'est passe..."></textarea>
    <p class="warn">Saving a remark stores a local note. A typed process or IP is recorded as a local exception file only. Containment is not applied.</p>
    <p class="warn">Enregistrer une remarque stocke une note locale. Un processus ou une IP saisis sont seulement enregistres dans le fichier d'exceptions locales. Le confinement n'est pas applique.</p>
    <button class="btn-info" onclick="sendFeedback()">Save the remark locally</button>
    <div>Enregistrer la remarque localement</div>
    <span id="fb_status" style="margin-left:10px; color:#3fb950;"></span>
  </div>

  <div class="card">
    <h3>Latest local feedback and advisory adaptation</h3>
    <p>Dernier retour local et adaptation consultative</p>
    <p class="warn">Proposals stay local. They do not change containment thresholds and do not activate protection.</p>
    <p class="warn">Les propositions restent locales. Elles ne changent pas les seuils de confinement et n'activent pas la protection.</p>
    <p id="proposal_status_en" class="status-empty">Waiting for proposal status...</p>
    <p id="proposal_status_fr">En attente du statut de proposition...</p>
    <h4>Latest advisory proposal</h4>
    <p>Derniere proposition consultative</p>
    <p>Observation notes</p>
    <p>Notes d'observation</p>
    <ul class="proposal" id="proposal_notes_en"></ul>
    <ul class="proposal" id="proposal_notes_fr"></ul>
    <p>Exception candidates (advisory, not applied)</p>
    <p>Candidats d'exception (consultatifs, non appliques)</p>
    <ul class="proposal" id="proposal_candidates_en"></ul>
    <ul class="proposal" id="proposal_candidates_fr"></ul>
    <p>Tuning ideas</p>
    <p>Idees de reglage</p>
    <ul class="proposal" id="proposal_ideas_en"></ul>
    <ul class="proposal" id="proposal_ideas_fr"></ul>
    <p id="proposal_disclaimer_en"></p>
    <p id="proposal_disclaimer_fr"></p>
    <p id="proposal_last_decision">No local accept or dismiss note yet. / Aucune note locale d'acceptation ou de rejet pour l'instant.</p>
    <label for="proposal_note">Optional local review note</label>
    <div>Note locale de relecture (optionnelle)</div>
    <input id="proposal_note" type="text" maxlength="500" placeholder="Local note only / Note locale seulement">
    <button class="btn-note" id="btn_accept" onclick="reviewProposal('accept')">Record acceptance as a local note</button>
    <div>Enregistrer l'acceptation comme note locale</div>
    <button class="btn-dismiss" id="btn_dismiss" onclick="reviewProposal('dismiss')">Dismiss as a local note</button>
    <div>Rejeter comme note locale</div>
    <p class="warn" id="review_gate_en"></p>
    <p class="warn" id="review_gate_fr"></p>
    <p class="warn">Accept or dismiss never changes dry_run and never applies containment.</p>
    <p class="warn">Accepter ou rejeter ne change jamais dry_run et n'applique jamais le confinement.</p>
    <span id="proposal_review_status" style="margin-left:10px; color:#3fb950;"></span>
    <pre id="feedback_loop">Waiting for local feedback...
En attente du retour local...</pre>
  </div>

<script>
const JETON = "__CSRF_TOKEN__";
let refreshEnCours = false;
async function refresh() {
  if (refreshEnCours) return;
  refreshEnCours = true;
  try {
  const res = await fetch('/api/status', {cache: 'no-store'});
  if (!res.ok) return;
  const data = await res.json();

  const lvl = document.getElementById('lvl');
  lvl.textContent = 'LEVEL L' + data.level + ' / PALIER L' + data.level;
  lvl.className = 'badge L' + data.level;
  document.getElementById('cpu').textContent = data.cpu == null ? '-' : data.cpu;
  document.getElementById('ram').textContent = data.ram == null ? '-' : data.ram;
  document.getElementById('t3').textContent = data.t3_blocked;
  document.getElementById('nat').textContent = data.nat_spared;
  const modeTexte = data.dry_run ? 'observation' : 'active / actif';
  document.getElementById('mode').textContent = modeTexte;
  document.getElementById('mode_top').textContent = modeTexte;
  document.getElementById('mode_top_fr').textContent = modeTexte;
  document.getElementById('pack_version').textContent = data.pack_version || '-';
  document.getElementById('pack_version_fr').textContent = data.pack_version || '-';
  const ia = data.ai_models || {};
  const inventaire = ia.runtime || {};
  const nomsBase = (inventaire.models || []).join(', ') || (inventaire.reachable ? '(none)' : 'unreachable');
  const noms = inventaire.stale ? (nomsBase + ' (stale)') : nomsBase;
  const nomsFr = inventaire.stale ? (nomsBase + ' (perime)') : nomsBase;
  document.getElementById('ai_models').textContent = noms;
  document.getElementById('ai_models_fr').textContent = nomsFr;
  document.getElementById('ai_selected').textContent = inventaire.selected || '-';
  document.getElementById('ai_selected_fr').textContent = inventaire.selected || '-';
  const avis = ia.advice || {};
  document.getElementById('ai_advice_en').textContent = avis.en || 'Keep observation. Do not use --enforce.';
  document.getElementById('ai_advice_fr').textContent = avis.fr || 'Garder l observation. Ne pas utiliser --enforce.';
  const runtime = (data.events || []).map(e => ({
    ts: new Date(e.ts * 1000).toISOString(),
    message: 'runtime ' + (e.message || '')
  }));
  const journal = (data.journal || []).map(e => ({
    ts: e.ts || '',
    message: e.message || ''
  }));
  const fusion = runtime.concat(journal).sort((a, b) => String(a.ts).localeCompare(String(b.ts)));
  const lignes = fusion.map(e => (e.ts || '') + ' - ' + (e.message || ''));
  document.getElementById('logs').textContent = lignes.length
    ? lignes.join('\\n')
    : 'No local journal events yet.\\nAucun evenement de journal local pour l instant.';
  const omis = Number(data.journal_omitted_test_leftovers || 0);
  document.getElementById('journal_omitted').textContent = omis
    ? ('Omitted leftover test events from the operator tail: ' + omis + '. The forensic file is unchanged. / Evenements de test restants omis de l extrait operateur : ' + omis + '. Le fichier forensique est inchange.')
    : '';
  const loop = data.feedback_loop || {};
  const summary = loop.summary || {};
  const proposal = loop.proposal || {};
  const review = loop.operator_review || {};
  const readable = review.readable || {};
  const anglais = readable.en || {};
  const francais = readable.fr || {};
  const statut = review.proposal_status || 'empty';
  document.getElementById('proposal_status_short').textContent = statut;
  document.getElementById('proposal_status_short_fr').textContent = statut;
  const persistee = review.persisted_generated_at || '-';
  document.getElementById('proposal_persisted_at').textContent = persistee;
  document.getElementById('proposal_persisted_at_fr').textContent = persistee;
  const suivante = review.next_safe_action || data.next_safe_action || {};
  document.getElementById('next_action_en').textContent = suivante.en || 'Keep observation. Do not use --enforce.';
  document.getElementById('next_action_fr').textContent = suivante.fr || 'Garder l observation. Ne pas utiliser --enforce.';
  const statutEn = document.getElementById('proposal_status_en');
  statutEn.textContent = review.status_en || anglais.status || 'Empty proposal: no operator remark is stored yet.';
  statutEn.className = statut === 'current' ? 'status-current' : (statut === 'stale' ? 'status-stale' : 'status-empty');
  document.getElementById('proposal_status_fr').textContent = review.status_fr || francais.status || 'Proposition vide : aucune remarque operateur n est encore stockee.';
  fillList('proposal_notes_en', anglais.observation_notes || proposal.observation_notes || []);
  fillList('proposal_notes_fr', francais.observation_notes || proposal.observation_notes_fr || []);
  fillList('proposal_candidates_en', anglais.exception_candidates || []);
  fillList('proposal_candidates_fr', francais.exception_candidates || []);
  fillList('proposal_ideas_en', anglais.tuning_ideas || proposal.tuning_ideas || []);
  fillList('proposal_ideas_fr', francais.tuning_ideas || proposal.tuning_ideas_fr || []);
  document.getElementById('proposal_disclaimer_en').textContent = anglais.disclaimer || proposal.disclaimer_en || '';
  document.getElementById('proposal_disclaimer_fr').textContent = francais.disclaimer || proposal.disclaimer_fr || '';
  const derniere = review.last_decision || null;
  const couvre = !!review.decision_covers_current_remarks;
  document.getElementById('proposal_last_decision').textContent = derniere
    ? ('Last local note: ' + (derniere.decision || '') + ' at ' + (derniere.timestamp || '') + (couvre ? ' (covers current remarks)' : ' (does not cover current remarks)') + '. / Derniere note locale : ' + (derniere.decision || '') + ' a ' + (derniere.timestamp || '') + (couvre ? ' (couvre les remarques courantes)' : ' (ne couvre pas les remarques courantes)') + '.')
    : 'No local accept or dismiss note yet. / Aucune note locale d acceptation ou de rejet pour l instant.';
  const revueAutorisee = !!review.review_allowed;
  document.getElementById('btn_accept').disabled = !revueAutorisee;
  document.getElementById('btn_dismiss').disabled = !revueAutorisee;
  document.getElementById('review_gate_en').textContent = revueAutorisee
    ? ''
    : 'Accept or dismiss stays blocked until the proposal is current.';
  document.getElementById('review_gate_fr').textContent = revueAutorisee
    ? ''
    : 'Accepter ou rejeter reste bloque tant que la proposition n est pas a jour.';
  document.getElementById('feedback_loop').textContent = JSON.stringify({
    remark_count: summary.remark_count || 0,
    latest_remark: summary.latest_remark || null,
    profile: summary.profile || {},
    proposal_status: statut,
    empty: !!review.empty,
    stale: !!review.stale,
    observation_notes: proposal.observation_notes || [],
    observation_notes_fr: proposal.observation_notes_fr || [],
    exception_candidates: proposal.exception_candidates || [],
    tuning_ideas: proposal.tuning_ideas || [],
    last_decision: derniere,
    decision_covers_current_remarks: couvre,
    review_allowed: revueAutorisee,
    advisory: true,
    applies_containment: false,
    changes_dry_run: false
  }, null, 2);
  } finally {
    refreshEnCours = false;
  }
}
function fillList(id, items) {
  const el = document.getElementById(id);
  el.replaceChildren();
  (items || []).forEach(item => {
    const li = document.createElement('li');
    li.textContent = String(item);
    el.appendChild(li);
  });
  if (!el.childNodes.length) {
    const li = document.createElement('li');
    li.textContent = '(none) / (aucun)';
    el.appendChild(li);
  }
}
async function sendCmd(action) {
  const messages = {
    CUT_WAN: 'Record a WAN-cut request only? This page does not cut the network. / Enregistrer seulement une demande de coupure WAN ? Cette page ne coupe pas le reseau.',
    RESTORE: 'Record a restore request only? This page does not restore the network. / Enregistrer seulement une demande de retablissement ? Cette page ne retablit pas le reseau.'
  };
  if (!confirm(messages[action] || action)) return;
  const res = await fetch('/api/action', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': JETON},
    body: JSON.stringify({action})
  });
  refresh();
}
async function sendFeedback() {
  const payload = {
    category: document.getElementById('fb_cat').value,
    system_context: document.getElementById('fb_ctx').value || 'Not specified / Non precise',
    whitelisted_process: document.getElementById('fb_proc').value.trim() || null,
    whitelisted_ip: document.getElementById('fb_ip').value.trim() || null,
    description: document.getElementById('fb_desc').value.trim() || 'No description / Aucune description'
  };
  const res = await fetch('/api/feedback', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': JETON},
    body: JSON.stringify(payload)
  });
  let message = 'Failed / Echec (' + res.status + ')';
  if (res.ok) {
    const charge = await res.json();
    const remarque = charge.last_remark || {};
    message = remarque.recorded_local_exception
      ? 'Remark saved. Local exception recorded. Containment unchanged. / Remarque enregistree. Exception locale enregistree. Confinement inchange.'
      : 'Remark saved. Observation unchanged. / Remarque enregistree. Observation inchangee.';
  }
  document.getElementById('fb_status').textContent = message;
  if (res.ok) {
    document.getElementById('fb_desc').value = '';
    refresh();
  }
  setTimeout(() => { document.getElementById('fb_status').textContent = ''; }, 4000);
}
async function reviewProposal(decision) {
  const payload = {
    decision: decision,
    note: document.getElementById('proposal_note').value.trim()
  };
  const res = await fetch('/api/proposal-review', {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CSRF-Token': JETON},
    body: JSON.stringify(payload)
  });
  document.getElementById('proposal_review_status').textContent = res.ok
    ? 'Local note saved. Observation unchanged. / Note locale enregistree. Observation inchangee.'
    : 'Review blocked until the proposal is current / Revue bloquee tant que la proposition n est pas a jour (' + res.status + ')';
  if (res.ok) {
    document.getElementById('proposal_note').value = '';
    refresh();
  }
  setTimeout(() => { document.getElementById('proposal_review_status').textContent = ''; }, 4000);
}
setInterval(refresh, 1000);
refresh();
</script>
</body>
</html>"""


class CrisisDashboardHandler(BaseHTTPRequestHandler):
    server_version = "SwarmDefenseConsole/0.1"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _port_effectif(self) -> int:
        try:
            return int(self.server.server_address[1])
        except (AttributeError, IndexError, TypeError, ValueError):
            return PORT

    def _host_valide(self) -> bool:
        hote = (self.headers.get("Host") or "").strip()
        port = self._port_effectif()
        return hote in {f"{HOST}:{port}", f"localhost:{port}"}

    def _origine_valide(self) -> bool:
        origine = (self.headers.get("Origin") or "").strip()
        if not origine:
            return True
        port = self._port_effectif()
        return origine in {f"http://{HOST}:{port}", f"http://localhost:{port}"}

    def _repondre(self, code: int, corps: bytes, type_contenu: str = "text/plain; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", type_contenu)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        try:
            self.wfile.write(corps)
        except (ConnectionAbortedError, BrokenPipeError, ConnectionResetError):
            return

    def do_GET(self) -> None:
        if not self._host_valide():
            self._repondre(403, b"Host refuse")
            return
        route = urlparse(self.path).path
        if route == "/":
            page = HTML_PAGE.replace("__CSRF_TOKEN__", JETON_CSRF)
            self._repondre(200, page.encode("utf-8"), "text/html; charset=utf-8")
            return
        if route == "/api/status":
            etat = ETAT.load()
            if psutil is not None:
                etat["cpu"] = round(psutil.cpu_percent(interval=None), 1)
                etat["ram"] = round(psutil.virtual_memory().percent, 1)
            else:
                etat["cpu"] = None
                etat["ram"] = None
            etat["feedback_loop"] = BOUCLE_FEEDBACK.snapshot(write=False)
            etat["pack_version"] = version_console()
            vue_journal = lire_journal_operateur(JOURNAL_FILE)
            etat["journal"] = vue_journal.get("events") or []
            etat["journal_omitted_test_leftovers"] = int(
                vue_journal.get("omitted_test_leftovers") or 0
            )
            etat["next_safe_action"] = (
                (etat["feedback_loop"].get("operator_review") or {}).get("next_safe_action")
            )
            etat["cli"] = {"command": "python pack_cli.py"}
            etat["mcp"] = {
                "command": "python pack_cli.py mcp",
                "transport": "stdio",
                "allow_enforce": False,
                "config": config_mcp(),
            }
            etat["ai_models"] = snapshot_ia(generate=False, retry=False)
            self._repondre(200, json.dumps(etat, default=str).encode("utf-8"), "application/json")
            return
        self._repondre(404, b"introuvable")

    def do_POST(self) -> None:
        try:
            longueur = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            longueur = -1
        if longueur < 0:
            self._repondre(400, b"Content-Length invalide")
            return
        if longueur > TAILLE_MAX_CORPS:
            self._repondre(413, b"Corps de requete refuse")
            return
        corps_brut = self.rfile.read(longueur) if longueur > 0 else b""
        if not self._host_valide():
            self._repondre(403, b"Host refuse")
            return
        if not self._origine_valide():
            self._repondre(403, b"Origine refusee")
            return
        jeton = (self.headers.get("X-CSRF-Token") or "").strip()
        if not secrets.compare_digest(jeton, JETON_CSRF):
            self._repondre(403, b"Jeton CSRF invalide")
            return
        if longueur <= 0:
            self._repondre(413, b"Corps de requete refuse")
            return
        try:
            corps = json.loads(corps_brut or b"{}")
        except json.JSONDecodeError:
            self._repondre(400, b"JSON invalide")
            return
        route = urlparse(self.path).path
        if route == "/api/action":
            action = str(corps.get("action", ""))[:64]
            if action not in {"CUT_WAN", "RESTORE"}:
                self._repondre(400, b"Action inconnue")
                return
            COMMANDE_FILE.parent.mkdir(parents=True, exist_ok=True)
            COMMANDE_FILE.write_text(action, encoding="utf-8")
            ETAT.push_event(f"Action manuelle demandee : {action}")
            self._repondre(200, b"action enregistree")
            return
        if route == "/api/feedback":
            remarque = GESTIONNAIRE.submit_critique(
                category=str(corps.get("category", "TUNING_IDEA")),
                system_context=str(corps.get("system_context", "Unknown"))[:200],
                description=str(corps.get("description", ""))[:2000],
                whitelisted_ip=corps.get("whitelisted_ip"),
                whitelisted_process=corps.get("whitelisted_process"),
            )
            instantane = BOUCLE_FEEDBACK.refresh()
            instantane["last_remark"] = {
                "recorded_local_exception": bool(remarque.get("recorded_local_exception")),
                "applies_containment": False,
                "changes_dry_run": False,
            }
            self._repondre(
                200,
                json.dumps(instantane, default=str).encode("utf-8"),
                "application/json",
            )
            return
        if route == "/api/proposal-review":
            try:
                instantane = BOUCLE_FEEDBACK.record_operator_decision(
                    str(corps.get("decision", "")),
                    str(corps.get("note", "")),
                )
            except ValueError:
                self._repondre(
                    400,
                    b"Decision refusee: proposal must be current. "
                    b"Decision refusee : la proposition doit etre a jour.",
                )
                return
            self._repondre(
                200,
                json.dumps(instantane, default=str).encode("utf-8"),
                "application/json",
            )
            return
        self._repondre(404, b"introuvable")


class ServeurConsole(ThreadingHTTPServer):
    """HTTP local : un port deja pris doit echouer, y compris sous Windows."""

    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self) -> None:
        if os.name == "nt":
            exclusif = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
            if exclusif is not None:
                self.socket.setsockopt(socket.SOL_SOCKET, exclusif, 1)
        super().server_bind()


def build_server(host: str | None = None, port: int | None = None) -> ThreadingHTTPServer:
    hote = HOST if host is None else host
    port_ecoute = PORT if port is None else port
    if hote not in HOTES_LOCAUX:
        raise OSError(f"dashboard host refused: {hote}")
    hote_ecoute = "127.0.0.1" if hote == "localhost" else hote
    return ServeurConsole((hote_ecoute, port_ecoute), CrisisDashboardHandler)


def main() -> int:
    appliquer_ecoute_locale()
    try:
        serveur = build_server()
    except OSError as erreur:
        print(f"[WEB-CONSOLE] Start failed: {erreur}")
        print(f"[WEB-CONSOLE] Echec de demarrage : {erreur}")
        return 1
    print(f"[WEB-CONSOLE] Local console ready on http://{HOST}:{PORT} (CSRF token active)")
    print(f"[WEB-CONSOLE] Console locale prete sur http://{HOST}:{PORT} (jeton CSRF actif)")
    print("[WEB-CONSOLE] Default tracking page. Page de suivi par defaut.")
    thread = threading.Thread(target=serveur.serve_forever, daemon=True)
    thread.start()
    try:
        while True:
            thread.join(1.0)
    except KeyboardInterrupt:
        print("[WEB-CONSOLE] Stopped.")
        print("[WEB-CONSOLE] Arret.")
        serveur.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
