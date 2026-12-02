// Verdea · web. Entrar, menú de módulos (como el V18) y navegación.
import * as db from './db.js';
import { $, esc, aviso } from './ui.js';
import { restaurantes, platos } from './maestros.js';
import { ajustes } from './ajustes.js';

/* Módulos del V18: [id, etiqueta, nombre, descripción, recuadros]. Recuadro: [ruta, nombre, descripción, listo] */
const NAV = [
  ['demand', 'Demand', 'Demand Planning', 'Recibe las ventas del TPV, prepara el histórico, entrena el modelo y entrega el forecast (ajustado por reservas) a Production Planning.', [
    ['integraciones', 'Integraciones', 'Ventas del TPV, equivalencias de productos y previsión externa.'],
    ['tpv', 'Histórico de ventas', 'Ventas reales por restaurante y plato: la base para entrenar el modelo.'],
    ['ml', 'Modelos predictivos', 'Preparación de datos, entrenamiento, previsión y seguimiento.'],
    ['fc', 'Forecast', 'Ventas previstas por plato, restaurante y día, con el ajuste por reservas.']]],
  ['produccion', 'Producción', 'Production Planning', '', []],
  ['material', 'Material', 'Material Planning', '', []],
  ['compras', 'Procurement', 'Procurement', '', []],
  ['inventario', 'Inventory', 'Inventory Management', '', []],
  ['direccion', 'Executive', 'Executive Management', '', []],
  ['maestros', 'Master Data', 'Master Data', 'Datos que usan todos los módulos: restaurantes, platos y parámetros.', [
    ['restaurantes', 'Restaurantes', 'Alta y formato de cada restaurante.', true],
    ['platos', 'Platos', 'Producto terminado: categoría, PVP, fecha de alta y regla de arranque.', true],
    ['ajustes', 'Ajustes', 'Horizonte, histórico, franjas horarias y cuánto se conserva.', true]]]
];
const VISTAS = { restaurantes, platos, ajustes };
const MOD = Object.fromEntries(NAV.map((m, i) => [m[0], { ...m, n: i + 1 }]));
const MOD_DE = {}; for (const m of NAV) for (const r of m[4]) MOD_DE[r[0]] = m[0];

function ruta() { const [a, b] = location.hash.replace(/^#\/?/, '').split('/'); return { mod: MOD[a] ? a : 'demand', vista: b && VISTAS[b] ? b : null }; }
export function ir(mod, vista) { location.hash = '#/' + mod + (vista ? '/' + vista : ''); }

function cabecera(r) {
  $('#cats').innerHTML = NAV.map((m, i) => `<button class="m${i + 1}" data-mod="${m[0]}"${r.mod == m[0] ? ' aria-current="page"' : ''}${m[4].length ? '' : ' disabled title="Pendiente en el MVP"'}><i>${String(i + 1).padStart(2, '0')}</i>${esc(m[1])}</button>`).join('');
  $('#cats').querySelectorAll('[data-mod]').forEach(b => b.onclick = () => ir(b.dataset.mod));
}

function menu(main, m) {
  main.innerHTML = `<div class="modh m${m.n}"><span class="modn">${String(m.n).padStart(2, '0')}</span><div><h1>${esc(m[2])}</h1><p class="lead">${esc(m[3])}</p></div></div>
    <div class="tiles">${m[4].map(t => `<button class="tile m${m.n}" data-vista="${t[0]}"${t[3] ? '' : ' disabled'}><strong>${esc(t[1])}</strong><span>${esc(t[2])}</span><em>${t[3] ? 'Abrir' : 'Siguiente paso del MVP'}</em></button>`).join('')}</div>`;
  main.querySelectorAll('[data-vista]').forEach(b => b.onclick = () => ir(m[0], b.dataset.vista));
}

export function migas(mod, nombre) {
  const m = MOD[mod];
  return `<div class="crumb m${m.n}"><i class="mdot"></i><button data-ir="${mod}">${String(m.n).padStart(2, '0')} · ${esc(m[2])}</button><span aria-hidden="true">›</span><span>${esc(nombre)}</span></div>`;
}

async function pintar() {
  const main = $('#main'), r = ruta();
  cabecera(r);
  $('#capa').innerHTML = '';
  try {
    if (r.vista) await VISTAS[r.vista](main, () => pintar());
    else menu(main, MOD[r.mod]);
    main.querySelectorAll('[data-ir]').forEach(b => b.onclick = () => ir(b.dataset.ir));
  } catch (e) {
    main.innerHTML = `<div class="errbox" role="alert"><b>No se han podido cargar los datos</b><span>${esc(e.message)}</span></div>`;
  }
  window.scrollTo(0, 0);
}

/* ---------- Entrar ---------- */
function pantallaEntrar(msg) {
  $('#top').hidden = true;
  $('#main').innerHTML = `<div class="login"><div class="brand"><span class="logo" aria-hidden="true">V</span><strong>Verdea</strong></div>
    <section class="card"><div class="card-b"><form id="f-entrar" novalidate>
      <h2>Entrar</h2>
      ${msg ? `<div class="errbox" role="alert"><span>${esc(msg)}</span></div>` : ''}
      <label class="fld"><span>Correo</span><input class="in" type="email" name="email" autocomplete="username" required></label>
      <label class="fld"><span>Contraseña</span><input class="in" type="password" name="password" autocomplete="current-password" required></label>
      <button class="btn p" type="submit">Entrar</button>
      <p class="note">Los usuarios los da de alta el administrador del grupo.</p>
    </form></div></section></div>`;
  const f = $('#f-entrar');
  f.email.focus();
  f.onsubmit = async e => {
    e.preventDefault();
    const b = f.querySelector('button'); b.disabled = true; b.textContent = 'Entrando…';
    try { await db.entrar(f.email.value.trim(), f.password.value); await arrancar(); }
    catch (err) { pantallaEntrar(err.message); }
  };
}

async function arrancar() {
  const s = await db.sesion();
  if (!s) return pantallaEntrar();
  const g = await db.miGrupo(true);
  if (!g) return pantallaEntrar('Tu usuario no está asociado a ningún grupo. Pide al administrador que te dé de alta.');
  $('#top').hidden = false;
  $('#grupo').textContent = g.nombre;
  $('#usuario').textContent = s.user.email;
  $('#salir').onclick = async () => { window.onhashchange = null; await db.salir(); history.replaceState(null, '', location.pathname); pantallaEntrar(); };
  window.onhashchange = pintar;
  pintar();
}

arrancar().catch(e => pantallaEntrar(e.message));
export { aviso };
