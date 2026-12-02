// Master Data · Restaurantes y Platos
import * as db from './db.js';
import { esc, nf, fe, dmy, numES, pill, page, card, tbl, empty, F, inp, sel, ficha, cerrarFicha, confirmar, aviso,
  limpiarErrores, marcarError, enfocarPrimerError, valores } from './ui.js';
import { migas } from './app.js';

const FORMATOS = ['Calle', 'Oficinas', 'Centro comercial', 'Solo delivery'];
const CATEGORIAS = ['Entrante', 'Principal', 'Postre', 'Bebida'];
const fila = (id, celdas) => `<tr class="click" data-id="${esc(id)}" tabindex="0">${celdas}</tr>`;
function alPulsarFila(main, fn) {
  main.querySelectorAll('tr[data-id]').forEach(tr => {
    tr.onclick = () => fn(tr.dataset.id);
    tr.onkeydown = e => { if (e.key === 'Enter') fn(tr.dataset.id); };
  });
}
async function guardar(dr, tabla, id, datos, recargar, nombre) {
  const b = dr.querySelector('[data-guardar]'); b.disabled = true;
  try {
    if (id) await db.actualizar(tabla, id, datos); else await db.insertar(tabla, datos);
    cerrarFicha(); aviso(nombre + (id ? ' guardado' : ' creado')); recargar();
  } catch (e) {
    b.disabled = false;
    if (/código/.test(e.message)) { marcarError(dr, 'codigo', e.message); enfocarPrimerError(dr); }
    else marcarError(dr, 'nombre', e.message);
  }
}

/* ---------- Restaurantes ---------- */
export async function restaurantes(main, recargar) {
  const L = await db.listar('locales');
  main.innerHTML = migas('maestros', 'Restaurantes') +
    page('Restaurantes', 'Cada restaurante tiene sus propias ventas y su propia previsión. El formato cambia cómo le afectan la lluvia y los festivos.', '<button class="btn p" data-nuevo>Nuevo restaurante</button>') +
    card(L.length == 1 ? '1 restaurante' : L.length + ' restaurantes', 'Pulsa un restaurante para editarlo.', '',
      tbl('<th class="l">Código</th><th class="l">Nombre</th><th class="l">Formato</th>',
        L.map(l => fila(l.id, `<td class="l"><b>${esc(l.codigo)}</b></td><td class="l">${esc(l.nombre)}</td><td class="l">${esc(l.formato)}</td>`)).join('') ||
        empty('Todavía no hay restaurantes. Crea el primero con «Nuevo restaurante».', 3)),
      'El código tiene que coincidir con el del TPV (columna «Restaurante» del archivo de ventas).');
  main.querySelector('[data-nuevo]').onclick = () => fichaLocal(null, recargar);
  alPulsarFila(main, id => fichaLocal(L.find(l => l.id == id), recargar));
}

function fichaLocal(l, recargar) {
  const dr = ficha({
    tipo: 'Restaurante', titulo: l ? l.nombre : 'Nuevo restaurante', codigo: l?.codigo,
    cuerpo: `<div class="grid2">${F('codigo', 'Código', inp('codigo', l?.codigo, { texto: 1, ph: 'MAD-01' }), 'Como sale en el TPV.')}
      ${F('nombre', 'Nombre', inp('nombre', l?.nombre, { texto: 1, ph: 'Chamberí' }))}
      ${F('formato', 'Formato', sel('formato', l?.formato || 'Calle', FORMATOS.map(f => [f, f])), 'Cambia cómo le afectan la lluvia y los festivos.')}</div>`,
    pie: `${l ? '<button class="btn danger" data-borrar>Eliminar</button>' : '<span></span>'}<button class="btn p" data-guardar>${l ? 'Guardar' : 'Crear restaurante'}</button>`
  });
  dr.querySelector('[data-guardar]').onclick = () => {
    limpiarErrores(dr);
    const v = valores(dr), d = { codigo: v.codigo.trim().toUpperCase(), nombre: v.nombre.trim(), formato: v.formato };
    if (!d.codigo) marcarError(dr, 'codigo', 'Escribe el código del restaurante.');
    if (!d.nombre) marcarError(dr, 'nombre', 'Escribe el nombre del restaurante.');
    if (dr.querySelector('.fld.bad')) return enfocarPrimerError(dr);
    guardar(dr, 'locales', l?.id, d, recargar, 'Restaurante');
  };
  const b = dr.querySelector('[data-borrar]');
  if (b) b.onclick = async () => {
    if (!await confirmar(`¿Eliminar ${l.nombre} (${l.codigo})?`, 'Se borrarán también sus ventas, reservas, previsiones y seguimiento. No se puede deshacer.')) return;
    await db.borrar('locales', l.id); cerrarFicha(); aviso('Restaurante eliminado'); recargar();
  };
}

/* ---------- Platos ---------- */
const reglaTxt = (p, P) => {
  const ref = P.find(x => x.id == p.arranque_ref);
  if (ref) return 'Como ' + ref.nombre + ' × ' + nf(p.arranque_factor);
  if (+p.arranque_fijo > 0) return nf(p.arranque_fijo, 1) + ' raciones al día';
  return 'Media de lo vendido';
};

export async function platos(main, recargar) {
  const P = await db.listar('platos');
  const porCat = CATEGORIAS.map(c => [c, P.filter(p => p.categoria == c)]).filter(x => x[1].length);
  const body = porCat.map(([c, ps]) => `<tr class="g"><td class="l" colspan="6"><b>${c == 'Principal' ? 'Principales' : c + 's'}</b></td></tr>` +
    ps.map(p => fila(p.id, `<td class="l"><b>${esc(p.codigo)}</b></td><td class="l">${esc(p.nombre)}</td><td class="l">${esc(p.categoria)}</td><td>${fe(p.pvp)}</td><td>${p.fecha_alta ? dmy(p.fecha_alta) : '—'}</td><td class="l">${esc(reglaTxt(p, P))}</td>`)).join('')).join('');
  main.innerHTML = migas('maestros', 'Platos') +
    page('Platos', 'Lo que se vende y se prevé. Un plato nuevo, mientras no tenga 28 días de ventas, se prevé con su regla de arranque.', '<button class="btn p" data-nuevo>Nuevo plato</button>') +
    card(P.length == 1 ? '1 plato' : P.length + ' platos', 'Pulsa un plato para editarlo.', '',
      tbl('<th class="l">Código</th><th class="l">Plato</th><th class="l">Categoría</th><th>PVP</th><th>Alta</th><th class="l">Regla de arranque</th>',
        body || empty('Todavía no hay platos. Crea el primero con «Nuevo plato».', 6)),
      'Los productos del TPV se asignan a estos platos en Integraciones › Equivalencias.');
  main.querySelector('[data-nuevo]').onclick = () => fichaPlato(null, P, recargar);
  alPulsarFila(main, id => fichaPlato(P.find(p => p.id == id), P, recargar));
}

function fichaPlato(p, P, recargar) {
  const otros = P.filter(x => !p || x.id != p.id);
  const dr = ficha({
    tipo: 'Plato', titulo: p ? p.nombre : 'Nuevo plato', codigo: p?.codigo,
    cuerpo: `<div class="sec"><h3>Datos</h3><div class="grid2">
        ${F('codigo', 'Código', inp('codigo', p?.codigo, { texto: 1, ph: 'p1' }))}
        ${F('nombre', 'Nombre', inp('nombre', p?.nombre, { texto: 1, ph: 'Bowl de pollo teriyaki' }))}
        ${F('categoria', 'Categoría', sel('categoria', p?.categoria || 'Principal', CATEGORIAS.map(c => [c, c])))}
        ${F('pvp', 'PVP (€)', inp('pvp', p?.pvp == null ? '' : nf(p.pvp), { ph: '12,90' }))}
        ${F('fecha_alta', 'Fecha de alta', inp('fecha_alta', p?.fecha_alta || '', { type: 'date' }), 'Vacío si siempre ha estado en la carta.')}</div></div>
      <div class="sec"><h3>Regla de arranque</h3><p class="note">Mientras el plato no tenga 28 días de ventas, su previsión sale de esta regla. Cuando los tenga, el modelo lo prevé solo.</p><div class="grid2">
        ${F('arranque_ref', 'Copiar de un plato parecido', sel('arranque_ref', p?.arranque_ref || '', [['', 'Ninguno']].concat(otros.map(x => [x.id, x.nombre]))))}
        ${F('arranque_factor', 'Factor', inp('arranque_factor', nf(p?.arranque_factor ?? 1)), '0,7 = el 70 % de lo que vende el plato de referencia.')}
        ${F('arranque_fijo', 'O una cifra fija (raciones al día)', inp('arranque_fijo', p?.arranque_fijo ? nf(p.arranque_fijo) : ''), 'Se usa si no eliges plato de referencia. Si no hay ninguna de las dos: media de lo vendido.')}</div></div>`,
    pie: `${p ? '<button class="btn danger" data-borrar>Eliminar</button>' : '<span></span>'}<button class="btn p" data-guardar>${p ? 'Guardar' : 'Crear plato'}</button>`
  });
  dr.querySelector('[data-guardar]').onclick = () => {
    limpiarErrores(dr);
    const v = valores(dr);
    const d = { codigo: v.codigo.trim(), nombre: v.nombre.trim(), categoria: v.categoria, pvp: numES(v.pvp), fecha_alta: v.fecha_alta || null,
      arranque_ref: v.arranque_ref || null, arranque_factor: numES(v.arranque_factor), arranque_fijo: numES(v.arranque_fijo) ?? 0 };
    if (!d.codigo) marcarError(dr, 'codigo', 'Escribe el código del plato.');
    if (!d.nombre) marcarError(dr, 'nombre', 'Escribe el nombre del plato.');
    if (Number.isNaN(d.pvp) || d.pvp < 0) marcarError(dr, 'pvp', 'Escribe un precio válido, por ejemplo 12,90.');
    if (d.arranque_factor == null || Number.isNaN(d.arranque_factor) || d.arranque_factor <= 0) marcarError(dr, 'arranque_factor', 'Escribe un factor mayor que 0, por ejemplo 0,7.');
    if (Number.isNaN(d.arranque_fijo) || d.arranque_fijo < 0) marcarError(dr, 'arranque_fijo', 'Escribe un número de raciones válido.');
    if (dr.querySelector('.fld.bad')) return enfocarPrimerError(dr);
    guardar(dr, 'platos', p?.id, d, recargar, 'Plato');
  };
  const b = dr.querySelector('[data-borrar]');
  if (b) b.onclick = async () => {
    if (!await confirmar(`¿Eliminar ${p.nombre}?`, 'Se borrarán también sus previsiones. Los productos del TPV asignados a este plato quedarán sin asignar. No se puede deshacer.')) return;
    await db.borrar('platos', p.id); cerrarFicha(); aviso('Plato eliminado'); recargar();
  };
}
