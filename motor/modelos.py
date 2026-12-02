"""Los 6 tipos de modelo del cuaderno v5 y 6 variantes con otros parámetros de cálculo.
Todos con la misma forma: ajustar(filas) y prever(filas). En el backtest compiten los 12
y el que menos se equivoca es el que se usa."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, PoissonRegressor

from .datos import INPUTS, RECIENTES

SEMILLA = 7
NUMERICAS = list(INPUTS.values())                  # inversion, temp, lluvia, festivo
REFERENCIA = {'inversion': 5, 'temp': 15}          # valores de referencia del V18 (inversión 5, 15 °C)


def _numericas(df, usar):
    """Inputs para los modelos lineales: respecto al valor de referencia; un input vacío no suma ni resta."""
    out = pd.DataFrame(index=df.index)
    for c in NUMERICAS:
        out[c] = (df[c].astype(float) - REFERENCIA.get(c, 0)).fillna(0) if c in usar else 0.0
    return out


class MediaMismoDia:
    nombre = '1. Media del mismo día'

    def __init__(self, variables):
        self.variables = variables

    def ajustar(self, ent):
        ult = ent[ent['fecha'] >= ent['fecha'].max() - pd.Timedelta(days=27)]
        self.m = ult.groupby(['local_id', 'plato_id', 'dia_semana'])['ventas'].mean()
        self.m2 = ent.groupby(['local_id', 'plato_id'])['ventas'].mean()
        return self

    def prever(self, df):
        p = df.set_index(['local_id', 'plato_id', 'dia_semana']).index.map(self.m).to_numpy(dtype=float)
        p2 = df.set_index(['local_id', 'plato_id']).index.map(self.m2).to_numpy(dtype=float)
        return np.nan_to_num(np.where(np.isnan(p), p2, p))


class LinealPorSerie:
    nombre = '2. Regresión lineal por plato y restaurante'

    def __init__(self, variables):
        self.usar = [c for c in NUMERICAS if c in variables]

    def _x(self, df):
        dow = pd.get_dummies(df['dia_semana'].astype(int), dtype=float).reindex(columns=range(7), fill_value=0)
        return pd.concat([dow, _numericas(df, self.usar)], axis=1).to_numpy()

    def ajustar(self, ent):
        self.coef = {k: LinearRegression().fit(self._x(g), g['ventas']) for k, g in ent.groupby(['local_id', 'plato_id']) if len(g) >= 7}
        self.resp = MediaMismoDia([]).ajustar(ent)
        return self

    def prever(self, df):
        out = self.resp.prever(df)
        for k, g in df.groupby(['local_id', 'plato_id']):
            if k in self.coef:
                out[df.index.get_indexer(g.index)] = self.coef[k].predict(self._x(g))
        return np.clip(out, 0, None)


class PoissonGLM:
    nombre = '3. Regresión de Poisson'

    def __init__(self, variables):
        self.usar = [c for c in NUMERICAS if c in variables]

    def _x(self, df):
        dia = df['dia_semana'].astype(int).astype(str)
        x = pd.get_dummies(pd.DataFrame({'local': df['local_id'].astype(str), 'plato': df['plato_id'].astype(str), 'dia': dia,
                                         'local_dia': df['local_id'].astype(str) + '_' + dia}, index=df.index), dtype=float)
        if not hasattr(self, 'cols'):
            self.cols = list(x.columns)
        return pd.concat([x.reindex(columns=self.cols, fill_value=0.0), _numericas(df, self.usar)], axis=1)

    def ajustar(self, ent):
        self.m = PoissonRegressor(alpha=1e-4, max_iter=1000).fit(self._x(ent), ent['ventas'])
        return self

    def prever(self, df):
        return self.m.predict(self._x(df))


class _Arboles:
    """Base de los modelos de árboles. params: parámetros de cálculo de cada variante."""
    recientes = False
    params = {}

    def __init__(self, variables):
        self.v = [c for c in variables if c not in RECIENTES] + ([c for c in RECIENTES if c in variables] if self.recientes else [])

    def prever(self, df):
        return np.clip(self.m.predict(df[self.v].astype(float)), 0, None)


class Bosque(_Arboles):
    nombre = '4. Random Forest'
    params = {'n_estimators': 300, 'min_samples_leaf': 5}

    def ajustar(self, ent):
        self.m = RandomForestRegressor(n_jobs=-1, random_state=SEMILLA, **self.params).fit(ent[self.v].astype(float), ent['ventas'])
        return self


class GradientBoosting(_Arboles):
    nombre = '5. Gradient boosting'
    params = {'max_iter': 300, 'learning_rate': 0.05}

    def ajustar(self, ent):
        self.m = HistGradientBoostingRegressor(loss='poisson', categorical_features=[c.endswith('_cod') for c in self.v],
                                               random_state=SEMILLA, **self.params).fit(ent[self.v].astype(float), ent['ventas'])
        return self


class GradientBoostingRecientes(GradientBoosting):
    nombre = '6. Gradient boosting + ventas recientes'
    recientes = True


# ---------- Variantes con otros parámetros de cálculo (compiten igual que los 6 del cuaderno) ----------
class GBLento(GradientBoosting):
    nombre = '7. Gradient boosting · lento (más árboles, aprende despacio)'
    params = {'max_iter': 600, 'learning_rate': 0.02}


class GBRapido(GradientBoosting):
    nombre = '8. Gradient boosting · rápido (menos árboles, aprende deprisa)'
    params = {'max_iter': 150, 'learning_rate': 0.1}


class GBSuave(GradientBoosting):
    nombre = '9. Gradient boosting · suave (hojas grandes, menos ruido)'
    params = {'max_iter': 300, 'learning_rate': 0.05, 'min_samples_leaf': 40, 'max_leaf_nodes': 15}


class GBRecientesLento(GradientBoostingRecientes):
    nombre = '10. Gradient boosting + ventas recientes · lento'
    params = {'max_iter': 600, 'learning_rate': 0.02}


class BosqueDetalle(Bosque):
    nombre = '11. Random Forest · detallado (hojas pequeñas, más árboles)'
    params = {'n_estimators': 500, 'min_samples_leaf': 2}


class BosqueSuave(Bosque):
    nombre = '12. Random Forest · suave (hojas grandes)'
    params = {'n_estimators': 300, 'min_samples_leaf': 15}


CANDIDATOS = [MediaMismoDia, LinealPorSerie, PoissonGLM, Bosque, GradientBoosting, GradientBoostingRecientes,
              GBLento, GBRapido, GBSuave, GBRecientesLento, BosqueDetalle, BosqueSuave]
POR_NOMBRE = {c.nombre: c for c in CANDIDATOS}


def wape(prev, real):
    real = np.asarray(real, dtype=float)
    return float(np.abs(np.asarray(prev) - real).sum() / real.sum()) if real.sum() > 0 else None


def sesgo(prev, real):
    real = np.asarray(real, dtype=float)
    return float((np.asarray(prev) - real).sum() / real.sum()) if real.sum() > 0 else None
