# Verdea · MVP real

Planificador de producción y compras para grupos de restaurantes. Primer módulo: **Demand** (previsión de ventas por plato y restaurante).
La lógica de referencia es el prototipo **Verdea V18** (cambios de la V19: sin roturas de stock).

## Cómo está montado

| Capa | Dónde | Qué hace |
|---|---|---|
| Base de datos | Supabase | Guarda todo. Cada grupo solo ve sus datos (inicio de sesión + reglas por grupo). |
| Motor de cálculo | Este repositorio, carpeta `motor/`, ejecutado por GitHub Actions | Entrena, valida, activa y prevé (modelos del cuaderno v5). |
| Web | Netlify, carpeta `web/` | Pantallas para entrar, cargar datos, configurar y consultar. |

## Carpetas

- `supabase/` · SQL que se ejecuta una vez en Supabase › SQL Editor, en orden (01, 02…).
- `motor/` · Python del cálculo.
  - `datos.py`: lee de Supabase y prepara los datos (histórico, inputs, ventas recientes).
  - `modelos.py`: los 6 tipos de modelo del cuaderno v5 y 6 variantes con otros parámetros (12 compiten en cada entrenamiento).
  - `calculo.py`: entrenar, validar, activar, prever, seguimiento y conservación ordenada.
  - `__init__.py`: versión del motor (se guarda con cada modelo).
- `.github/workflows/calculo-demand.yml` · botón para lanzar el cálculo a mano.
- `web/` · la web (HTML, CSS y JavaScript, sin compilar). Netlify la publica tal cual (`netlify.toml`).
  - `config.js`: dirección de Supabase y clave publicable (la secreta nunca va aquí).
  - `db.js`: todo lo que la web lee y escribe en Supabase.
  - `app.js`: entrar, menú de módulos y navegación. `maestros.js`: restaurantes y platos. `ajustes.js`: ajustes del grupo.

## Lanzar el cálculo

GitHub › **Actions** › **Verdea · cálculo de Demand** › **Run workflow**, y elegir:

- `prever`: forecast con el modelo activo (si no hay ninguno, entrena primero).
- `entrenar`: modelo nuevo; queda pendiente de activar si ya hay uno activo.
- `activar`: activa el último modelo nuevo y vuelve a ejecutar el forecast.
- `automatico`: lo que hará el sistema solo cada día (entrena los lunes si así está en Ajustes, y prevé).

Necesita dos secretos del repositorio: `SUPABASE_URL` y `SUPABASE_SECRET_KEY`.

## Qué se guarda y qué se limpia

- **Siempre**: la ficha de cada modelo (desviación, sesgo, ranking de los 12, peso de los inputs, resumen de validación por restaurante, plato y día, y versión del motor), el historial de ejecuciones y el seguimiento (previsto frente a real).
- **Se limpia solo** (se ajusta en `grupos`): la validación día a día de los modelos antiguos (se conservan el activo, el nuevo y los N anteriores; 3 por defecto) y los forecasts antiguos (30 días los que no pasaron al plan y 90 los que sí). Nunca se borra el último forecast ni el que está en el plan.
