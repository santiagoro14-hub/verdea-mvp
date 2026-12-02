// Piezas de interfaz comunes
export const $ = (s, r = document) => r.querySelector(s);
export const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const nf = (v, d = 2) => v == null || v === '' ? '' : (+v).toLocaleString('es-ES', { maximumFractionDigits: d });
export const fe = v => v == null || v === '' ? '—' : (+v).toLocaleString('es-ES', { style: 'currency', currency: 'EUR' });
export const dmy = iso => iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4) : '—';
/* Número escrito en español (12,5 o 12.5). Vacío → null */
export const numES = v => { const s = String(v == null ? '' : v).trim(); if (!s) return null; const x = +s.replace(/\s/g, '').replace(',', '.'); return isFinite(x) ? x : NaN; };
export const pill = (c, t) => `<span class="pill ${c}">${esc(t)}</span>`;
export const page = (t, lead, right = '') => `<div class="ph"><div><h1>${t}</h1>${lead ? `<p class="lead">${lead}</p>` : ''}</div>${right}</div>`;
export const card = (t, sub, right, body, foot) => `<section class="card"><div class="card-h"><div><h2>${t}</h2>${sub ? `<p>${sub}</p>` : ''}</div>${right || ''}</div>${body}${foot ? `<div class="card-f">${foot}</div>` : ''}</section>`;
/* Bloque de ajustes: título y explicación a la izquierda, campos a la derecha */
export const bloque = (t, sub, body) => `<section class="blq"><div class="blq-t"><h2>${t}</h2>${sub ? `<p>${sub}</p>` : ''}</div><div class="blq-c">${body}</div></section>`;
export const tbl = (head, body) => `<div class="tw"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
export const empty = (t, cols) => `<tr><td colspan="${cols}" class="empty">${t}</td></tr>`;
/* Campo con etiqueta, ayuda y hueco para el error */
export const F = (id, label, control, ayuda = '') => `<label class="fld" data-campo="${id}"><span>${label}</span>${control}${ayuda ? `<small>${ayuda}</small>` : ''}</label>`;
export const inp = (id, v, o = {}) => `<input class="in" name="${id}" id="c_${id}" type="${o.type || 'text'}"${o.type ? '' : ' inputmode="' + (o.texto ? 'text' : 'decimal') + '"'} value="${esc(v == null ? '' : v)}"${o.ph ? ` placeholder="${esc(o.ph)}"` : ''} autocomplete="off">`;
export const sel = (id, v, opts) => `<select class="in" name="${id}" id="c_${id}">${opts.map(o => `<option value="${esc(o[0])}"${String(o[0]) == String(v ?? '') ? ' selected' : ''}>${esc(o[1])}</option>`).join('')}</select>`;

/* Errores en el propio campo (regla del V17): borde rojo, texto debajo, cursor en el primero */
export function limpiarErrores(raiz) {
  raiz.querySelectorAll('.fld.bad').forEach(f => f.classList.remove('bad'));
  raiz.querySelectorAll('.ferr').forEach(s => s.remove());
}
export function marcarError(raiz, campo, msg) {
  const f = raiz.querySelector(`[data-campo="${campo}"]`); if (!f) return;
  f.classList.add('bad'); f.insertAdjacentHTML('beforeend', `<small class="ferr" role="alert">${esc(msg)}</small>`);
}
export function enfocarPrimerError(raiz) {
  const n = raiz.querySelector('.fld.bad .in'); if (n) { n.scrollIntoView({ block: 'center' }); n.focus(); }
}
export function quitarErrorAlEscribir(raiz) {
  raiz.addEventListener('input', e => { const f = e.target.closest('.fld.bad'); if (f) { f.classList.remove('bad'); f.querySelectorAll('.ferr').forEach(s => s.remove()); } });
}
export const valores = raiz => Object.fromEntries([...raiz.querySelectorAll('[name]')].map(n => [n.name, n.value]));

/* Ficha lateral para editar */
export function ficha({ tipo, titulo, codigo, cuerpo, pie }) {
  $('#capa').innerHTML = `<div class="dr-back" data-cerrar></div><aside class="dr" role="dialog" aria-modal="true" aria-label="${esc(titulo)}">
    <div class="dr-h"><div><small>${esc(tipo)}</small><h2>${esc(titulo)}${codigo ? ` <span class="cod">${esc(codigo)}</span>` : ''}</h2></div><button class="btn x" data-cerrar aria-label="Cerrar">×</button></div>
    <form class="dr-b" novalidate>${cuerpo}</form><div class="dr-f">${pie}</div></aside>`;
  const dr = $('#capa .dr');
  $('#capa').querySelectorAll('[data-cerrar]').forEach(b => b.onclick = cerrarFicha);
  quitarErrorAlEscribir(dr);
  dr.querySelector('form').onsubmit = e => { e.preventDefault(); const g = dr.querySelector('[data-guardar]'); if (g) g.click(); };
  const n = dr.querySelector('.in'); if (n) n.focus();
  return dr;
}
export function cerrarFicha() { $('#capa').innerHTML = ''; }
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('#capa').innerHTML) cerrarFicha(); });

/* Confirmación (por ejemplo, antes de borrar) */
export function confirmar(titulo, texto, boton = 'Eliminar') {
  return new Promise(ok => {
    const capa = document.createElement('div');
    capa.innerHTML = `<div class="cf-back"></div><div class="cf" role="alertdialog" aria-modal="true"><h2>${esc(titulo)}</h2><div class="errbox"><span>${esc(texto)}</span></div>
      <div class="cf-f"><button class="btn" data-no>Cancelar</button><button class="btn danger-s" data-si>${esc(boton)}</button></div></div>`;
    document.body.appendChild(capa);
    const fin = v => { capa.remove(); ok(v); };
    capa.querySelector('[data-no]').onclick = () => fin(false);
    capa.querySelector('.cf-back').onclick = () => fin(false);
    capa.querySelector('[data-si]').onclick = () => fin(true);
    capa.querySelector('[data-no]').focus();
  });
}

let avisoT;
export function aviso(t) { const a = $('#aviso'); a.textContent = t; a.classList.add('on'); clearTimeout(avisoT); avisoT = setTimeout(() => a.classList.remove('on'), 2800); }
