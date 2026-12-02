// Master Data · Ajustes del grupo
import * as db from './db.js';
import { esc, page, bloque, F, inp, aviso, limpiarErrores, marcarError, enfocarPrimerError, quitarErrorAlEscribir, valores, numES } from './ui.js';
import { migas } from './app.js';

const entero = (v, min, max) => { const x = numES(v); return x != null && Number.isInteger(x) && x >= min && x <= max ? x : null; };
const hora = v => /^\d{2}:\d{2}$/.test(v || '');

export async function ajustes(main, recargar) {
  const g = await db.miGrupo(true), fr = g.franjas || [];
  main.innerHTML = migas('maestros', 'Ajustes') +
    page('Ajustes', 'Parámetros generales del cálculo para todo el grupo.', '<button class="btn p" data-guardar>Guardar ajustes</button>') +
    `<form id="f-aj" novalidate style="display:flex;flex-direction:column;gap:26px">` +
    bloque('General', 'Nombre del grupo y periodo de cálculo.', `<div class="grid3">
      ${F('nombre', 'Nombre del grupo', inp('nombre', g.nombre, { texto: 1 }))}
      ${F('horizonte', 'Horizonte (días)', inp('horizonte', g.horizonte), 'Días que se prevén hacia delante (de 3 a 14). El forecast calcula 4 días más para el plan de producción.')}
      ${F('semanas', 'Semanas de histórico', inp('semanas', g.semanas), 'Semanas de ventas con las que se entrena el modelo (de 4 a 26).')}</div>`) +
    bloque('Franjas horarias', 'Para repartir la previsión del día. El peso de cada franja sale de la hora de cada ticket del TPV.',
      `<div style="display:flex;flex-direction:column;gap:16px">${fr.map((f, i) => `<div class="grid3">
        ${F('fr' + i + '_nombre', 'Franja ' + (i + 1), inp('fr' + i + '_nombre', f.nombre, { texto: 1 }))}
        ${F('fr' + i + '_desde', 'Desde', inp('fr' + i + '_desde', f.desde, { type: 'time' }))}
        ${F('fr' + i + '_hasta', 'Hasta', inp('fr' + i + '_hasta', f.hasta, { type: 'time' }))}</div>`).join('')}</div>`) +
    bloque('Conservación de datos', 'Cuánto detalle se guarda. La ficha de cada modelo, el historial de ejecuciones y el seguimiento (previsto frente a real) se guardan siempre.',
      `<div class="grid3">
      ${F('conservar_modelos', 'Modelos anteriores con detalle', inp('conservar_modelos', g.conservar_modelos), 'Validación día a día de los N modelos anteriores al activo (de 0 a 50).')}
      ${F('conservar_dias_forecast', 'Días de forecasts sin plan', inp('conservar_dias_forecast', g.conservar_dias_forecast), 'Forecasts que no pasaron al plan (de 7 a 365).')}
      ${F('conservar_dias_plan', 'Días de forecasts del plan', inp('conservar_dias_plan', g.conservar_dias_plan), 'Forecasts que se usaron en el plan (de 46 a 730).')}</div>`) +
    `</form>`;
  const f = main.querySelector('#f-aj');
  quitarErrorAlEscribir(f);
  const btn = main.querySelector('[data-guardar]');
  f.onsubmit = e => { e.preventDefault(); btn.click(); };
  btn.onclick = async () => {
    limpiarErrores(f);
    const v = valores(f), d = {
      nombre: v.nombre.trim(), horizonte: entero(v.horizonte, 3, 14), semanas: entero(v.semanas, 4, 26),
      conservar_modelos: entero(v.conservar_modelos, 0, 50), conservar_dias_forecast: entero(v.conservar_dias_forecast, 7, 365),
      conservar_dias_plan: entero(v.conservar_dias_plan, 46, 730),
      franjas: fr.map((_, i) => ({ nombre: v['fr' + i + '_nombre'].trim(), desde: v['fr' + i + '_desde'], hasta: v['fr' + i + '_hasta'] }))
    };
    if (!d.nombre) marcarError(f, 'nombre', 'Escribe el nombre del grupo.');
    const rangos = { horizonte: [3, 14], semanas: [4, 26], conservar_modelos: [0, 50], conservar_dias_forecast: [7, 365], conservar_dias_plan: [46, 730] };
    for (const [k, [a, b]] of Object.entries(rangos)) if (d[k] == null) marcarError(f, k, `Escribe un número entero entre ${a} y ${b}.`);
    d.franjas.forEach((x, i) => {
      if (!x.nombre) marcarError(f, 'fr' + i + '_nombre', 'Escribe el nombre de la franja.');
      if (!hora(x.desde)) marcarError(f, 'fr' + i + '_desde', 'Hora no válida.');
      if (!hora(x.hasta)) marcarError(f, 'fr' + i + '_hasta', 'Hora no válida.');
      else if (hora(x.desde) && x.hasta <= x.desde) marcarError(f, 'fr' + i + '_hasta', 'Tiene que ser posterior a «Desde».');
    });
    if (f.querySelector('.fld.bad')) return enfocarPrimerError(f);
    btn.disabled = true;
    try {
      const g2 = await db.actualizarGrupo(d);
      document.getElementById('grupo').textContent = g2.nombre;
      aviso('Ajustes guardados'); recargar();
    } catch (e) { btn.disabled = false; marcarError(f, 'nombre', e.message); enfocarPrimerError(f); }
  };
}
