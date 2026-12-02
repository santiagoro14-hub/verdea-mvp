-- =====================================================================
-- Verdea MVP · Paso 3 · Inicio de sesión: quién puede ver qué, y alta de tu grupo
-- Se ejecuta UNA vez en Supabase › SQL Editor, después de crear tu usuario en Authentication › Users.
-- ANTES DE EJECUTAR: cambia las dos líneas marcadas con  <<< CAMBIA ESTO
-- =====================================================================

-- ---------- 1. ¿Es este usuario miembro de este grupo? ----------
create or replace function public.es_miembro(g uuid)
returns boolean
language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from public.miembros m
    where m.grupo_id = g and m.user_id = (select auth.uid())
  );
$$;
revoke execute on function public.es_miembro(uuid) from public, anon;
grant execute on function public.es_miembro(uuid) to authenticated;

-- ---------- 2. Reglas de acceso (solo usuarios con sesión iniciada y solo los datos de su grupo) ----------
-- Grupo: lo ven y cambian sus ajustes sus miembros. Crear o borrar grupos solo desde Supabase.
drop policy if exists "ver su grupo" on public.grupos;
drop policy if exists "cambiar ajustes de su grupo" on public.grupos;
create policy "ver su grupo" on public.grupos
  for select to authenticated using (public.es_miembro(id));
create policy "cambiar ajustes de su grupo" on public.grupos
  for update to authenticated using (public.es_miembro(id)) with check (public.es_miembro(id));

-- Miembros: cada usuario ve sus propias pertenencias. Las altas, solo desde Supabase.
drop policy if exists "ver sus pertenencias" on public.miembros;
create policy "ver sus pertenencias" on public.miembros
  for select to authenticated using (user_id = (select auth.uid()));

-- Resto de tablas: leer, crear, cambiar y borrar, solo dentro de su grupo
do $$
declare t text;
begin
  foreach t in array array['locales', 'platos', 'equivalencias_tpv', 'ventas_tpv', 'previsiones_externas',
    'inputs_dia', 'config_inputs', 'reservas', 'modelos', 'validacion', 'forecasts', 'previsiones',
    'seguimiento', 'historial_ml']
  loop
    execute format('drop policy if exists "datos de su grupo" on public.%I', t);
    execute format('create policy "datos de su grupo" on public.%I for all to authenticated
      using (public.es_miembro(grupo_id)) with check (public.es_miembro(grupo_id))', t);
  end loop;
end $$;

-- ---------- 3. Alta de tu grupo y tu usuario ----------
do $$
declare
  v_correo text := 'tu-correo@ejemplo.com';      -- <<< CAMBIA ESTO: el correo con el que creaste tu usuario
  v_grupo  text := 'Nombre de tu grupo';          -- <<< CAMBIA ESTO: el nombre del grupo de restaurantes
  u uuid;
  g uuid;
begin
  select id into u from auth.users where lower(email) = lower(trim(v_correo));
  if u is null then
    raise exception 'No hay ningún usuario con el correo %. Créalo primero en Authentication › Users (paso 3A).', v_correo;
  end if;

  select id into g from public.grupos where nombre = v_grupo;
  if g is null then
    insert into public.grupos (nombre) values (v_grupo) returning id into g;
  end if;

  -- Las cuatro variables de contexto del V18, activadas y a mano
  insert into public.config_inputs (grupo_id, input)
  values (g, 'inversion'), (g, 'temperatura'), (g, 'lluvia'), (g, 'festivo')
  on conflict do nothing;

  insert into public.miembros (user_id, grupo_id) values (u, g) on conflict do nothing;
end $$;

-- Comprobación: tu grupo, tu correo y sus ajustes
select g.nombre as grupo, u.email as usuario, g.horizonte, g.semanas,
  (select count(*) from public.config_inputs c where c.grupo_id = g.id) as inputs
from public.miembros m
join public.grupos g on g.id = m.grupo_id
join auth.users u on u.id = m.user_id;
