"""Lectura de Supabase y preparación de los datos para el modelo (V18 · ML › 1 Datos y 2 Preparación)."""
import numpy as np
import pandas as pd

MIN_HIST = 28            # días de histórico que necesita una serie (restaurante × plato) para tener modelo propio
DIAS_VALIDACION = 14     # últimos días que el modelo no ve al entrenar
EXTRA_RECIENTES = 42     # días extra hacia atrás para calcular las ventas recientes (hasta 42 días)

FORMATOS = ['Calle', 'Oficinas', 'Centro comercial', 'Solo delivery']
CATEGORIAS = ['Entrante', 'Principal', 'Postre', 'Bebida']
# Input del calendario → nombre de la variable en el modelo
INPUTS = {'inversion': 'inversion', 'temperatura': 'temp', 'lluvia': 'lluvia', 'festivo': 'festivo'}
RECIENTES = ['venta_hace_14', 'venta_hace_21', 'media_2sem', 'media_4sem']
BASE = ['dia_semana', 'local_cod', 'formato_cod', 'plato_cod', 'categoria_cod']


def _fechas(df, *cols):
    for c in cols:
        if c in df:
            df[c] = pd.to_datetime(df[c])
    return df


def _vacio(df, columnas):
    return df if len(df.columns) else pd.DataFrame(columns=columnas)


def cargar(sb, grupo, hoy, hasta_dia=None):
    """Lee de Supabase lo que necesita el modelo para un grupo. hoy: datetime.date."""
    g = grupo['id']
    hoy = pd.Timestamp(hoy)
    desde = hoy - pd.Timedelta(days=int(grupo['semanas']) * 7 + EXTRA_RECIENTES)
    hasta = hoy + pd.Timedelta(days=hasta_dia or int(grupo['horizonte']) + 4)
    f = [('grupo_id', 'eq', g)]
    d = {
        'locales': _vacio(sb.leer('locales', 'id,codigo,nombre,formato', f, 'codigo'), ['id', 'codigo', 'nombre', 'formato']),
        'platos': _fechas(_vacio(sb.leer('platos', 'id,codigo,nombre,categoria,fecha_alta,arranque_ref,arranque_factor,arranque_fijo', f, 'codigo'),
                                 ['id', 'codigo', 'nombre', 'categoria', 'fecha_alta', 'arranque_ref', 'arranque_factor', 'arranque_fijo']), 'fecha_alta'),
        'config': _vacio(sb.leer('config_inputs', 'input,activado', f), ['input', 'activado']),
        'inputs': _fechas(_vacio(sb.leer('inputs_dia', 'fecha,inversion,temperatura,lluvia,festivo,excepcion,motivo',
                                         f + [('fecha', 'gte', desde.date()), ('fecha', 'lte', hasta.date())], 'fecha'),
                                 ['fecha', 'inversion', 'temperatura', 'lluvia', 'festivo', 'excepcion', 'motivo']), 'fecha'),
        'ventas': _fechas(_vacio(sb.leer('ventas_plato_dia', 'local_id,plato_id,fecha,raciones',
                                         f + [('fecha', 'gte', desde.date()), ('fecha', 'lt', hoy.date())], 'local_id,plato_id,fecha'),
                                 ['local_id', 'plato_id', 'fecha', 'raciones']), 'fecha'),
    }
    for c in ['inversion', 'temperatura', 'lluvia', 'festivo', 'excepcion']:
        d['inputs'][c] = pd.to_numeric(d['inputs'][c], errors='coerce')
    d['ventas']['raciones'] = pd.to_numeric(d['ventas']['raciones'], errors='coerce').fillna(0)
    for c in ['arranque_factor', 'arranque_fijo']:
        d['platos'][c] = pd.to_numeric(d['platos'][c], errors='coerce').fillna(1 if c == 'arranque_factor' else 0)
    return d


def inputs_activos(d):
    """Inputs que se usan en el modelo (V18 · Variables de contexto: activado / desactivado)."""
    c = d['config']
    act = set(c.loc[c['activado'].astype(str).str.lower().isin(['true', 't', '1']), 'input']) if len(c) else set(INPUTS)
    return [k for k in INPUTS if k in act]


def variables(d, recientes=False):
    return BASE + [INPUTS[k] for k in inputs_activos(d)] + (RECIENTES if recientes else [])


def _codificar(df, d):
    cats = {'local': list(d['locales']['id']), 'formato': FORMATOS, 'plato': list(d['platos']['id']), 'categoria': CATEGORIAS}
    for c, vals in cats.items():
        df[c + '_cod'] = pd.Categorical(df[c if c not in ('local', 'plato') else c + '_id'], categories=vals).codes
    return df


def _con_inputs(df, d):
    i = d['inputs'].rename(columns={'temperatura': 'temp'})[['fecha', 'inversion', 'temp', 'lluvia', 'festivo', 'excepcion']]
    df = df.merge(i, on='fecha', how='left')
    df['excepcion'] = df['excepcion'].fillna(0).astype(int)   # un día sin inputs cargados cuenta como normal
    df['dia_semana'] = df['fecha'].dt.dayofweek               # 0 = lunes … 6 = domingo
    loc = d['locales'][['id', 'formato']].rename(columns={'id': 'local_id'})
    pla = d['platos'][['id', 'categoria']].rename(columns={'id': 'plato_id'})
    return _codificar(df.merge(loc, on='local_id', how='left').merge(pla, on='plato_id', how='left'), d)


def ventas_recientes(filas, historico):
    """Venta del mismo día de la semana hace 14 y 21 días, y media de las 2 y 4 semanas que acaban hace 14 días.
    Solo con días normales (sin excepción). Igual que en el cuaderno v5."""
    limpio = historico[historico['excepcion'] == 0]
    if limpio.empty:
        for c in RECIENTES:
            filas[c] = np.nan
        return filas
    tabla = limpio.pivot_table(index='fecha', columns=['local_id', 'plato_id'], values='ventas')
    tabla = tabla.reindex(pd.date_range(tabla.index.min(), max(filas['fecha'].max(), tabla.index.max()), name='fecha'))
    calc = {'venta_hace_14': tabla.shift(14), 'venta_hace_21': tabla.shift(21),
            'media_2sem': tabla.rolling(14, min_periods=7).mean().shift(14),
            'media_4sem': tabla.rolling(28, min_periods=14).mean().shift(14)}
    filas = filas.drop(columns=[c for c in RECIENTES if c in filas])
    for nombre, t in calc.items():
        t = t.copy()
        t.columns = [f'{l}|{p}' for l, p in t.columns]
        largo = t.reset_index().melt(id_vars='fecha', var_name='serie', value_name=nombre)
        largo[['local_id', 'plato_id']] = largo['serie'].str.split('|', expand=True)
        filas = filas.merge(largo.drop(columns='serie'), on=['fecha', 'local_id', 'plato_id'], how='left')
    return filas


def tabla_historico(d, hoy, semanas):
    """Una fila por restaurante × plato × día con venta. Solo los días en que el restaurante tiene ventas cargadas
    (un día sin ninguna venta en un restaurante se trata como día sin datos). Marca qué filas sirven para aprender."""
    hoy = pd.Timestamp(hoy)
    v = d['ventas']
    if v.empty or d['locales'].empty or d['platos'].empty:
        return pd.DataFrame()
    inicio = hoy - pd.Timedelta(days=semanas * 7)
    dias_local = v.groupby(['local_id', 'fecha'])['raciones'].sum()
    dias_local = dias_local[dias_local > 0].reset_index()[['local_id', 'fecha']]
    grid = dias_local.merge(d['platos'][['id', 'fecha_alta']].rename(columns={'id': 'plato_id'}), how='cross')
    grid = grid[grid['fecha_alta'].isna() | (grid['fecha'] >= grid['fecha_alta'])].drop(columns='fecha_alta')
    grid = grid.merge(v.rename(columns={'raciones': 'ventas'}), on=['local_id', 'plato_id', 'fecha'], how='left')
    grid['ventas'] = grid['ventas'].fillna(0)
    df = _con_inputs(grid, d)
    df['en_ventana'] = df['fecha'] >= inicio
    ven = df[df['en_ventana']]
    dias_serie = ven.groupby(['local_id', 'plato_id'])['fecha'].nunique()
    dias_loc = ven.groupby('local_id')['fecha'].nunique()
    df['dias_serie'] = df.set_index(['local_id', 'plato_id']).index.map(dias_serie).fillna(0).astype(int)
    df['dias_local'] = df['local_id'].map(dias_loc).fillna(0).astype(int)
    df['serie_ok'] = (df['dias_serie'] >= MIN_HIST) & (df['dias_local'] >= MIN_HIST)
    df['valido'] = df['en_ventana'] & (df['excepcion'] == 0) & df['serie_ok']
    return ventas_recientes(df, df).sort_values(['fecha', 'local_id', 'plato_id']).reset_index(drop=True)


def tabla_futuro(d, hist, hoy, dias):
    """Filas restaurante × plato × día futuro, con los inputs que haya cargados (vacío = no se considera)."""
    fechas = pd.date_range(pd.Timestamp(hoy), periods=dias)
    locs = d['locales'][['id']].rename(columns={'id': 'local_id'})
    pla = d['platos'][['id']].rename(columns={'id': 'plato_id'})
    df = pd.DataFrame({'fecha': fechas}).merge(locs, how='cross').merge(pla, how='cross')
    df = _con_inputs(df, d)
    return ventas_recientes(df, hist) if len(hist) else df.assign(**{c: np.nan for c in RECIENTES})
