"""Motor de cálculo de Verdea · módulo Demand."""
import os

VERSION = '1.1'


def version_motor():
    """Versión del motor y, en GitHub, el código del cambio (commit) con el que se ejecuta."""
    sha = os.environ.get('GITHUB_SHA', '')[:7]
    return f'v{VERSION}' + (f' · {sha}' if sha else '')
