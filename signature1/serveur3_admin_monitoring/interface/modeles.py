"""Modèles HTML de l'interface web (démo locale et production)."""

import html
from datetime import datetime
from typing import Dict, List, Tuple

import config


def _navigation(page_active: str) -> str:
    entrees = [
        ("dashboard", "Tableau de bord", "/dashboard", "DASH"),
        ("utilisateurs", "Utilisateurs", "/utilisateurs", "USR"),
        ("generer-cle", "Générer clé privée", "/generer-cle", "KEY"),
        ("attribuer-certificat", "Attribuer certificat", "/attribuer-certificat", "CRT"),
        ("journal", "Consulter journal", "/journal", "LOG"),
        ("config", "Configuration", "/config", "CFG"),
    ]
    return "".join(
        f'<a class="nav-item{" active" if page_active == code else ""}" href="{url}">'
        f'<span class="nav-icon" aria-hidden="true">{icone}</span>'
        f"<span>{label}</span></a>"
        for code, label, url, icone in entrees
    )


def _format_horodatage(iso: str) -> str:
    if not iso:
        return "—"
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.strftime("%d/%m/%Y %H:%M:%S UTC")
    except ValueError:
        return html.escape(iso)


def _badge_certificat(statut: str) -> str:
    labels = {
        "valide": "Valide",
        "expire": "Expiré",
        "revoque": "Révoqué",
        "absent": "Absent",
    }
    label = labels.get(statut, statut)
    return f'<span class="badge badge-{html.escape(statut)}">{html.escape(label)}</span>'


def _badge_journal(statut: str) -> str:
    mapping = {
        "SIGNE": ("signe", "Signé"),
        "NON_SIGNE_CERT_ABSENT": ("warning", "Non signé"),
        "ERREUR": ("danger", "Erreur"),
    }
    classe, label = mapping.get(statut, ("neutral", statut or "Inconnu"))
    return f'<span class="badge badge-{classe}">{html.escape(label)}</span>'


def _cartes_kpi(items: List[Tuple[str, str, str, str]]) -> str:
    cartes = []
    for valeur, libelle, variante, icone in items:
        cartes.append(
            f'<article class="kpi kpi-{html.escape(variante)}">'
            f'<div class="kpi-icon" aria-hidden="true">{html.escape(icone)}</div>'
            f'<div class="kpi-body">'
            f'<p class="kpi-value">{html.escape(str(valeur))}</p>'
            f'<p class="kpi-label">{html.escape(libelle)}</p>'
            f"</div></article>"
        )
    return f'<section class="kpi-grid">{"".join(cartes)}</section>'


def _alerte(message: str, variante: str = "ok") -> str:
    icones = {"ok": "✓", "err": "!", "info": "i", "warn": "!"}
    return (
        f'<div class="alert alert-{html.escape(variante)}">'
        f'<span class="alert-icon" aria-hidden="true">{icones.get(variante, "·")}</span>'
        f'<div style="flex:1">{html.escape(message)}</div>'
        f'<button type="button" class="alert-close" onclick="fermerAlerte(this)" aria-label="Fermer">&times;</button>'
        f"</div>"
    )


def _base(titre: str, contenu: str, page_active: str = "") -> str:
    liens = _navigation(page_active)
    prod = config.mode_production()
    titre_app = "Signature S/MIME · Administration" if prod else "Signature S/MIME · Démonstration"
    sous_titre = (
        "Console opérateur — certificats et journalisation"
        if prod
        else "Environnement de test local — composez, administrez, auditez"
    )
    badge_env = (
        '<span class="env-badge env-prod">Production — Appliance HSM Réseau Dédiée</span>'
        if prod
        else '<span class="env-badge env-demo">Démo — Appliance HSM Réseau Dédiée</span>'
    )
    annee = datetime.now().year
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>{html.escape(titre)} — Signature .cm</title>
  <style>
    :root {{
      --bg: #f0f2f5; --surface: #ffffff; --border: #e2e8f0; --border-strong: #cbd5e1;
      --text: #0f172a; --text-muted: #64748b; --primary: #1e3a5f; --primary-hover: #152a45;
      --accent: #2563eb; --accent-soft: #eff6ff; --success: #047857; --success-bg: #ecfdf5;
      --warning: #b45309; --warning-bg: #fffbeb; --danger: #b91c1c; --danger-bg: #fef2f2;
      --neutral-bg: #f1f5f9; --sidebar-w: 260px; --radius: 10px;
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.06);
      --font: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
      --mono: "Cascadia Code", "SF Mono", Consolas, monospace;
    }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: var(--font); background: var(--bg); color: var(--text); line-height: 1.5; }}
    .app {{ display: flex; min-height: 100vh; }}
    .sidebar {{
      width: var(--sidebar-w); background: linear-gradient(180deg, #0f2744 0%, #1a365d 100%);
      color: #e2e8f0; display: flex; flex-direction: column; flex-shrink: 0;
      position: sticky; top: 0; height: 100vh;
    }}
    .brand {{ padding: 1.5rem 1.25rem 1.25rem; border-bottom: 1px solid rgba(255,255,255,.08); text-align: center; }}
    .brand-logo {{
      display: block; width: 110px; height: 110px; object-fit: cover;
      border-radius: 50%; margin: 0 auto .85rem; background: #fff; padding: 2px;
      box-shadow: 0 4px 10px rgba(0,0,0,0.35); border: 2px solid rgba(255,255,255,0.25);
    }}
    .brand h1 {{ margin: 0; font-size: .95rem; font-weight: 600; color: #fff; line-height: 1.35; }}
    .brand p {{ margin: .35rem 0 0; font-size: .78rem; color: #94a3b8; }}
    .env-badge {{
      display: inline-block; margin-top: .65rem; padding: .2rem .55rem; border-radius: 999px;
      font-size: .68rem; font-weight: 600; letter-spacing: .04em; text-transform: uppercase;
    }}
    .env-prod {{ background: rgba(248, 113, 113, .2); color: #fecaca; }}
    .env-demo {{ background: rgba(96, 165, 250, .2); color: #bfdbfe; }}
    .sidebar-nav {{ padding: 1rem .75rem; flex: 1; }}
    .nav-item {{
      display: flex; align-items: center; gap: .65rem; padding: .65rem .85rem; margin-bottom: .25rem;
      border-radius: 8px; color: #cbd5e1; text-decoration: none; font-size: .9rem; font-weight: 500;
    }}
    .nav-item:hover {{ background: rgba(255,255,255,.08); color: #fff; }}
    .nav-item.active {{ background: rgba(255,255,255,.14); color: #fff; }}
    .nav-icon {{ width: 1.25rem; text-align: center; font-size: .72rem; font-weight: 700; font-family: var(--mono); }}
    .sidebar-footer {{ padding: 1rem 1.25rem; border-top: 1px solid rgba(255,255,255,.08); font-size: .72rem; color: #64748b; }}
    .main {{ flex: 1; min-width: 0; display: flex; flex-direction: column; }}
    .topbar {{
      background: var(--surface); border-bottom: 1px solid var(--border); padding: 1.1rem 2rem;
      position: sticky; top: 0; z-index: 10;
    }}
    .topbar h2 {{ margin: 0; font-size: 1.35rem; font-weight: 600; }}
    .topbar-brand {{ display: none; height: 36px; width: auto; margin-bottom: .5rem; }}
    .topbar-meta {{ margin: .2rem 0 0; font-size: .82rem; color: var(--text-muted); }}
    .content {{ padding: 1.5rem 2rem 2.5rem; max-width: 1280px; width: 100%; }}
    .panel {{
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      box-shadow: var(--shadow-sm); margin-bottom: 1.25rem; overflow: hidden;
    }}
    .panel-header {{
      padding: 1rem 1.25rem; border-bottom: 1px solid var(--border);
      display: flex; align-items: center; justify-content: space-between; gap: 1rem; flex-wrap: wrap;
    }}
    .panel-header h3 {{ margin: 0; font-size: .95rem; font-weight: 600; }}
    .panel-header p {{ margin: .2rem 0 0; font-size: .82rem; color: var(--text-muted); }}
    .panel-body {{ padding: 1.25rem; }}
    .panel-body.flush {{ padding: 0; }}
    .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 1rem; margin-bottom: 1.25rem; }}
    .kpi {{
      background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 1.1rem 1.15rem; display: flex; align-items: flex-start; gap: .85rem; box-shadow: var(--shadow-sm);
    }}
    .kpi-icon {{
      width: 2.5rem; height: 2.5rem; border-radius: 8px; display: flex; align-items: center;
      justify-content: center; font-size: .7rem; font-weight: 700; font-family: var(--mono); flex-shrink: 0;
    }}
    .kpi-primary .kpi-icon {{ background: var(--accent-soft); color: var(--accent); }}
    .kpi-success .kpi-icon {{ background: var(--success-bg); color: var(--success); }}
    .kpi-warning .kpi-icon {{ background: var(--warning-bg); color: var(--warning); }}
    .kpi-danger .kpi-icon {{ background: var(--danger-bg); color: var(--danger); }}
    .kpi-neutral .kpi-icon {{ background: var(--neutral-bg); color: var(--text-muted); }}
    .kpi-value {{ margin: 0; font-size: 1.65rem; font-weight: 700; line-height: 1.1; }}
    .kpi-label {{ margin: .2rem 0 0; font-size: .78rem; color: var(--text-muted); }}
    .badge {{
      display: inline-flex; padding: .22rem .6rem; border-radius: 999px;
      font-size: .72rem; font-weight: 600; white-space: nowrap;
    }}
    .badge-valide, .badge-signe {{ background: var(--success-bg); color: var(--success); }}
    .badge-expire, .badge-warning {{ background: var(--warning-bg); color: var(--warning); }}
    .badge-revoque, .badge-danger {{ background: var(--danger-bg); color: var(--danger); }}
    .badge-absent, .badge-neutral {{ background: var(--neutral-bg); color: var(--text-muted); }}
    .alert {{
      display: flex; align-items: center; gap: .75rem; padding: .85rem 1.15rem; border-radius: var(--radius);
      margin-bottom: 1.25rem; font-size: .9rem; border: 1px solid transparent;
      box-shadow: 0 4px 12px rgba(0,0,0,0.06); position: relative;
      animation: slideDownAlert 0.35s ease-out;
      transition: opacity 0.5s ease, transform 0.5s ease, max-height 0.5s ease, margin 0.5s ease, padding 0.5s ease;
      overflow: hidden; max-height: 200px;
    }}
    @keyframes slideDownAlert {{
      from {{ opacity: 0; transform: translateY(-10px); }}
      to {{ opacity: 1; transform: translateY(0); }}
    }}
    .alert-close {{
      background: none; border: none; font-size: 1.35rem; line-height: 1; cursor: pointer;
      color: inherit; opacity: 0.65; padding: 0 .25rem; margin-left: auto; transition: opacity .2s;
    }}
    .alert-close:hover {{ opacity: 1; }}
    .alert-ok {{ background: var(--success-bg); border-color: #a7f3d0; color: #065f46; }}
    .alert-err {{ background: var(--danger-bg); border-color: #fecaca; color: #991b1b; }}
    .alert-info {{ background: var(--accent-soft); border-color: #bfdbfe; color: #1e40af; }}
    .data-table {{ width: 100%; border-collapse: collapse; font-size: .86rem; }}
    .data-table th {{
      text-align: left; padding: .75rem 1.25rem; background: #f8fafc; color: var(--text-muted);
      font-weight: 600; font-size: .72rem; text-transform: uppercase; letter-spacing: .05em;
      border-bottom: 1px solid var(--border);
    }}
    .data-table td {{ padding: .85rem 1.25rem; border-bottom: 1px solid var(--border); vertical-align: middle; }}
    .data-table tbody tr:hover {{ background: #f8fafc; }}
    .data-table tbody tr:last-child td {{ border-bottom: none; }}
    .data-table .mono {{ font-family: var(--mono); font-size: .78rem; color: var(--text-muted); }}
    .data-table .email {{ font-weight: 500; }}
    .empty-state {{ text-align: center; padding: 3rem 1.5rem; color: var(--text-muted); }}
    .empty-state strong {{ display: block; color: var(--text); margin-bottom: .35rem; }}
    label {{ display: block; font-weight: 600; margin: .75rem 0 .3rem; font-size: .82rem; }}
    label:first-child {{ margin-top: 0; }}
    .hint {{ font-size: .78rem; color: var(--text-muted); margin: .25rem 0 .5rem; }}
    input, select, textarea {{
      width: 100%; padding: .6rem .75rem; border: 1px solid var(--border-strong);
      border-radius: 8px; font: inherit; background: #fff;
    }}
    input:focus, select:focus, textarea:focus {{
      outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(37, 99, 235, .15);
    }}
    textarea {{ min-height: 120px; resize: vertical; }}
    .btn {{
      display: inline-flex; align-items: center; justify-content: center;
      background: var(--primary); color: #fff; border: none; padding: .6rem 1.15rem;
      border-radius: 8px; cursor: pointer; font: inherit; font-weight: 600; font-size: .88rem;
      text-decoration: none;
    }}
    .btn:hover {{ background: var(--primary-hover); }}
    .btn-secondary {{ background: #475569; }}
    .btn-danger {{ background: var(--danger); }}
    .btn-ghost {{ background: transparent; color: var(--text); border: 1px solid var(--border-strong); }}
    .btn-sm {{ padding: .4rem .75rem; font-size: .8rem; }}
    .btn-group {{ display: flex; gap: .5rem; flex-wrap: wrap; align-items: center; }}
    .grid-2 {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 1.25rem; }}
    .search-input {{ max-width: 320px; }}
    .integrity-banner {{
      display: flex; align-items: center; justify-content: space-between; gap: 1rem;
      padding: 1rem 1.25rem; border-radius: var(--radius); margin-bottom: 1.25rem; border: 1px solid transparent;
    }}
    .integrity-ok {{ background: var(--success-bg); border-color: #6ee7b7; }}
    .integrity-err {{ background: var(--danger-bg); border-color: #fca5a5; }}
    pre {{
      background: #0f172a; color: #e2e8f0; padding: 1rem; border-radius: 8px; overflow-x: auto;
      font-size: .78rem; font-family: var(--mono); white-space: pre-wrap; word-break: break-all; margin: 0;
    }}
    .actions form {{ display: inline; }}
    .etapes {{ counter-reset: etape; list-style: none; padding: 0; margin: 0; }}
    .etapes li {{ counter-increment: etape; padding: .65rem 0 .65rem 2.75rem; position: relative; border-bottom: 1px solid var(--border); }}
    .etapes li::before {{
      content: counter(etape); position: absolute; left: 0; background: var(--primary); color: #fff;
      width: 1.75rem; height: 1.75rem; border-radius: 50%; text-align: center; line-height: 1.75rem; font-size: .78rem;
    }}
    .grille {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }}
    @media (max-width: 1024px) {{
      .sidebar {{ display: none; }}
      .content, .topbar {{ padding: 1rem; }}
      .topbar-brand {{ display: block; }}
      .grid-2, .grille {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="app">
    <aside class="sidebar" aria-label="Navigation principale">
      <div class="brand">
        <img class="brand-logo" src="/static/antic-logo.png"
             alt="ANTIC — Agence Nationale des Technologies de l'Information et de la Communication">
        <h1 style="margin:0;font-size:1.15rem;font-weight:700;color:#fff;letter-spacing:.05em">ANTIC</h1>
        <p style="margin:.35rem 0 0;font-size:.73rem;color:#94a3b8;line-height:1.35;font-weight:500">
          Agence Nationale des Technologies de l'Information et de la Communication
        </p>
      </div>
      <nav class="sidebar-nav">{liens}</nav>
      <div class="sidebar-footer">Module EF-SIGN · ANTIC/DNC · {annee}</div>
    </aside>
    <div class="main">
      <header class="topbar">
        <img class="topbar-brand" src="/static/antic-logo.png" alt="ANTIC">
        <h2>{html.escape(titre)}</h2>
        <p class="topbar-meta">Messagerie nationale · domaine .cm</p>
      </header>
      <main class="content">{contenu}</main>
    </div>
  </div>
  <div id="modal-justification" style="display:none;position:fixed;z-index:1000;left:0;top:0;width:100%;height:100%;background:rgba(15,23,42,0.65);backdrop-filter:blur(4px);align-items:center;justify-content:center;">
    <div style="background:var(--surface);border-radius:var(--radius);max-width:620px;width:90%;padding:1.5rem;border:1px solid var(--border);box-shadow:0 20px 25px -5px rgba(0,0,0,0.3);">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);padding-bottom:.75rem;margin-bottom:1rem;">
        <h3 id="modal-titre" style="margin:0;font-size:1.1rem;color:var(--primary)">Détails de la signature</h3>
        <button type="button" onclick="fermerModal()" style="background:none;border:none;font-size:1.5rem;cursor:pointer;color:var(--text-muted)">&times;</button>
      </div>
      <div id="modal-corps" style="font-size:.9rem;line-height:1.6">
      </div>
      <div style="margin-top:1.25rem;text-align:right">
        <button type="button" class="btn btn-ghost btn-sm" onclick="fermerModal()">Fermer</button>
      </div>
    </div>
  </div>
  <div id="modal-creer-utilisateur" style="display:none;position:fixed;z-index:1000;left:0;top:0;width:100%;height:100%;background:rgba(15,23,42,0.65);backdrop-filter:blur(4px);align-items:center;justify-content:center;">
    <div style="background:var(--surface);border-radius:var(--radius);max-width:520px;width:90%;padding:1.5rem;border:1px solid var(--border);box-shadow:0 20px 25px -5px rgba(0,0,0,0.3);">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);padding-bottom:.75rem;margin-bottom:1rem;">
        <h3 style="margin:0;font-size:1.1rem;color:var(--primary)">Créer un nouvel utilisateur</h3>
        <button type="button" onclick="fermerModalCreer()" style="background:none;border:none;font-size:1.5rem;cursor:pointer;color:var(--text-muted)">&times;</button>
      </div>
      <form method="post" action="/utilisateurs/creer">
        <label>Adresse e-mail .cm</label>
        <p class="hint">Gmail et domaines publics refusés.</p>
        <input name="email" type="email" placeholder="nouvel.agent@ministere.cm"
               pattern="[^@]+@[a-zA-Z0-9.-]+\\.cm"
               title="Adresse en .cm uniquement" required>
        <label>Nom complet (Prénom Nom)</label>
        <input name="nom" placeholder="Prénom Nom" required>
        <label>Notes (optionnel)</label>
        <input name="notes" placeholder="Service, direction…">
        <label class="hint" style="display:flex;gap:.5rem;align-items:center;margin-top:1rem">
          <input type="checkbox" name="emettre_certificat" value="1" checked>
          Émettre aussi le certificat S/MIME maintenant
        </label>
        <div style="margin-top:1.5rem;display:flex;justify-content:flex-end;gap:.75rem">
          <button type="button" class="btn btn-ghost" onclick="fermerModalCreer()">Annuler</button>
          <button type="submit" class="btn">Créer l'utilisateur</button>
        </div>
      </form>
    </div>
  </div>
  <div id="modal-certificat" style="display:none;position:fixed;z-index:1000;left:0;top:0;width:100%;height:100%;background:rgba(15,23,42,0.65);backdrop-filter:blur(4px);align-items:center;justify-content:center;">
    <div style="background:var(--surface);border-radius:var(--radius);max-width:560px;width:90%;padding:1.5rem;border:1px solid var(--border);box-shadow:0 20px 25px -5px rgba(0,0,0,0.3);">
      <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);padding-bottom:.75rem;margin-bottom:1rem;">
        <h3 id="modal-cert-titre" style="margin:0;font-size:1.1rem;color:var(--primary)">Détails du certificat X.509 S/MIME</h3>
        <button type="button" onclick="fermerModalCertificat()" style="background:none;border:none;font-size:1.5rem;cursor:pointer;color:var(--text-muted)">&times;</button>
      </div>
      <div id="modal-cert-corps" style="font-size:.9rem;line-height:1.6">
      </div>
      <div style="margin-top:1.5rem;display:flex;justify-content:flex-end;">
        <button type="button" class="btn btn-ghost" onclick="fermerModalCertificat()">Fermer</button>
      </div>
    </div>
  </div>
  <script>
    function fermerAlerte(el) {{
      var alert = el.closest ? el.closest('.alert') : el.parentElement;
      if (!alert) return;
      alert.style.opacity = '0';
      alert.style.transform = 'translateY(-10px)';
      setTimeout(function() {{
        alert.style.maxHeight = '0';
        alert.style.margin = '0';
        alert.style.padding = '0';
        setTimeout(function() {{ alert.remove(); }}, 500);
      }}, 300);
    }}
    document.addEventListener('DOMContentLoaded', function() {{
      setTimeout(function() {{
        document.querySelectorAll('.alert').forEach(function(alert) {{
          alert.style.opacity = '0';
          alert.style.transform = 'translateY(-10px)';
          setTimeout(function() {{
            alert.style.maxHeight = '0';
            alert.style.margin = '0';
            alert.style.padding = '0';
            setTimeout(function() {{ alert.remove(); }}, 500);
          }}, 300);
        }});
      }}, 4500);
    }});
    function ouvrirModalCreer() {{
      document.getElementById('modal-creer-utilisateur').style.display = 'flex';
    }}
    function fermerModalCreer() {{
      document.getElementById('modal-creer-utilisateur').style.display = 'none';
    }}
    function ouvrirModalCertificat(email, sujet, serie, de, a, statut) {{
      document.getElementById('modal-cert-titre').innerText = "Certificat X.509 S/MIME — " + email;
      document.getElementById('modal-cert-corps').innerHTML = 
        "<p><strong>Expéditeur / Email :</strong> " + email + "</p>" +
        "<p><strong>Sujet (Distinguished Name) :</strong><br><code class='mono' style='font-size:.8rem;word-break:break-all'>" + (sujet || "—") + "</code></p>" +
        "<p><strong>Numéro de Série :</strong><br><code class='mono' style='font-size:.8rem'>" + (serie || "—") + "</code></p>" +
        "<p><strong>Valide du :</strong> " + (de || "—") + "</p>" +
        "<p><strong>Valide jusqu'au :</strong> " + (a || "—") + "</p>" +
        "<p><strong>Statut cryptographique :</strong><br><span class='badge badge-neutral' style='font-size:.85rem;padding:.3rem .7rem;margin-top:.3rem;display:inline-block'>" + (statut ? statut.toUpperCase() : "INCONNU") + "</span></p>";
      document.getElementById('modal-certificat').style.display = 'flex';
    }}
    function fermerModalCertificat() {{
      document.getElementById('modal-certificat').style.display = 'none';
    }}
    function ouvrirModal(email, statut, horodatage, msgId, detail, hash) {{
      document.getElementById('modal-titre').innerText = "Justification du statut : " + statut;
      document.getElementById('modal-corps').innerHTML = 
        "<p><strong>Expéditeur :</strong> " + email + "</p>" +
        "<p><strong>Horodatage :</strong> " + horodatage + "</p>" +
        "<p><strong>Message-ID :</strong> <br><code class='mono' style='font-size:.8rem'>" + msgId + "</code></p>" +
        "<p><strong>Diagnostic / Justification :</strong><br><span class='badge badge-neutral' style='font-size:.85rem;padding:.4rem .8rem;margin-top:.3rem;display:inline-block'>" + detail + "</span></p>";
      document.getElementById('modal-justification').style.display = 'flex';
    }}
    function fermerModal() {{
      document.getElementById('modal-justification').style.display = 'none';
    }}
    document.querySelectorAll('[data-filter-table]').forEach(function(input) {{
      var target = document.getElementById(input.dataset.filterTable);
      if (!target) return;
      input.addEventListener('input', function() {{
        var q = input.value.toLowerCase();
        target.querySelectorAll('tbody tr').forEach(function(row) {{
          row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
        }});
      }});
    }});
  </script>
</body>
</html>"""


def page_composer(expediteurs: list, message: dict = None) -> str:
    message = message or {}
    corps_defaut = "Bonjour,\n\nCeci est mon message de test.\n\nCordialement,"
    options = "".join(
        f'<option value="{html.escape(e)}"'
        f'{" selected" if message.get("expediteur") == e else ""}>'
        f"{html.escape(e)}</option>"
        for e in expediteurs
    )
    if not options:
        options = '<option value="">— aucun agent — créez-en un dans Certificats</option>'

    contenu = f"""
    <article class="panel">
      <header class="panel-header"><h3>Composer un message</h3></header>
      <div class="panel-body">
        <p class="hint">L'agent clique « Envoyer ». Le serveur intercepte et signe sans action de l'agent.</p>
        <form method="post" action="/signer">
          <label for="expediteur">Expéditeur (From)</label>
          <select name="expediteur" id="expediteur" required>{options}</select>
          <label for="destinataire">Destinataire (To)</label>
          <p class="hint">Adresse <strong>.cm</strong> uniquement — Gmail, Outlook, Yahoo, etc. refusés.</p>
          <input name="destinataire" id="destinataire" type="email" required
                 pattern="[^@]+@[a-zA-Z0-9.-]+\\.cm"
                 title="Adresse en .cm uniquement (pas Gmail ni .com)"
                 value="{html.escape(message.get('destinataire', 'agent2@test.cm'))}">
          <label for="sujet">Objet (Subject)</label>
          <input name="sujet" id="sujet" required
                 value="{html.escape(message.get('sujet', 'Note de service - test manuel'))}">
          <label for="corps">Corps du message</label>
          <textarea name="corps" id="corps" required>{html.escape(message.get('corps', corps_defaut))}</textarea>
          <p style="margin-top:1rem"><button type="submit" class="btn">Envoyer au serveur et signer</button></p>
        </form>
      </div>
    </article>
    <article class="panel">
      <header class="panel-header"><h3>Profils de test</h3></header>
      <div class="panel-body">
        <ul>
          <li><strong>agent1@test.cm</strong> — certificat valide</li>
          <li><strong>agent-expire@test.cm</strong> — certificat expiré</li>
          <li><strong>agent-revoque@test.cm</strong> — certificat révoqué</li>
          <li><strong>nouvel agent</strong> — créez-le dans Certificats</li>
        </ul>
      </div>
    </article>
    """
    return _base("Composer", contenu, "composer")


def page_resultat_signature(donnees: dict) -> str:
    statut = donnees.get("statut_signature", "")
    classe_alerte = "ok" if statut == "SIGNE" else "err" if statut == "ERREUR" else "info"
    verif = donnees.get("verification", "")
    verif_classe = "ok" if verif == "VALIDE" else "err" if verif == "INVALIDE" else "info"

    contenu = f"""
    {_alerte(donnees.get('resume', ''), classe_alerte)}
    <div class="grille">
      <article class="panel">
        <header class="panel-header"><h3>Décision du moteur</h3></header>
        <div class="panel-body">
          <p><strong>Expéditeur :</strong> {html.escape(donnees.get('expediteur', ''))}</p>
          <p><strong>État du certificat :</strong> {_badge_certificat(donnees.get('statut_cert', 'absent'))}</p>
          <p><strong>Statut signature :</strong> {html.escape(statut)}</p>
          <p><strong>Politique :</strong> {html.escape(donnees.get('politique', ''))}</p>
          <p><strong>Détail :</strong> {html.escape(donnees.get('detail', '—'))}</p>
        </div>
      </article>
      <article class="panel">
        <header class="panel-header"><h3>Vérification cryptographique</h3></header>
        <div class="panel-body">
          {_alerte(f"OpenSSL : {verif or 'N/A'}", verif_classe)}
          <p class="hint">{html.escape(donnees.get('detail_verif', ''))}</p>
        </div>
      </article>
    </div>
    <article class="panel">
      <header class="panel-header"><h3>Message original</h3></header>
      <div class="panel-body"><pre>{html.escape(donnees.get('message_original', ''))}</pre></div>
    </article>
    <article class="panel">
      <header class="panel-header"><h3>Message signé complet</h3></header>
      <div class="panel-body"><pre>{html.escape(donnees.get('message_signe', ''))}</pre></div>
    </article>
    <p><a class="btn" href="/">← Composer un autre message</a></p>
    """
    return _base("Résultat", contenu, "composer")


def _badge_booleen(valeur: bool) -> str:
    if valeur:
        return '<span class="badge badge-signe">Oui</span>'
    return '<span class="badge badge-danger">Non</span>'


def page_utilisateurs(
    utilisateurs: list,
    stats: dict,
    message: str = "",
    erreur: str = "",
) -> str:
    """Page de gestion des comptes utilisateurs avec tableau complet."""
    alertes = ""
    if message:
        alertes += _alerte(message, "ok")
    if erreur:
        alertes += _alerte(erreur, "err")

    kpis = _cartes_kpi([
        (str(stats.get("total", 0)), "Utilisateurs BD", "primary", "USR"),
        (str(stats.get("avec_cert", 0)), "Avec certificat", "success", "OK"),
        (str(stats.get("sans_cert", 0)), "Sans certificat", "warning", "ABS"),
        (str(stats.get("valide", 0)), "Certificats valides", "success", "SIG"),
    ])

    lignes = ""
    for u in utilisateurs:
        exp_js = html.escape(u.email).replace("'", "\\'")
        sujet_js = html.escape(getattr(u, 'sujet_cert', '')).replace("'", "\\'")
        serie_js = html.escape(getattr(u, 'serie_cert', '')).replace("'", "\\'")
        val_de_js = html.escape(getattr(u, 'valide_de', '')).replace("'", "\\'")
        val_a_js = html.escape(getattr(u, 'valide_jusqua', '')).replace("'", "\\'")
        stat_js = html.escape(getattr(u, 'statut_cert', '')).replace("'", "\\'")

        if getattr(u, 'a_certificat', False) or u.statut_cert != "absent":
            cellule_cert = f"""<button type="button" class="btn btn-ghost btn-sm"
                                       onclick="ouvrirModalCertificat('{exp_js}', '{sujet_js}', '{serie_js}', '{val_de_js}', '{val_a_js}', '{stat_js}')">
                          Oui 📜
                        </button>"""
        else:
            cellule_cert = '<span class="badge badge-neutral">Non</span>'

        lignes += f"""
        <tr>
          <td><strong>{html.escape(getattr(u, 'nom', ''))}</strong></td>
          <td>{html.escape(getattr(u, 'prenom', ''))}</td>
          <td class="email">{html.escape(u.email)}</td>
          <td>{cellule_cert}</td>
          <td>{_badge_certificat(u.statut_cert)}</td>
          <td>{_badge_booleen(getattr(u, 'a_cle_privee', False))}</td>
        </tr>"""

    if lignes:
        tableau = f"""<table class="data-table" id="table-utilisateurs">
          <thead><tr>
            <th>Nom</th>
            <th>Prénom</th>
            <th>Email</th>
            <th>Certificat</th>
            <th>État certificat</th>
            <th>Clé privée</th>
          </tr></thead>
          <tbody>{lignes}</tbody>
        </table>"""
    else:
        tableau = (
            '<div class="empty-state"><strong>Aucun utilisateur enregistré</strong>'
            "Créez un compte ci-dessous pour l'enregistrer en base de données.</div>"
        )

    contenu = f"""
    {alertes}
    {kpis}
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Registre des utilisateurs</h3>
          <p>Comptes persistants (SQLite) — domaine .cm — synchronisés avec le coffre</p>
        </div>
        <div style="display:flex;gap:.75rem;align-items:center">
          <input type="search" class="search-input" placeholder="Rechercher un utilisateur…"
                 data-filter-table="table-utilisateurs" aria-label="Filtrer les utilisateurs">
          <button type="button" class="btn btn-sm" onclick="ouvrirModalCreer()">+ Créer un utilisateur</button>
        </div>
      </header>
      <div class="panel-body flush">{tableau}</div>
    </article>
    """
    return _base("Utilisateurs", contenu, "utilisateurs")


def page_admin(agents: list, message: str = "", erreur: str = "") -> str:
    stats = {"total": 0, "valide": 0, "expire": 0, "revoque": 0}
    lignes = ""
    for a in agents:
        stats["total"] += 1
        if a.statut in stats:
            stats[a.statut] += 1
        if a.statut == "valide":
            bouton = f"""
            <form method="post" action="/admin/revoquer"
                  onsubmit="return confirm('Révoquer le certificat de {html.escape(a.email)} ?');">
              <input type="hidden" name="email" value="{html.escape(a.email)}">
              <button type="submit" class="btn btn-danger btn-sm">Révoquer</button>
            </form>"""
        else:
            bouton = '<span class="hint">—</span>'
        serie = a.serie
        serie_aff = (serie[:18] + "…") if len(serie) > 18 else serie
        lignes += f"""<tr>
          <td class="email">{html.escape(a.email)}</td>
          <td>{_badge_certificat(a.statut)}</td>
          <td class="mono">{html.escape(a.valide_de)} → {html.escape(a.valide_jusqua)}</td>
          <td class="mono" title="{html.escape(serie)}">{html.escape(serie_aff)}</td>
          <td class="actions">{bouton}</td>
        </tr>"""

    kpis = _cartes_kpi([
        (str(stats["total"]), "Agents enregistrés", "primary", "ALL"),
        (str(stats["valide"]), "Certificats valides", "success", "OK"),
        (str(stats["expire"]), "Expirés", "warning", "EXP"),
        (str(stats["revoque"]), "Révoqués", "danger", "REV"),
    ])

    alertes = ""
    if message:
        alertes += _alerte(message, "ok")
    if erreur:
        alertes += _alerte(erreur, "err")

    if lignes:
        tableau = f"""<table class="data-table" id="table-agents">
          <thead><tr>
            <th>Utilisateur</th><th>Statut</th><th>Période de validité</th><th>N° de série</th><th>Actions</th>
          </tr></thead>
          <tbody>{lignes}</tbody>
        </table>"""
    else:
        tableau = (
            '<div class="empty-state"><strong>Aucun certificat provisionné</strong>'
            "Utilisez le formulaire ci-dessous pour émettre un premier certificat.</div>"
        )

    formulaire_expire = ""
    if not config.mode_production():
        formulaire_expire = """
        <article class="panel">
          <header class="panel-header">
            <div><h3>Certificat expiré (démo)</h3><p>Génère un certificat déjà expiré pour les tests.</p></div>
          </header>
          <div class="panel-body">
            <form method="post" action="/admin/expirer">
              <label>Adresse e-mail .cm</label>
              <input name="email" type="email" placeholder="agent.expire@ministere.cm" required>
              <label>Nom complet</label>
              <input name="nom" value="Agent Expire Test" required>
              <p style="margin-top:1rem"><button type="submit" class="btn btn-secondary">Créer certificat expiré</button></p>
            </form>
          </div>
        </article>"""

    contenu = f"""
    {alertes}
    {kpis}
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Registre des certificats S/MIME</h3>
          <p>État des identités de signature serveur — domaine .cm uniquement</p>
        </div>
        <input type="search" class="search-input" placeholder="Rechercher un utilisateur…"
               data-filter-table="table-agents" aria-label="Filtrer les certificats">
      </header>
      <div class="panel-body flush">{tableau}</div>
    </article>
    <div class="grid-2">
      <article class="panel">
        <header class="panel-header">
          <div>
            <h3>Demande de certificat</h3>
            <p>Provisionnement : clé → CSR → émission PKI → coffre sécurisé</p>
          </div>
        </header>
        <div class="panel-body">
          <form method="post" action="/admin/provisionner">
            <label>Adresse e-mail</label>
            <p class="hint">Doit se terminer par <strong>.cm</strong> — Gmail, .com et messageries publiques refusés.</p>
            <input name="email" type="email" placeholder="nouvel.agent@ministere.cm"
                   pattern="[^@]+@[a-zA-Z0-9.-]+\\.cm"
                   title="Adresse en .cm uniquement (pas Gmail ni .com)" required>
            <label>Nom complet de l'agent</label>
            <input name="nom" placeholder="Prénom Nom" required>
            <p style="margin-top:1.25rem"><button type="submit" class="btn">Émettre le certificat</button></p>
          </form>
        </div>
      </article>
      {formulaire_expire}
    </div>
    """
    return _base("Administration des certificats", contenu, "admin")


def page_generer_cle(
    utilisateurs: list,
    message: str = "",
    erreur: str = "",
) -> str:
    """Page pour attribuer ou générer une clé privée pour un utilisateur en BD."""
    alertes = ""
    if message:
        alertes += _alerte(message, "ok")
    if erreur:
        alertes += _alerte(erreur, "err")

    options_users = "".join(
        f'<option value="{html.escape(u.email)}">{html.escape(u.email)} — {html.escape(getattr(u, "nom", u.email))} {html.escape(getattr(u, "prenom", ""))}</option>'
        for u in utilisateurs
    )
    if not options_users:
        options_users = '<option value="">— aucun utilisateur en BD —</option>'

    contenu = f"""
    {alertes}
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Générer / Attribuer une clé privée</h3>
          <p>Génération d'une paire de clés RSA (2048 / 4096 bits) dans le coffre ou HSM pour un utilisateur présent dans la BD</p>
        </div>
      </header>
      <div class="panel-body">
        <form method="post" action="/generer-cle">
          <label>Utilisateur de la base de données</label>
          <select name="email" required>
            <option value="">— Sélectionner un utilisateur —</option>
            {options_users}
          </select>

          <label style="margin-top:1rem">Taille de la clé RSA</label>
          <select name="taille_cle">
            <option value="2048" selected>RSA 2048 bits (Standard)</option>
            <option value="4096">RSA 4096 bits (Haute sécurité)</option>
          </select>

          <label style="margin-top:1rem">Destination du stockage cryptographique</label>
          <div style="padding:.75rem 1rem;background:var(--success-bg);border:1px solid rgba(4,120,87,0.25);border-radius:6px;color:var(--success);font-weight:600;font-size:.9rem;display:flex;align-items:center;gap:.5rem">
            <span>🛡️ Appliance HSM Réseau Dédiée (Network PKCS#11 Appliance — Datacenter Yaoundé / Douala)</span>
          </div>
          <input type="hidden" name="cible_stockage" value="hsm">

          <p style="margin-top:1.5rem">
            <button type="submit" class="btn">Générer la clé privée</button>
          </p>
        </form>
      </div>
    </article>
    """
    return _base("Générer clé privée", contenu, "generer-cle")


def page_attribuer_certificat(
    utilisateurs: list,
    message: str = "",
    erreur: str = "",
) -> str:
    """Page pour attribuer et faire une demande de certificat pour un utilisateur en BD."""
    alertes = ""
    if message:
        alertes += _alerte(message, "ok")
    if erreur:
        alertes += _alerte(erreur, "err")

    options_users = "".join(
        f'<option value="{html.escape(u.email)}">{html.escape(u.email)} — {html.escape(getattr(u, "nom", u.email))}</option>'
        for u in utilisateurs
    )
    if not options_users:
        options_users = '<option value="">— aucun utilisateur en BD —</option>'

    contenu = f"""
    {alertes}
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Attribuer et Demander un Certificat S/MIME</h3>
          <p>Émission d'un certificat X.509 par la PKI ANTIC (Serveur 2) pour un utilisateur de la BD</p>
        </div>
      </header>
      <div class="panel-body">
        <form method="post" action="/attribuer-certificat">
          <label>Utilisateur bénéficiaire</label>
          <select name="email" required>
            <option value="">— Sélectionner un utilisateur —</option>
            {options_users}
          </select>

          <p style="margin-top:1.5rem">
            <button type="submit" class="btn">Demander et attribuer le certificat</button>
          </p>
        </form>
      </div>
    </article>
    """
    return _base("Attribuer certificat", contenu, "attribuer-certificat")


def page_config(
    politique_actuelle: str,
    message: str = "",
    erreur: str = "",
) -> str:
    """Page de configuration de la politique d'envoi (fail-open / fail-closed)."""
    alertes = ""
    if message:
        alertes += _alerte(message, "ok")
    if erreur:
        alertes += _alerte(erreur, "err")

    is_fail_open = politique_actuelle.lower() == "fail-open"
    is_fail_closed = politique_actuelle.lower() == "fail-closed"

    contenu = f"""
    {alertes}
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Appliance HSM PKCS#11 Exclusif — Statut Cryptographique</h3>
          <p>Délégation intégrale de la signature S/MIME au boîtier HSM matériel / SoftHSM2</p>
        </div>
      </header>
      <div class="panel-body">
        <div style="display:flex;gap:1.5rem;align-items:center;padding:1.1rem;background:var(--success-bg);border:1px solid rgba(4,120,87,0.2);border-radius:8px;margin-bottom:1.5rem">
          <div style="font-size:2rem">🛡️</div>
          <div>
            <strong style="color:var(--success);font-size:1.05rem">Appliance HSM Actives & Sécurisée (Zero Disk Key Policy)</strong>
            <p style="margin:.3rem 0 0;font-size:.85rem;color:var(--text-muted)">
              Toutes les paires de clés RSA sont scellées exclusivement dans le boîtier HSM PKCS#11. Aucune clé privée n'est générée ni stockée sur le disque dur local ou le réseau SAN.
            </p>
          </div>
        </div>

        <form method="post" action="/config">
          <div style="display:flex;flex-direction:column;gap:1.25rem;margin-bottom:1.5rem">
            <label style="display:flex;gap:.75rem;align-items:flex-start;cursor:pointer;padding:1rem;border:1px solid var(--border);border-radius:8px;background:{'var(--accent-soft)' if is_fail_open else 'var(--surface)'}">
              <input type="radio" name="politique" value="fail-open" {'checked' if is_fail_open else ''} style="margin-top:.2rem">
              <div>
                <strong style="font-size:1rem;color:var(--primary)">fail-open (Livraison Permissive)</strong>
                <p style="margin:.25rem 0 0;font-size:.85rem;color:var(--text-muted)">
                  En cas d'absence de certificat ou d'erreur technique, l'e-mail est quand même transmis au destinataire (non signé).
                  <em>Recommandé en phase de déploiement initial.</em>
                </p>
              </div>
            </label>

            <label style="display:flex;gap:.75rem;align-items:flex-start;cursor:pointer;padding:1rem;border:1px solid var(--border);border-radius:8px;background:{'var(--danger-bg)' if is_fail_closed else 'var(--surface)'}">
              <input type="radio" name="politique" value="fail-closed" {'checked' if is_fail_closed else ''} style="margin-top:.2rem">
              <div>
                <strong style="font-size:1rem;color:var(--danger)">fail-closed (Strict / Sécurité Maximale)</strong>
                <p style="margin:.25rem 0 0;font-size:.85rem;color:var(--text-muted)">
                  En cas d'absence de certificat ou d'erreur technique, l'e-mail est <strong>rejeté</strong> avec un code d'erreur SMTP (aucun e-mail non signé ne quitte l'organisation).
                  <em>Exigé pour la conformité gouvernementale stricte.</em>
                </p>
              </div>
            </label>
          </div>

          <button type="submit" class="btn">Enregistrer la politique</button>
        </form>
      </div>
    </article>
    """
    return _base("Configuration", contenu, "config")


def page_journal(
    entrees: List[Dict],
    integrite: Tuple[bool, str],
    stats: Dict[str, int],
    chemin_journal: str = "",
) -> str:
    valide, message_integrite = integrite
    classe_integrite = "integrity-ok" if valide else "integrity-err"
    titre_integrite = "Chaîne d'intégrité vérifiée" if valide else "Anomalie d'intégrité détectée"

    kpis = _cartes_kpi([
        (str(stats.get("total", 0)), "Événements affichés", "primary", "LOG"),
        (str(stats.get("signe", 0)), "Signatures réussies", "success", "SIG"),
        (str(stats.get("non_signe", 0)), "Non signés", "warning", "NS"),
        (str(stats.get("erreur", 0)), "Erreurs techniques", "danger", "ERR"),
    ])

    lignes = ""
    for e in entrees:
        empreinte = e.get("empreinte_precedente", "")
        msg_id = e.get("message_id", "—")
        detail = e.get("detail", "Signature effectuée avec succès")
        statut = e.get("statut", "")
        horodatage = _format_horodatage(e.get("horodatage", ""))
        expediteur = e.get("expediteur", "")

        # Découpage date et heure
        dt_parties = horodatage.split(" ")
        date_envoi = dt_parties[0] if len(dt_parties) > 0 else horodatage
        heure_envoi = dt_parties[1] if len(dt_parties) > 1 else ""

        # Échappements pour le JS modal
        exp_js = html.escape(expediteur).replace("'", "\\'")
        stat_js = html.escape(statut).replace("'", "\\'")
        horo_js = html.escape(horodatage).replace("'", "\\'")
        msg_js = html.escape(msg_id).replace("'", "\\'")
        det_js = html.escape(detail).replace("'", "\\'")
        hash_js = html.escape(empreinte).replace("'", "\\'")

        badge_action = f"""
        <button type="button" class="btn btn-ghost btn-sm"
                onclick="ouvrirModal('{exp_js}', '{stat_js}', '{horo_js}', '{msg_js}', '{det_js}', '{hash_js}')">
          Détails / Justification 🔍
        </button>"""

        lignes += f"""<tr>
          <td class="email"><strong>{html.escape(expediteur)}</strong></td>
          <td>{_badge_journal(statut)}</td>
          <td class="mono">{html.escape(date_envoi)}</td>
          <td class="mono">{html.escape(heure_envoi)}</td>
          <td>{badge_action}</td>
        </tr>"""

    if lignes:
        tableau = f"""<table class="data-table" id="table-journal">
          <thead><tr>
            <th>Email</th>
            <th>Statut signature</th>
            <th>Date d'envoi</th>
            <th>Heure</th>
            <th>Justification</th>
          </tr></thead>
          <tbody>{lignes}</tbody>
        </table>"""
    else:
        tableau = (
            '<div class="empty-state"><strong>Journal vide</strong>'
            "Aucune opération de signature enregistrée pour le moment.</div>"
        )

    meta_fichier = (
        f'<p class="hint" style="margin:0">Fichier : <code>{html.escape(chemin_journal)}</code></p>'
        if chemin_journal
        else ""
    )

    contenu = f"""
    <div class="integrity-banner {classe_integrite}">
      <div>
        <strong>{html.escape(titre_integrite)}</strong>
        <p>{html.escape(message_integrite)}</p>
      </div>
      <div class="btn-group">
        <button type="button" class="btn btn-ghost btn-sm" onclick="location.reload()">Actualiser</button>
      </div>
    </div>
    {kpis}
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Consulter le Journal des Opérations</h3>
          <p>Audit et traçabilité des opérations de signature EF-SIGN</p>
          {meta_fichier}
        </div>
        <input type="search" class="search-input" placeholder="Rechercher par email ou statut…"
               data-filter-table="table-journal" aria-label="Filtrer le journal">
      </header>
      <div class="panel-body flush">{tableau}</div>
    </article>
    """
    return _base("Consulter journal", contenu, "journal")


def page_monitoring(donnees_monitoring: dict) -> str:
    """Page du Tableau de Bord de Surveillance (Monitoring & Santé)."""
    postfix_status = donnees_monitoring.get("postfix", (False, "Inconnu"))
    coffre_status  = donnees_monitoring.get("coffre", (False, "Inconnu"))
    journal_status = donnees_monitoring.get("journal", (False, "Inconnu"))
    alertes_exp    = donnees_monitoring.get("alertes_expiration", [])
    backend_info   = donnees_monitoring.get("backend_info", "Filesystem")

    kpis = _cartes_kpi([
        ("Actif" if postfix_status[0] else "Inactif", "Postfix (Filtre)", "success" if postfix_status[0] else "danger", "PFX"),
        ("Accessible" if coffre_status[0] else "Erreur", f"Coffre ({backend_info.split()[0]})", "success" if coffre_status[0] else "danger", "CFR"),
        ("Intègre" if journal_status[0] else "Anomalie", "Journal Audit SHA-256", "success" if journal_status[0] else "danger", "JRN"),
        (str(len(alertes_exp)), "Alertes Expiration (J-30)", "warning" if alertes_exp else "success", "ALT"),
    ])

    lignes_alertes = ""
    for a in alertes_exp:
        lignes_alertes += f"""<tr>
          <td class="email">{html.escape(a.get('email', ''))}</td>
          <td class="mono">{html.escape(a.get('expire_le', ''))}</td>
          <td><span class="badge badge-warning">{a.get('jours_restants', '?')} jours restants</span></td>
          <td>
            <form method="post" action="/monitoring/notifier">
              <input type="hidden" name="email" value="{html.escape(a.get('email', ''))}">
              <button type="submit" class="btn btn-sm btn-secondary">Envoyer rappel email</button>
            </form>
          </td>
        </tr>"""

    if lignes_alertes:
        tableau_alertes = f"""<table class="data-table">
          <thead><tr><th>Agent</th><th>Date Expiration</th><th>Statut</th><th>Action</th></tr></thead>
          <tbody>{lignes_alertes}</tbody>
        </table>"""
    else:
        tableau_alertes = '<div class="empty-state"><strong>Aucune alerte d\'expiration</strong>Tous les certificats sont valides au-delà de 30 jours.</div>'

    contenu = f"""
    {kpis}
    <div class="grid-2">
      <article class="panel">
        <header class="panel-header"><h3>Statut des Composants Système</h3></header>
        <div class="panel-body">
          <p><strong>Filtre Postfix :</strong> {_alerte(postfix_status[1], 'ok' if postfix_status[0] else 'err')}</p>
          <p><strong>Coffre & HSM :</strong> {_alerte(coffre_status[1], 'ok' if coffre_status[0] else 'err')}</p>
          <p><strong>Journal Chaîné :</strong> {_alerte(journal_status[1], 'ok' if journal_status[0] else 'err')}</p>
        </div>
      </article>
      <article class="panel">
        <header class="panel-header"><h3>Intégration PKI ANTIC</h3></header>
        <div class="panel-body">
          <p><strong>URL API PKI :</strong> <code>https://pki.antic.cm/api/v1</code></p>
          <p><strong>Dernière CRL :</strong> Synchronisée (automatique)</p>
          <p><strong>Backend actif :</strong> {html.escape(backend_info)}</p>
        </div>
      </article>
    </div>
    <article class="panel">
      <header class="panel-header">
        <div>
          <h3>Alertes d'expiration de certificats (J-30)</h3>
          <p>Agent nécessitant un renouvellement imminent auprès de la PKI ANTIC</p>
        </div>
      </header>
      <div class="panel-body flush">{tableau_alertes}</div>
    </article>
    """
    return _base("Monitoring & Santé Système", contenu, "monitoring")


def page_aide() -> str:
    """Page d'aide et documentation de la console d'administration."""
    contenu = """
    <article class="panel">
      <header class="panel-header"><h3>Guide d'utilisation S/MIME</h3></header>
      <div class="panel-body">
        <p>Console d'administration et de supervision du système de signature S/MIME nationale (domaine .cm).</p>
      </div>
    </article>
    """
    return _base("Guide & Aide", contenu, "aide")


def page_dashboard(stats: dict, journal_entrees: list, donnees_mon: dict) -> str:
    """Page Tableau de bord principal (vue globale avant la section Utilisateurs)."""
    kpis = _cartes_kpi([
        (str(stats.get("total", 0)), "Utilisateurs BD", "primary", "USR"),
        (str(stats.get("valide", 0)), "Certificats valides", "success", "SIG"),
        (str(stats.get("avec_cert", 0)), "Avec certificat", "success", "OK"),
        (str(config.ECHEC_MODE).upper(), "Politique d'envoi", "warning", "CFG"),
    ])

    lignes_recentes = ""
    for entry in journal_entrees[:5]:
        horo = _format_horodatage(entry.get("horodatage", ""))
        lignes_recentes += f"""
        <tr>
          <td class="email">{html.escape(entry.get('expediteur', ''))}</td>
          <td>{_badge_journal(entry.get('statut', ''))}</td>
          <td class="mono">{horo}</td>
          <td>
            <button type="button" class="btn btn-ghost btn-sm"
                    onclick="ouvrirModal('{html.escape(entry.get('expediteur', ''))}', '{html.escape(entry.get('statut', ''))}', '{html.escape(horo)}', '{html.escape(entry.get('message_id', ''))}', '{html.escape(entry.get('detail', ''))}', '{html.escape(entry.get('hash_chaine', ''))}')">
              Détails 🔍
            </button>
          </td>
        </tr>"""

    if not lignes_recentes:
        lignes_recentes = '<tr><td colspan="4" class="empty-state">Aucune transaction enregistrée.</td></tr>'

    tableau_journal = f"""
    <table class="data-table">
      <thead><tr>
        <th>Expéditeur</th>
        <th>Statut signature</th>
        <th>Horodatage</th>
        <th>Action</th>
      </tr></thead>
      <tbody>{lignes_recentes}</tbody>
    </table>"""

    st_postfix = donnees_mon.get("postfix", (False, ""))
    st_coffre = donnees_mon.get("coffre", (False, ""))
    st_journal = donnees_mon.get("journal", (False, ""))

    ok_postfix = st_postfix[0] if isinstance(st_postfix, (tuple, list)) else bool(st_postfix)
    ok_coffre = st_coffre[0] if isinstance(st_coffre, (tuple, list)) else bool(st_coffre)
    ok_journal = st_journal[0] if isinstance(st_journal, (tuple, list)) else bool(st_journal)

    status_postfix_badge = '<span class="badge badge-signe">Opérationnel</span>' if ok_postfix else '<span class="badge badge-danger">Inaccessible</span>'
    status_coffre_badge = '<span class="badge badge-signe">Opérationnel</span>' if ok_coffre else '<span class="badge badge-danger">Inaccessible</span>'
    status_journal_badge = '<span class="badge badge-signe">Valide (SHA-256)</span>' if ok_journal else '<span class="badge badge-danger">Erreur intégrité</span>'

    contenu = f"""
    {kpis}
    <div class="grid-2" style="margin-top:1.25rem">
      <article class="panel">
        <header class="panel-header">
          <div>
            <h3>Dernières activités de signature</h3>
            <p>Journal d'audit en temps réel (Serveur 3)</p>
          </div>
          <a href="/journal" class="btn btn-ghost btn-sm">Voir tout le journal →</a>
        </header>
        <div class="panel-body flush">{tableau_journal}</div>
      </article>

      <article class="panel">
        <header class="panel-header">
          <div>
            <h3>État des Services de l'Infrastructure</h3>
            <p>Surveillance des composants clés S/MIME</p>
          </div>
        </header>
        <div class="panel-body">
          <ul class="etapes" style="padding-left:0">
            <li style="display:flex;justify-content:space-between;align-items:center">
              <div>
                <strong>Filtre Postfix (Serveur 1)</strong>
                <p class="hint" style="margin:0">Moteur de réinjection port 10026</p>
              </div>
              {status_postfix_badge}
            </li>
            <li style="display:flex;justify-content:space-between;align-items:center">
              <div>
                <strong>Coffre-Fort & HSM (Serveur 3)</strong>
                <p class="hint" style="margin:0">Stockage PKCS#11 / Chiffrement des clés</p>
              </div>
              {status_coffre_badge}
            </li>
            <li style="display:flex;justify-content:space-between;align-items:center">
              <div>
                <strong>Journal d'Audit Chaîné</strong>
                <p class="hint" style="margin:0">Intégrité des preuves cryptographiques</p>
              </div>
              {status_journal_badge}
            </li>
          </ul>
        </div>
      </article>
    </div>
    """
    return _base("Tableau de bord", contenu, "dashboard")

