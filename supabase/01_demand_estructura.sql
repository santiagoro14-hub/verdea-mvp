-- =====================================================================
-- Verdea MVP · Paso 2 · Módulo Demand: estructura (tablas, vista y seguridad)
-- Lógica tomada de Verdea V18 (sin roturas de stock: cambio de la V19). Sin datos de ejemplo.
-- Se ejecuta UNA vez en Supabase › SQL Editor.
-- Si ya existían estas tablas (por ejemplo, del bloque anterior con datos de ejemplo), las borra y las crea vacías.
-- =====================================================================

drop view if exists ventas_plato_dia;
drop table if exists historial_ml, seguimiento, previsiones, forecasts, validacion, modelos, reservas,
  config_inputs, inputs_dia, previsiones_externas, ventas_tpv, equivalencias_tpv, platos, locales,
  miembros, grupos cascade;

-- ---------- 1. Grupo (cliente) y sus ajustes ----------
create table grupos (
  id uuid primary key default gen_random_uuid(),
  nombre text not null,
  horizonte int not null default 10 check (horizonte between 3 and 14),      -- Ajustes › Horizonte (días)
  semanas int not null default 12 check (semanas between 4 and 26),          -- Ajustes › Semanas de histórico
  franjas jsonb not null default '[{"nombre":"Mañana","desde":"09:00","hasta":"12:00"},{"nombre":"Mediodía","desde":"12:00","hasta":"17:00"},{"nombre":"Tarde","desde":"17:00","hasta":"23:00"}]',
  ventas_origen text not null default 'archivo' check (ventas_origen in ('archivo', 'api')),  -- Integraciones › Cómo llegan las ventas
  tpv text not null default 'Ágora',
  fuente_prevision text not null default 'propia' check (fuente_prevision in ('propia', 'externa')),  -- Integraciones › 3
  origen_externa text,                                                       -- Ej. ADECI, Excel propio
  entrenamiento text not null default 'lunes' check (entrenamiento in ('lunes', 'manual')),           -- ML › Programación
  activacion text not null default 'si_mejora' check (activacion in ('si_mejora', 'a_mano')),
  peso_reservas numeric not null default 0.5 check (peso_reservas >= 0),     -- Forecast › Reservas
  dias_reservas int not null default 7 check (dias_reservas between 1 and 14),
  creado_en timestamptz not null default now()
);

-- Usuarios de cada grupo (inicio de sesión, paso 3)
create table miembros (
  user_id uuid not null references auth.users (id) on delete cascade,
  grupo_id uuid not null references grupos (id) on delete cascade,
  primary key (user_id, grupo_id)
);

-- ---------- 2. Datos maestros que usa Demand ----------
create table locales (
  id uuid primary key default gen_random_uuid(),
  grupo_id uuid not null references grupos (id) on delete cascade,
  codigo text not null,                                                      -- MAD-01
  nombre text not null,
  formato text not null check (formato in ('Calle', 'Oficinas', 'Centro comercial', 'Solo delivery')),
  unique (grupo_id, codigo)
);

create table platos (
  id uuid primary key default gen_random_uuid(),
  grupo_id uuid not null references grupos (id) on delete cascade,
  codigo text not null,                                                      -- p1
  nombre text not null,
  categoria text not null check (categoria in ('Entrante', 'Principal', 'Postre', 'Bebida')),
  pvp numeric(8, 2),
  fecha_alta date,                                                           -- vacío = siempre ha estado en la carta
  arranque_ref uuid references platos (id) on delete set null,               -- Regla de arranque: copiar un plato parecido…
  arranque_factor numeric not null default 1,                                -- …× este factor
  arranque_fijo numeric not null default 0,                                  -- o una cifra fija de raciones al día
  unique (grupo_id, codigo)
);

-- ---------- 3. Integraciones ----------
-- Equivalencias producto del TPV → plato (sin plato = sin asignar; ignorar = no es comida de cocina)
create table equivalencias_tpv (
  id uuid primary key default gen_random_uuid(),
  grupo_id uuid not null references grupos (id) on delete cascade,
  codigo text not null,
  nombre_tpv text not null,
  plato_id uuid references platos (id) on delete set null,
  ignorar boolean not null default false,
  factor numeric not null default 1 check (factor > 0),                      -- raciones por unidad vendida
  sugerido_id uuid references platos (id) on delete set null,
  unique (grupo_id, codigo),
  check (not (ignorar and plato_id is not null))
);

-- Ventas del TPV tal como llegan en la plantilla: fecha, hora, restaurante, código, producto, cantidad, importe
create table ventas_tpv (
  id bigint generated always as identity primary key,
  grupo_id uuid not null references grupos (id) on delete cascade,
  local_id uuid not null references locales (id) on delete cascade,
  fecha date not null,
  hora time,
  codigo text not null,
  producto text not null,
  cantidad numeric not null,
  importe numeric(10, 2),
  cargado_en timestamptz not null default now()
);
create index ventas_tpv_grupo_fecha on ventas_tpv (grupo_id, fecha);

-- Previsión externa (Fecha, Restaurante, Plato, Raciones). Cada carga sustituye a la anterior.
create table previsiones_externas (
  grupo_id uuid not null references grupos (id) on delete cascade,
  local_id uuid not null references locales (id) on delete cascade,
  plato_id uuid not null references platos (id) on delete cascade,
  fecha date not null,
  raciones numeric not null check (raciones >= 0),
  archivo text,
  cargado_en timestamptz not null default now(),
  primary key (local_id, plato_id, fecha)
);

-- ---------- 4. Calendario de inputs (uno por día, como en el V18) ----------
-- Vacío = «–»: no se considera.
create table inputs_dia (
  grupo_id uuid not null references grupos (id) on delete cascade,
  fecha date not null,
  inversion smallint check (inversion between 1 and 10),
  temperatura numeric(4, 1),
  lluvia smallint check (lluvia in (0, 1)),
  festivo smallint check (festivo in (0, 1)),
  excepcion smallint not null default 0 check (excepcion in (0, 1)),       -- el día se guarda pero el modelo no aprende de él
  motivo text,                                                               -- apagón, huelga, cierre…
  primary key (grupo_id, fecha)
);

-- Variables de contexto: activada, origen y quién rellena los días futuros
create table config_inputs (
  grupo_id uuid not null references grupos (id) on delete cascade,
  input text not null check (input in ('inversion', 'temperatura', 'lluvia', 'festivo')),
  activado boolean not null default true,
  origen text not null default 'Manual' check (origen in ('Manual', 'Automático')),
  quien text,
  primary key (grupo_id, input)
);

-- Reservas: comensales por restaurante y día
create table reservas (
  grupo_id uuid not null references grupos (id) on delete cascade,
  local_id uuid not null references locales (id) on delete cascade,
  fecha date not null,
  comensales int not null check (comensales >= 0),
  primary key (local_id, fecha)
);

-- ---------- 5. Machine Learning ----------
-- Cada entrenamiento: el modelo nuevo se compara con el activo y se activa si mejora (o a mano)
create table modelos (
  id uuid primary key default gen_random_uuid(),
  grupo_id uuid not null references grupos (id) on delete cascade,
  codigo text not null,                                                      -- M-0001
  creado_en timestamptz not null default now(),
  fecha date not null,                                                       -- día de trabajo del entrenamiento
  origen text not null check (origen in ('Manual', 'Automático')),
  tipo text,                                                                 -- modelo ganador del backtest (cuaderno v5)
  estado text not null default 'nuevo' check (estado in ('activo', 'nuevo', 'descartado', 'anterior')),
  desviacion numeric,                                                        -- desviación (WAPE) en la validación
  desviacion_media numeric,                                                  -- la de la media histórica
  sesgo numeric,
  dias int,                                                                  -- días de histórico usados
  excluidos int,                                                             -- días de excepción
  series int,                                                                -- restaurante × plato con modelo
  filas int,
  inputs_activos text[],
  importancia jsonb,                                                         -- peso de cada input
  comparacion jsonb,                                                         -- backtest de los modelos del cuaderno
  reparto jsonb,                                                             -- peso de cada franja por restaurante
  unique (grupo_id, codigo)
);
create unique index modelos_un_activo on modelos (grupo_id) where estado = 'activo';

-- Validación: últimos 14 días que el modelo no ve (venta real, modelo y media histórica)
create table validacion (
  modelo_id uuid not null references modelos (id) on delete cascade,
  grupo_id uuid not null references grupos (id) on delete cascade,
  local_id uuid not null references locales (id) on delete cascade,
  plato_id uuid not null references platos (id) on delete cascade,
  fecha date not null,
  real numeric,
  modelo numeric,
  media numeric,
  valido boolean not null default true,
  primary key (modelo_id, local_id, plato_id, fecha)
);

-- Cada ejecución del forecast
create table forecasts (
  id uuid primary key default gen_random_uuid(),
  grupo_id uuid not null references grupos (id) on delete cascade,
  creado_en timestamptz not null default now(),
  fecha_inicio date not null,
  modelo_id uuid references modelos (id) on delete set null,
  origen text not null check (origen in ('Manual', 'Automático')),
  platos_arranque int,
  en_plan_desde timestamptz                                                  -- cuándo se pulsó «Ejecutar plan» con este forecast
);

create table previsiones (
  forecast_id uuid not null references forecasts (id) on delete cascade,
  grupo_id uuid not null references grupos (id) on delete cascade,
  local_id uuid not null references locales (id) on delete cascade,
  plato_id uuid not null references platos (id) on delete cascade,
  fecha date not null,
  raciones int not null check (raciones >= 0),
  sigma numeric,                                                             -- para el rango del 80 %
  metodo text not null check (metodo in ('modelo', 'arranque_ref', 'arranque_fijo', 'media')),
  primary key (forecast_id, local_id, plato_id, fecha)
);

-- 9 · Seguimiento: forecast con el que se planificó cada día frente a lo vendido
create table seguimiento (
  grupo_id uuid not null references grupos (id) on delete cascade,
  local_id uuid not null references locales (id) on delete cascade,
  fecha date not null,
  previsto numeric not null,
  real numeric not null,
  primary key (local_id, fecha)
);

-- Historial de ejecuciones
create table historial_ml (
  id bigint generated always as identity primary key,
  grupo_id uuid not null references grupos (id) on delete cascade,
  creado_en timestamptz not null default now(),
  fecha date not null,
  tipo text not null check (tipo in ('Entrenamiento', 'Forecast', 'Activación')),
  origen text not null check (origen in ('Manual', 'Automático')),
  modelo_id uuid references modelos (id) on delete set null,
  desviacion numeric
);

-- ---------- 6. Vista: ventas por plato y día (producto del TPV × equivalencia × factor) ----------
create view ventas_plato_dia with (security_invoker = true) as
select v.grupo_id, v.local_id, e.plato_id, v.fecha, sum(v.cantidad * e.factor) as raciones
from ventas_tpv v
join equivalencias_tpv e on e.grupo_id = v.grupo_id and e.codigo = v.codigo
where e.plato_id is not null
group by v.grupo_id, v.local_id, e.plato_id, v.fecha;

-- ---------- 7. Seguridad: nadie lee nada desde la web hasta el paso 3 ----------
alter table grupos enable row level security;
alter table miembros enable row level security;
alter table locales enable row level security;
alter table platos enable row level security;
alter table equivalencias_tpv enable row level security;
alter table ventas_tpv enable row level security;
alter table previsiones_externas enable row level security;
alter table inputs_dia enable row level security;
alter table config_inputs enable row level security;
alter table reservas enable row level security;
alter table modelos enable row level security;
alter table validacion enable row level security;
alter table forecasts enable row level security;
alter table previsiones enable row level security;
alter table seguimiento enable row level security;
alter table historial_ml enable row level security;

-- Comprobación: tienen que salir las 16 tablas, todas con la seguridad activada (rls = true)
select tablename as tabla, rowsecurity as rls
from pg_tables
where schemaname = 'public'
order by tablename;
