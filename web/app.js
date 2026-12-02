// Verdea · web. Entrar, columna de módulos y navegación.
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
/* Módulos que forman la cadena de planificación (unidos por la línea en la columna) */
const CADENA = ['demand', 'produccion', 'material', 'compras', 'inventario'];
const VISTAS = { restaurantes, platos, ajustes };
const MOD = Object.fromEntries(NAV.map((m, i) => [m[0], { ...m, n: i + 1 }]));
const MOD_DE = {}; for (const m of NAV) for (const r of m[4]) MOD_DE[r[0]] = m[0];

function ruta() { const [a, b] = location.hash.replace(/^#\/?/, '').split('/'); return { mod: MOD[a] ? a : 'demand', vista: b && VISTAS[b] ? b : null }; }
export function ir(mod, vista) { location.hash = '#/' + mod + (vista ? '/' + vista : ''); }

/* Columna lateral: la cadena de planificación y, aparte, Executive y Master Data.
   El módulo abierto muestra debajo sus pantallas. */
function cabecera(r) {
  const item = m => {
    const abierto = r.mod == m[0];
    const sub = abierto && m[4].length ? `<ul class="sub">${m[4].map(t => `<li><button data-mod="${m[0]}" data-vista="${t[0]}"${r.vista == t[0] ? ' aria-current="page"' : ''}${t[3] ? '' : ' disabled title="Siguiente paso del MVP"'}>${esc(t[1])}</button></li>`).join('')}</ul>` : '';
    return `<li><button class="mod-b" data-mod="${m[0]}"${abierto ? ` aria-current="${r.vista ? 'true' : 'page'}"` : ''}${m[4].length ? '' : ' disabled title="Pendiente en el MVP"'}><i class="nodo" aria-hidden="true"></i>${esc(m[1])}</button>${sub}</li>`;
  };
  $('#cats').innerHTML = `<ol class="cadena">${NAV.filter(m => CADENA.includes(m[0])).map(item).join('')}</ol>` +
    `<ul class="aparte">${NAV.filter(m => !CADENA.includes(m[0])).map(item).join('')}</ul>`;
  $('#cats').querySelectorAll('button[data-mod]').forEach(b => b.onclick = () => { cerrarMenu(); ir(b.dataset.mod, b.dataset.vista); });
}

/* Menú en móvil: la columna se abre como panel */
function cerrarMenu() { document.body.classList.remove('menu-abierto'); $('#menu-b').setAttribute('aria-expanded', 'false'); }
$('#menu-b').onclick = () => {
  const abrir = !document.body.classList.contains('menu-abierto');
  document.body.classList.toggle('menu-abierto', abrir); $('#menu-b').setAttribute('aria-expanded', String(abrir));
  if (abrir) $('#cats button:not(:disabled)').focus();
};
$('#rail-back').onclick = cerrarMenu;
document.addEventListener('keydown', e => { if (e.key === 'Escape' && document.body.classList.contains('menu-abierto')) { cerrarMenu(); $('#menu-b').focus(); } });

function menu(main, m) {
  main.innerHTML = `<header class="modh"><h1>${esc(m[2])}</h1><p class="lead">${esc(m[3])}</p></header>
    <div class="indice">${m[4].map(t => `<button class="ent" data-vista="${t[0]}"${t[3] ? '' : ' disabled'}><span><strong>${esc(t[1])}</strong><span>${esc(t[2])}</span></span><em>${t[3] ? 'Abrir' : 'Siguiente paso del MVP'}</em></button>`).join('')}</div>`;
  main.querySelectorAll('[data-vista]').forEach(b => b.onclick = () => ir(m[0], b.dataset.vista));
}

export function migas(mod, nombre) {
  return `<nav class="crumb" aria-label="Ruta"><button data-ir="${mod}">${esc(MOD[mod][2])}</button><span aria-hidden="true">›</span><span>${esc(nombre)}</span></nav>`;
}

async function pintar() {
  const main = $('#main'), r = ruta();
  cerrarMenu();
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
  document.body.classList.remove('dentro', 'menu-abierto');
  $('#main').innerHTML = `<div class="login"><div class="login-marca"><span class="marca">Verdea</span></div>
    <div class="login-form"><form id="f-entrar" novalidate>
      <h1>Entrar</h1>
      ${msg ? `<div class="errbox" role="alert"><span>${esc(msg)}</span></div>` : ''}
      <label class="fld"><span>Correo</span><input class="in" type="email" name="email" autocomplete="username" required></label>
      <label class="fld"><span>Contraseña</span><input class="in" type="password" name="password" autocomplete="current-password" required></label>
      <button class="btn p" type="submit">Entrar</button>
      <p class="note">Los usuarios los da de alta el administrador del grupo.</p>
    </form></div></div>`;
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
  document.body.classList.add('dentro');
  $('#grupo').textContent = g.nombre;
  $('#usuario').textContent = s.user.email;
  $('#salir').onclick = async () => { window.onhashchange = null; await db.salir(); history.replaceState(null, '', location.pathname); pantallaEntrar(); };
  window.onhashchange = pintar;
  pintar();
}

arrancar().catch(e => pantallaEntrar(e.message));
export { aviso };
