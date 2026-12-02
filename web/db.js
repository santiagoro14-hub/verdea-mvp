// Capa de datos: todo lo que la web lee y escribe en Supabase pasa por aquí.
// Las reglas de acceso (paso 3) garantizan que cada usuario solo ve y cambia lo de su grupo.
import { createClient } from 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm';
import { SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY } from './config.js';

export const sb = createClient(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY);
let grupo = null;

// Traduce los errores de la base de datos a algo que se entienda
function error(e) {
  if (!e) return null;
  const m = { '23505': 'Ya existe un registro con ese código.', '23514': 'Hay un valor fuera de lo permitido.',
    '23503': 'Está en uso en otra parte del sistema.', '42501': 'No tienes permiso para hacer esto.' }[e.code];
  return new Error(m || e.message || 'Error al guardar.');
}

export async function sesion() { const { data } = await sb.auth.getSession(); return data.session; }
export async function entrar(email, password) {
  const { error: e } = await sb.auth.signInWithPassword({ email, password });
  if (e) throw new Error(/invalid/i.test(e.message) ? 'Correo o contraseña incorrectos.' : e.message);
}
export async function salir() { await sb.auth.signOut(); grupo = null; }

// Grupo del usuario (el primero, si tuviera varios)
export async function miGrupo(recargar) {
  if (grupo && !recargar) return grupo;
  const { data, error: e } = await sb.from('grupos').select('*').order('nombre').limit(1);
  if (e) throw error(e);
  grupo = data[0] || null;
  return grupo;
}
export async function actualizarGrupo(cambios) {
  const { error: e } = await sb.from('grupos').update(cambios).eq('id', grupo.id);
  if (e) throw error(e);
  return miGrupo(true);
}

export async function listar(tabla, orden = 'codigo') {
  const { data, error: e } = await sb.from(tabla).select('*').eq('grupo_id', grupo.id).order(orden);
  if (e) throw error(e);
  return data;
}
export async function insertar(tabla, fila) {
  const { data, error: e } = await sb.from(tabla).insert({ ...fila, grupo_id: grupo.id }).select().single();
  if (e) throw error(e);
  return data;
}
export async function actualizar(tabla, id, cambios) {
  const { error: e } = await sb.from(tabla).update(cambios).eq('id', id);
  if (e) throw error(e);
}
export async function borrar(tabla, id) {
  const { error: e } = await sb.from(tabla).delete().eq('id', id);
  if (e) throw error(e);
}
