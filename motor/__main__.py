"""Uso:  python -m motor ACCION [--grupo "Nombre"] [--hoy AAAA-MM-DD]

ACCION:
  prever      ejecuta el forecast con el modelo activo (si no hay ninguno, entrena primero)
  entrenar    entrena un modelo nuevo; queda pendiente de activar (salvo que no haya ninguno activo)
  activar     activa el último modelo nuevo y vuelve a ejecutar el forecast
  automatico  lo que haría el sistema solo cada día: entrena si toca (cada lunes, según Ajustes) y ejecuta el forecast
"""
import argparse
import datetime as dt
from zoneinfo import ZoneInfo

from .calculo import activar, entrenar, limpiar, log, prever
from .supabase_rest import Supabase


def main():
    a = argparse.ArgumentParser(description='Motor de cálculo de Verdea · Demand')
    a.add_argument('accion', choices=['prever', 'entrenar', 'activar', 'automatico'])
    a.add_argument('--grupo', default='', help='nombre del grupo (vacío = todos)')
    a.add_argument('--hoy', default='', help='día de trabajo AAAA-MM-DD (vacío = hoy en Madrid)')
    args = a.parse_args()

    hoy = dt.date.fromisoformat(args.hoy) if args.hoy.strip() else dt.datetime.now(ZoneInfo('Europe/Madrid')).date()
    sb = Supabase()
    grupos = sb.leer('grupos', '*', orden='nombre')
    if args.grupo.strip():
        grupos = grupos[grupos['nombre'] == args.grupo.strip()]
    if grupos.empty:
        raise SystemExit('No se ha encontrado ningún grupo' + (f' llamado «{args.grupo}»' if args.grupo.strip() else '') + '.')

    errores = 0
    for g in grupos.to_dict('records'):
        try:
            if args.accion == 'entrenar':
                entrenar(sb, g, hoy, 'Manual')
            elif args.accion == 'activar':
                if activar(sb, g, hoy, 'Manual'):
                    prever(sb, g, hoy, 'Manual')
            elif args.accion == 'prever':
                prever(sb, g, hoy, 'Manual')
            else:
                if g['entrenamiento'] == 'lunes' and hoy.weekday() == 0:
                    entrenar(sb, g, hoy, 'Automático')
                prever(sb, g, hoy, 'Automático')
            limpiar(sb, g, hoy)
        except Exception as e:     # un grupo con problemas no para a los demás
            errores += 1
            log(f'   ERROR en {g["nombre"]}: {e}')
    log('Terminado' + (f' con {errores} errores.' if errores else '.'))
    if errores:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
