# Verdea · MVP real

Planificador de producción y compras para grupos de restaurantes. Primer módulo: **Demand** (previsión de ventas por plato y restaurante).
La lógica de referencia es el prototipo **Verdea V18** (cambios de la V19: sin roturas de stock).

## Cómo está montado

| Capa | Dónde | Qué hace |
|---|---|---|
| Base de datos | Supabase | Guarda todo. Cada grupo solo ve sus datos (inicio de sesión + reglas por grupo). |
| Motor de cálculo | Este repositorio, carpeta `motor/`, ejecutado por GitHub Actions | Entrena, valida, activa y prevé (modelos del cuaderno v5). |
| Web | Netlify (pendiente) | Pantallas para cargar datos, configurar y consultar. |

## Carpetas

- `supabase/` · SQL que se ejecuta una vez en Supabase › SQL Editor, en orden (01, 02…).
- `motor/` · Python del cálculo.
  - `datos.py`: lee de Supabase y prepara los datos (histórico, inputs, ventas recientes).
  - `modelos.py`: los 6 tipos de modelo del cuaderno v5.
  - `calculo.py`: entrenar, validar, activar, prever y seguimiento.
- `.github/workflows/calculo-demand.yml` · botón para lanzar el cálculo a mano.

## Lanzar el cálculo

GitHub › **Actions** › **Verdea · cálculo de Demand** › **Run workflow**, y elegir:

- `prever`: forecast con el modelo activo (si no hay ninguno, entrena primero).
- `entrenar`: modelo nuevo; queda pendiente de activar si ya hay uno activo.
- `activar`: activa el último modelo nuevo y vuelve a ejecutar el forecast.
- `automatico`: lo que hará el sistema solo cada día (entrena los lunes si así está en Ajustes, y prevé).

Necesita dos secretos del repositorio: `SUPABASE_URL` y `SUPABASE_SECRET_KEY`.
