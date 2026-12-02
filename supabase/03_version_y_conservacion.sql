-- =====================================================================
-- Verdea MVP · Paso 5 · Versión del motor, resumen de cada modelo y cuánto se conserva
-- Se ejecuta UNA vez en Supabase › SQL Editor. Se puede repetir sin problema.
-- =====================================================================

-- Con qué versión del motor se entrenó cada modelo (ej. «v1.1 · cb41a24»)
alter table modelos add column if not exists version_motor text;

-- Resumen de la validación de cada modelo (por restaurante, por plato y por día).
-- Se guarda siempre, aunque el detalle día a día se borre después.
alter table modelos add column if not exists resumen_validacion jsonb;

-- Cuánto detalle se conserva (se cambia en Ajustes)
alter table grupos add column if not exists conservar_modelos int not null default 3
  check (conservar_modelos between 0 and 50);          -- validación día a día de los N modelos anteriores al activo
alter table grupos add column if not exists conservar_dias_forecast int not null default 30
  check (conservar_dias_forecast between 7 and 365);   -- forecasts que no pasaron al plan
alter table grupos add column if not exists conservar_dias_plan int not null default 90
  check (conservar_dias_plan between 46 and 730);      -- forecasts que se usaron en el plan

-- Comprobación
select nombre as grupo, conservar_modelos, conservar_dias_forecast, conservar_dias_plan from grupos;
