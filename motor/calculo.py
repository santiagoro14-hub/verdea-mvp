"""Entrenar, validar, activar y prever, con la lógica del V18 (ML › pasos 3 a 9) y los modelos del cuaderno v5."""
import time
import uuid

import numpy as np
import pandas as pd

from . import datos as D
from . import version_motor
from .modelos import CANDIDATOS, POR_NOMBRE, MediaMismoDia, sesgo, wape

QUINCENAS = 4
MEJORA_MINIMA = 0.005   # V18: se activa si se equivoca como mucho 0,5 puntos más que el activo


def log(msg):
    print(msg, flush=True)


def _historial(sb, g, hoy, tipo, origen, modelo_id, desviacion):
    sb.insertar('historial_ml', [{'grupo_id': g['id'], 'fecha': hoy, 'tipo': tipo, 'origen': origen,
                                  'modelo_id': modelo_id, 'desviacion': desviacion}])


def _modelo_activo(sb, g):
    m = sb.leer('modelos', '*', [('grupo_id', 'eq', g['id']), ('estado', 'eq', 'activo')])
    return None if m.empty else m.iloc[0].to_dict()


# ---------- Entrenar (pasos 3, 4 y 5) ----------
def _backtest(hist, var):
    """Cuaderno v5 · 5b: cada tipo de modelo prevé las 4 últimas quincenas aprendiendo solo con lo anterior."""
    val = hist[hist['valido']]
    fin_total = val['fecha'].max() + pd.Timedelta(days=1)
    res = {c.nombre: {'abs': 0.0, 'dif': 0.0, 'real': 0.0, 'seg': [], 'quincenas': {}} for c in CANDIDATOS}
    for k in range(QUINCENAS, 0, -1):
        fin = fin_total - pd.Timedelta(days=D.DIAS_VALIDACION * (k - 1))
        ini = fin - pd.Timedelta(days=D.DIAS_VALIDACION)
        ent, pru = val[val['fecha'] < ini], val[(val['fecha'] >= ini) & (val['fecha'] < fin)]
        if ent['fecha'].nunique() < 14 or pru.empty or pru['ventas'].sum() <= 0:
            continue
        etiqueta = f"{ini:%d/%m}–{fin - pd.Timedelta(days=1):%d/%m}"
        for c in CANDIDATOS:
            t0 = time.time()
            try:
                p = c(var).ajustar(ent).prever(pru)
            except Exception as e:   # un modelo que falla no para el resto
                log(f'   {c.nombre} no ha podido ajustarse en {etiqueta}: {e}')
                continue
            r = res[c.nombre]
            r['abs'] += float(np.abs(p - pru['ventas']).sum()); r['dif'] += float((p - pru['ventas']).sum())
            r['real'] += float(pru['ventas'].sum()); r['seg'].append(time.time() - t0)
            r['quincenas'][etiqueta] = wape(p, pru['ventas'])
    tabla = [{'modelo': n, 'wape': r['abs'] / r['real'], 'sesgo': r['dif'] / r['real'],
              'segundos': float(np.mean(r['seg'])), 'quincenas': r['quincenas']} for n, r in res.items() if r['real'] > 0]
    return sorted(tabla, key=lambda x: x['wape'])


def _importancia(modelo, pru, var, repeticiones=5):
    """Cuánto empeora el modelo si se «desordena» cada variable (peso de cada input)."""
    rng = np.random.default_rng(7)
    base = np.abs(modelo.prever(pru) - pru['ventas']).mean()
    peso = {}
    for c in var:
        e = []
        for _ in range(repeticiones):
            x = pru.copy()
            x[c] = rng.permutation(x[c].to_numpy())
            e.append(np.abs(modelo.prever(x) - x['ventas']).mean() - base)
        peso[c] = max(0.0, float(np.mean(e)))
    t = sum(peso.values()) or 1.0
    return {k: v / t for k, v in peso.items()}


def _reparto(sb, g, d, hist, hoy):
    """Peso de cada franja horaria por restaurante, laborables y fin de semana (sale de la hora de cada ticket)."""
    desde = (pd.Timestamp(hoy) - pd.Timedelta(days=int(g['semanas']) * 7)).date()
    t = sb.leer('ventas_tpv', 'local_id,fecha,hora,codigo,cantidad', [('grupo_id', 'eq', g['id']), ('fecha', 'gte', desde)], 'id')
    e = sb.leer('equivalencias_tpv', 'codigo,plato_id,factor', [('grupo_id', 'eq', g['id'])])
    if t.empty or e.empty or t['hora'].isna().all():
        return None
    t = t.merge(e[e['plato_id'].notna()], on='codigo')
    t['fecha'] = pd.to_datetime(t['fecha'])
    exc = set(hist.loc[hist['excepcion'] == 1, 'fecha'])
    t = t[t['hora'].notna() & ~t['fecha'].isin(exc)]
    t['q'] = pd.to_numeric(t['cantidad']) * pd.to_numeric(t['factor'])
    t['finde'] = t['fecha'].dt.dayofweek >= 5
    t['hora'] = t['hora'].astype(str).str[:5]
    out = {}
    for loc, x in t.groupby('local_id'):
        out[loc] = {}
        for k, finde in (('lab', False), ('fin', True)):
            y = x[x['finde'] == finde]
            s = [float(y.loc[(y['hora'] >= f['desde']) & (y['hora'] < f['hasta']), 'q'].sum()) for f in g['franjas']]
            tot = sum(s) or 1.0
            out[loc][k] = [v / tot for v in s]
    return out


def _resumen_validacion(t):
    """Resumen que se guarda siempre con el modelo: real, previsto, desviación y sesgo por restaurante,
    por plato y por día (los 14 días de validación). Ocupa muy poco y no se borra nunca."""
    def agrupar(claves):
        out = {}
        for k, x in t.groupby(claves):
            k = k[0] if isinstance(k, tuple) else k
            out[str(k)] = {'real': round(float(x['ventas'].sum()), 1), 'previsto': round(float(x['modelo'].sum()), 1),
                           'desviacion': wape(x['modelo'], x['ventas']), 'sesgo': sesgo(x['modelo'], x['ventas'])}
        return out
    return {'por_local': agrupar(t['local_id']), 'por_plato': agrupar(t['plato_id']),
            'por_dia': agrupar(t['fecha'].dt.strftime('%Y-%m-%d'))}


def entrenar(sb, g, hoy, origen):
    log(f'— {g["nombre"]} · entrenamiento ({origen.lower()}) · día de trabajo {hoy:%d/%m/%Y}')
    d = D.cargar(sb, g, hoy)
    hist = D.tabla_historico(d, hoy, int(g['semanas']))
    if hist.empty or not hist['valido'].any():
        log('   Todavía no hay ventas suficientes: hace falta al menos un restaurante con '
            f'{D.MIN_HIST} días de ventas en las últimas {g["semanas"]} semanas. No se entrena.')
        return None
    var = D.variables(d, recientes=True)

    # Comparar los 6 tipos de modelo y quedarse con el que menos se equivoca
    comp = _backtest(hist, var)
    if not comp:
        log('   No hay días suficientes para comparar modelos. No se entrena.')
        return None
    tipo = comp[0]['modelo']
    log(f'   Backtest de {QUINCENAS} quincenas. Gana «{tipo}» con un {comp[0]["wape"]:.1%} de desviación.')

    # 4 · Validación: aprende sin los últimos 14 días y los prevé
    corte = pd.Timestamp(hoy) - pd.Timedelta(days=D.DIAS_VALIDACION)
    val = hist[hist['valido']]
    ent, pru = val[val['fecha'] < corte], val[val['fecha'] >= corte]
    clase = POR_NOMBRE[tipo]
    m0 = clase(var).ajustar(ent)
    ven = hist[hist['en_ventana'] & hist['serie_ok']].copy()
    ven['modelo'] = m0.prever(ven)
    media = ent.groupby(['local_id', 'plato_id', 'dia_semana'])['ventas'].mean()
    ven['media'] = ven.set_index(['local_id', 'plato_id', 'dia_semana']).index.map(media).to_numpy(dtype=float)
    t = ven[ven['valido'] & (ven['fecha'] >= corte)]
    desv, desv_media, ses = wape(t['modelo'], t['ventas']), wape(t['media'].fillna(0), t['ventas']), sesgo(t['modelo'], t['ventas'])
    imp = _importancia(m0, pru, [c for c in var if c in pru]) if len(pru) else {}

    previos = sb.leer('modelos', 'codigo', [('grupo_id', 'eq', g['id'])])
    mid = str(uuid.uuid4())
    codigo = f'M-{len(previos) + 1:04d}'
    nuevo = {'id': mid, 'grupo_id': g['id'], 'codigo': codigo, 'fecha': hoy, 'origen': origen, 'tipo': tipo, 'estado': 'nuevo',
             'desviacion': desv, 'desviacion_media': desv_media, 'sesgo': ses, 'dias': int(g['semanas']) * 7,
             'excluidos': int(hist.loc[hist['en_ventana'] & (hist['excepcion'] == 1), 'fecha'].nunique()),
             'series': int(hist.loc[hist['valido'], ['local_id', 'plato_id']].drop_duplicates().shape[0]),
             'filas': int(hist['valido'].sum()), 'inputs_activos': D.inputs_activos(d), 'importancia': imp,
             'comparacion': comp, 'reparto': _reparto(sb, g, d, hist, hoy),
             'version_motor': version_motor(), 'resumen_validacion': _resumen_validacion(t)}
    # Solo queda un modelo nuevo pendiente: el anterior sin activar se descarta
    sb.actualizar('modelos', {'estado': 'descartado'}, [('grupo_id', 'eq', g['id']), ('estado', 'eq', 'nuevo')])
    sb.insertar('modelos', [nuevo])
    ven['valido'] = ven['valido'].astype(bool)
    sb.insertar('validacion', ven.assign(modelo_id=mid, grupo_id=g['id'], fecha=ven['fecha'].dt.date)[
        ['modelo_id', 'grupo_id', 'local_id', 'plato_id', 'fecha', 'ventas', 'modelo', 'media', 'valido']].rename(columns={'ventas': 'real'}))
    _historial(sb, g, hoy, 'Entrenamiento', origen, mid, desv)
    log(f'   Modelo {codigo} ({nuevo["version_motor"]}): desviación {desv:.1%} (media histórica {desv_media:.1%}), sesgo {ses:+.1%}, '
        f'{nuevo["series"]} series, {nuevo["filas"]} filas.')

    # 5 · Activar: si no hay ninguno activo; en automático, si mejora (o casi) al activo y la activación automática está puesta
    act = _modelo_activo(sb, g)
    mejora = act is None or act.get('desviacion') is None or desv <= float(act['desviacion']) + MEJORA_MINIMA
    if act is None or (origen == 'Automático' and g['activacion'] == 'si_mejora' and mejora):
        activar(sb, g, hoy, origen, mid)
    else:
        log(f'   Queda pendiente de activar (el activo {act["codigo"]} se desvía un {float(act["desviacion"]):.1%}).')
    return mid


def activar(sb, g, hoy, origen, modelo_id=None):
    if modelo_id is None:
        n = sb.leer('modelos', 'id,codigo', [('grupo_id', 'eq', g['id']), ('estado', 'eq', 'nuevo')], 'creado_en.desc')
        if n.empty:
            log(f'— {g["nombre"]}: no hay ningún modelo nuevo pendiente de activar.')
            return None
        modelo_id = n.iloc[0]['id']
    sb.actualizar('modelos', {'estado': 'anterior'}, [('grupo_id', 'eq', g['id']), ('estado', 'eq', 'activo')])
    sb.actualizar('modelos', {'estado': 'activo'}, [('id', 'eq', modelo_id)])
    m = sb.leer('modelos', 'codigo,desviacion', [('id', 'eq', modelo_id)]).iloc[0]
    _historial(sb, g, hoy, 'Activación', origen, modelo_id, m['desviacion'])
    log(f'   Modelo {m["codigo"]} activado.')
    return modelo_id


# ---------- Prever (pasos 6, 7 y 8) ----------
def _media_mismo_dia(hist, loc, pla, dia):
    """V18: media del mismo día de la semana en las últimas semanas (hasta 6 días válidos)."""
    h = hist[(hist['local_id'] == loc) & (hist['plato_id'] == pla) & (hist['excepcion'] == 0) & (hist['dia_semana'] == dia)]
    return float(h.sort_values('fecha').tail(6)['ventas'].mean()) if len(h) else 0.0


def prever(sb, g, hoy, origen):
    act = _modelo_activo(sb, g)
    if act is None:
        log(f'— {g["nombre"]}: no hay modelo activo; primero se entrena.')
        if entrenar(sb, g, hoy, 'Automático') is None:
            return None
        act = _modelo_activo(sb, g)
    log(f'— {g["nombre"]} · forecast ({origen.lower()}) con el modelo {act["codigo"]} · {act["tipo"]}')
    n = int(g['horizonte']) + 4      # V18: horizonte + 4 días (lo necesita el plan de producción)
    d = D.cargar(sb, g, hoy, hasta_dia=n)
    hist = D.tabla_historico(d, hoy, int(g['semanas']))
    if hist.empty:
        log('   No hay ventas cargadas. No se prevé.')
        return None

    # El modelo activo se vuelve a ajustar con los datos hasta el día en que se entrenó (mismo tipo y mismos inputs)
    var = D.variables(d, recientes=True)
    var = [c for c in var if c in D.BASE or c in D.RECIENTES or c in [D.INPUTS[k] for k in (act.get('inputs_activos') or [])]]
    ent = hist[hist['valido'] & (hist['fecha'] < pd.Timestamp(act['fecha']))]
    modelo = POR_NOMBRE[act['tipo']](var).ajustar(ent)
    res = ent.assign(e2=(modelo.prever(ent) - ent['ventas']) ** 2)
    sigma = np.sqrt(res.groupby(['local_id', 'plato_id'])['e2'].mean())   # V18: error típico de cada serie

    fut = D.tabla_futuro(d, hist, hoy, n)
    series_ok = set(map(tuple, hist.loc[hist['serie_ok'], ['local_id', 'plato_id']].drop_duplicates().to_numpy()))
    locales_ok = set(hist.loc[hist['dias_local'] >= D.MIN_HIST, 'local_id'])
    fut = fut[fut['local_id'].isin(locales_ok)].copy()     # un restaurante sin histórico no tiene previsión
    if fut.empty:
        log(f'   Ningún restaurante tiene todavía {D.MIN_HIST} días de ventas. No se prevé.')
        return None
    fut['ok'] = [(l, p) in series_ok for l, p in zip(fut['local_id'], fut['plato_id'])]
    fut['raciones'] = np.nan
    fut['sigma'] = np.nan
    fut['metodo'] = 'modelo'
    con = fut['ok']
    fut.loc[con, 'raciones'] = np.round(modelo.prever(fut[con]))
    fut.loc[con, 'sigma'] = fut.loc[con].set_index(['local_id', 'plato_id']).index.map(sigma).to_numpy(dtype=float)

    # Platos sin histórico suficiente: regla de arranque (plato de referencia × factor, cifra fija o media)
    pla = d['platos'].set_index('id')
    for (loc, pid), x in fut[~con].groupby(['local_id', 'plato_id']):
        p = pla.loc[pid]
        ref = fut[(fut['local_id'] == loc) & (fut['plato_id'] == p['arranque_ref']) & fut['ok']] if pd.notna(p['arranque_ref']) else pd.DataFrame()
        if len(ref):
            r = ref.set_index('fecha')
            fut.loc[x.index, 'raciones'] = np.round(r.loc[x['fecha'], 'raciones'].to_numpy() * p['arranque_factor'])
            fut.loc[x.index, 'sigma'] = r.loc[x['fecha'], 'sigma'].to_numpy() * p['arranque_factor']
            fut.loc[x.index, 'metodo'] = 'arranque_ref'
        elif p['arranque_fijo'] > 0:
            fut.loc[x.index, ['raciones', 'sigma', 'metodo']] = [round(p['arranque_fijo']), p['arranque_fijo'] * 0.3, 'arranque_fijo']
        else:
            fut.loc[x.index, 'raciones'] = [round(_media_mismo_dia(hist, loc, pid, dia)) for dia in x['dia_semana']]
            fut.loc[x.index, ['sigma', 'metodo']] = [0.0, 'media']

    fid = str(uuid.uuid4())
    sb.insertar('forecasts', [{'id': fid, 'grupo_id': g['id'], 'fecha_inicio': hoy, 'modelo_id': act['id'], 'origen': origen,
                               'platos_arranque': int(fut.loc[~fut['ok'], 'plato_id'].nunique())}])
    fut['raciones'] = fut['raciones'].fillna(0).clip(lower=0).astype(int)
    sb.insertar('previsiones', fut.assign(forecast_id=fid, grupo_id=g['id'], fecha=fut['fecha'].dt.date)[
        ['forecast_id', 'grupo_id', 'local_id', 'plato_id', 'fecha', 'raciones', 'sigma', 'metodo']])
    _historial(sb, g, hoy, 'Forecast', origen, act['id'], act['desviacion'])
    hoy_t = fut[fut['fecha'] == pd.Timestamp(hoy)]['raciones'].sum()
    log(f'   Forecast guardado: {n} días desde el {hoy:%d/%m/%Y}, {len(fut)} filas, {int(hoy_t)} raciones previstas hoy.')
    seguimiento(sb, g, hoy)
    return fid


# ---------- 9 · Seguimiento ----------
def _factor_reservas(res, inputs_exc, g, loc, dia, desde):
    """V18: 1 + peso × (reservas ÷ habituales − 1), con tope de ±60 %, solo en los días con reservas que cuentan."""
    peso, dias = float(g['peso_reservas']), int(g['dias_reservas'])
    if peso <= 0 or dia < desde or dia >= desde + pd.Timedelta(days=dias):
        return 1.0
    r = res.get((loc, dia))
    if r is None:
        return 1.0
    habit, d0, n = [], dia, 0
    while d0 >= desde:
        d0 -= pd.Timedelta(days=7)
    for _ in range(8):
        if n >= 4:
            break
        if (loc, d0) in res and d0 not in inputs_exc:
            habit.append(res[(loc, d0)]); n += 1
        d0 -= pd.Timedelta(days=7)
    normal = np.mean(habit) if habit else 0
    return 1.0 if normal <= 0 else float(np.clip(1 + peso * (r / normal - 1), 0.6, 1.6))


def seguimiento(sb, g, hoy, dias=28):
    """Para cada día pasado aún sin seguimiento: forecast que estaba en el plan ese día frente a la venta real."""
    hoy = pd.Timestamp(hoy)
    desde = hoy - pd.Timedelta(days=dias)
    f = sb.leer('forecasts', 'id,fecha_inicio,en_plan_desde', [('grupo_id', 'eq', g['id']), ('en_plan_desde', 'gte', desde.date())], 'en_plan_desde')
    if f.empty:
        return
    f['en_plan_desde'] = pd.to_datetime(f['en_plan_desde'], utc=True).dt.tz_convert('Europe/Madrid').dt.tz_localize(None).dt.normalize()
    hecho = sb.leer('seguimiento', 'local_id,fecha', [('grupo_id', 'eq', g['id']), ('fecha', 'gte', desde.date())])
    hecho = set() if hecho.empty else set(zip(hecho['local_id'], pd.to_datetime(hecho['fecha'])))
    real = sb.leer('ventas_plato_dia', 'local_id,fecha,raciones', [('grupo_id', 'eq', g['id']), ('fecha', 'gte', desde.date()), ('fecha', 'lt', hoy.date())])
    if real.empty:
        return
    real['fecha'] = pd.to_datetime(real['fecha'])
    real = real.groupby(['local_id', 'fecha'])['raciones'].sum()
    res = sb.leer('reservas', 'local_id,fecha,comensales', [('grupo_id', 'eq', g['id']), ('fecha', 'gte', (desde - pd.Timedelta(days=70)).date())])
    res = {} if res.empty else {(l, pd.Timestamp(d)): float(c) for l, d, c in zip(res['local_id'], res['fecha'], res['comensales'])}
    exc = sb.leer('inputs_dia', 'fecha', [('grupo_id', 'eq', g['id']), ('excepcion', 'eq', 1)])
    exc = set() if exc.empty else set(pd.to_datetime(exc['fecha']))
    filas = []
    for (loc, dia), r in real.items():
        if (loc, dia) in hecho:
            continue
        en_plan = f[f['en_plan_desde'] <= dia]
        if en_plan.empty:
            continue
        fid = en_plan.iloc[-1]['id']
        p = sb.leer('previsiones', 'raciones', [('forecast_id', 'eq', fid), ('local_id', 'eq', loc), ('fecha', 'eq', dia.date())])
        if p.empty:
            continue
        prev = float(p['raciones'].sum()) * _factor_reservas(res, exc, g, loc, dia, dia)
        filas.append({'grupo_id': g['id'], 'local_id': loc, 'fecha': dia.date(), 'previsto': prev, 'real': float(r)})
    if filas:
        sb.insertar('seguimiento', filas)
        log(f'   Seguimiento: {len(filas)} días nuevos de previsto frente a real.')


# ---------- Conservación ordenada ----------
def limpiar(sb, g, hoy):
    """Borra detalle antiguo sin perder información.
    - Modelos: la ficha de cada modelo (desviación, sesgo, ranking de los 12, peso de los inputs, resumen de
      validación y versión del motor) se guarda siempre. Solo se borra la validación día a día de los modelos
      viejos: se conserva la del activo, la del nuevo pendiente y la de los N anteriores (Ajustes), dando prioridad a
      los que estuvieron activos sobre los que se descartaron sin llegar a activarse.
    - Forecasts: cada ejecución queda en el historial y lo previsto frente a lo real, en el seguimiento.
      Se borran los forecasts que no pasaron al plan pasados N días y los que sí pasaron, pasados M días.
      Nunca se borra el último forecast ni el que está en el plan."""
    hoy = pd.Timestamp(hoy)
    n_mod = int(g['conservar_modelos']) if g.get('conservar_modelos') is not None else 3
    d_fc = int(g.get('conservar_dias_forecast') or 30)
    d_plan = int(g.get('conservar_dias_plan') or 90)

    m = sb.leer('modelos', 'id,estado,creado_en', [('grupo_id', 'eq', g['id'])], 'creado_en.desc')
    if not m.empty:
        viejos = m[~m['estado'].isin(['activo', 'nuevo'])]
        # Primero los que estuvieron activos (más útiles para comparar), después los descartados; los más recientes antes
        viejos = viejos.assign(o=(viejos['estado'] != 'anterior').astype(int)).sort_values(['o', 'creado_en'], ascending=[True, False])
        # Los anteriores se limpian en orden: solo pueden quedar con detalle los más recientes de los que
        # pasan del límite (hasta 50, por si se baja mucho el número a conservar).
        borrar = list(viejos['id'].iloc[n_mod:n_mod + 50])
        if borrar:
            sb.borrar('validacion', [('modelo_id', 'in', borrar)])

    f = sb.leer('forecasts', 'id,fecha_inicio,en_plan_desde,creado_en', [('grupo_id', 'eq', g['id'])], 'creado_en.desc')
    if f.empty:
        return
    f['fecha_inicio'] = pd.to_datetime(f['fecha_inicio'])
    proteger = {f.iloc[0]['id']}                                              # el último forecast
    en_plan = f[f['en_plan_desde'].notna()]
    if len(en_plan):
        proteger.add(en_plan.sort_values('en_plan_desde').iloc[-1]['id'])   # el que está en el plan
    sin_plan_viejo = f['en_plan_desde'].isna() & (f['fecha_inicio'] < hoy - pd.Timedelta(days=d_fc))
    plan_viejo = f['en_plan_desde'].notna() & (f['fecha_inicio'] < hoy - pd.Timedelta(days=d_plan))
    borrar = [i for i in f.loc[sin_plan_viejo | plan_viejo, 'id'] if i not in proteger]
    for i in range(0, len(borrar), 50):
        sb.borrar('forecasts', [('id', 'in', borrar[i:i + 50])])   # sus previsiones se borran con él
    if borrar:
        log(f'   Conservación: borrados {len(borrar)} forecasts antiguos (siguen en el historial y en el seguimiento).')
