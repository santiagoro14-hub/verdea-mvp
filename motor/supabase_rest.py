"""Conexión con Supabase por su API REST, con la clave secreta (solo en GitHub, nunca en la web)."""
import datetime as dt
import math
import os
import uuid

import numpy as np
import pandas as pd
import requests

LOTE_LECTURA = 1000   # Supabase devuelve como máximo 1000 filas por petición
LOTE_ESCRITURA = 500


def _valor(v):
    """Convierte un valor de Python, numpy o pandas en algo que se pueda mandar como JSON."""
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if math.isnan(v) else float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, (pd.Timestamp, dt.datetime)):
        return v.isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, dict):
        return {str(k): _valor(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_valor(x) for x in v]
    if v is pd.NaT:
        return None
    return v


def _filas(filas):
    if isinstance(filas, pd.DataFrame):
        filas = filas.to_dict('records')
    return [{k: _valor(v) for k, v in f.items()} for f in filas]


def _txt(v):
    v = _valor(v)
    return 'null' if v is None else str(v)


def _url_proyecto(url):
    """Acepta la URL con o sin https://, con /rest/v1 al final o solo el identificador del proyecto."""
    u = url.strip().rstrip('/')
    if u.endswith('/rest/v1'):
        u = u[:-len('/rest/v1')]
    if '://' not in u:
        u = 'https://' + (u if '.' in u else u + '.supabase.co')
    return u


class Supabase:
    def __init__(self, url=None, clave=None):
        url = url or os.environ.get('SUPABASE_URL', '')
        clave = clave or os.environ.get('SUPABASE_SECRET_KEY', '')
        if not url or not clave:
            raise SystemExit('Faltan SUPABASE_URL y SUPABASE_SECRET_KEY (secretos del repositorio en GitHub).')
        if url.strip().startswith(('sb_', 'eyJ')):
            raise SystemExit('El secreto SUPABASE_URL tiene una clave en lugar de la dirección del proyecto. '
                             'Pon ahí la Project URL (https://xxxx.supabase.co), de Supabase › Project Settings › Data API.')
        if clave.strip().startswith('sb_publishable_'):
            raise SystemExit('El secreto SUPABASE_SECRET_KEY tiene la clave publicable (sb_publishable_…). '
                             'Hace falta la secreta (sb_secret_…), de Supabase › Project Settings › API Keys › Secret keys.')
        if clave.strip().startswith('http'):
            raise SystemExit('El secreto SUPABASE_SECRET_KEY tiene una dirección en lugar de la clave secreta (sb_secret_…).')
        clave = clave.strip()
        self.base = _url_proyecto(url) + '/rest/v1/'
        self.h = {'apikey': clave, 'Content-Type': 'application/json'}
        if not clave.startswith('sb_'):          # clave antigua (service_role): también va en Authorization
            self.h['Authorization'] = f'Bearer {clave}'
        self.s = requests.Session()

    @staticmethod
    def _params(filtros):
        p = {}
        for col, op, val in filtros or []:
            v = 'in.(' + ','.join(_txt(x) for x in val) + ')' if op == 'in' else f'{op}.{_txt(val)}'
            p.setdefault(col, []).append(v)
        return p

    def _ok(self, r, tabla):
        if r.status_code >= 300:
            raise RuntimeError(f'Supabase respondió {r.status_code} en «{tabla}»: {r.text[:600]}')

    def leer(self, tabla, columnas='*', filtros=None, orden=None):
        """Lee todas las filas (página a página). filtros: [(columna, 'eq'|'gte'|'lte'|'lt'|'in', valor)]."""
        filas, desde = [], 0
        while True:
            params = {'select': columnas, **self._params(filtros), 'limit': LOTE_LECTURA, 'offset': desde}
            if orden:
                params['order'] = orden
            r = self.s.get(self.base + tabla, headers=self.h, params=params, timeout=120)
            self._ok(r, tabla)
            lote = r.json()
            filas += lote
            if len(lote) < LOTE_LECTURA:
                break
            desde += LOTE_LECTURA
        return pd.DataFrame(filas)

    def insertar(self, tabla, filas):
        filas = _filas(filas)
        for i in range(0, len(filas), LOTE_ESCRITURA):
            r = self.s.post(self.base + tabla, headers={**self.h, 'Prefer': 'return=minimal'},
                            json=filas[i:i + LOTE_ESCRITURA], timeout=120)
            self._ok(r, tabla)

    def actualizar(self, tabla, valores, filtros):
        r = self.s.patch(self.base + tabla, headers={**self.h, 'Prefer': 'return=minimal'},
                         params=self._params(filtros), json=_filas([valores])[0], timeout=120)
        self._ok(r, tabla)

    def borrar(self, tabla, filtros):
        r = self.s.delete(self.base + tabla, headers=self.h, params=self._params(filtros), timeout=120)
        self._ok(r, tabla)
