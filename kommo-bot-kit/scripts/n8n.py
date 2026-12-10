#!/usr/bin/env python3
"""Operaciones en n8n por su API pública. Solo librería estándar.

Variables de entorno (nunca se escriben en archivos):
  N8N_URL       ej. https://miempresa.app.n8n.cloud
  N8N_API_KEY   clave de API de n8n (Settings > n8n API). En entornos con proxy que inyecta la clave, cualquier valor.

Comandos:
  python3 scripts/n8n.py probar                     # comprueba URL y clave
  python3 scripts/n8n.py tablas                     # crea las tablas de n8n/tablas.json y guarda sus IDs en config.json
  python3 scripts/n8n.py importar                   # sube dist/bot-ventas.json (apagado). Si ya existe, lo actualiza
  python3 scripts/n8n.py activar | desactivar
  python3 scripts/n8n.py ejecuciones [N]            # últimas N ejecuciones (estado y hora)
  python3 scripts/n8n.py borrar-flujo               # borra el flujo importado (pide confirmación)
Opciones: --config RUTA (por defecto config.json), --archivo RUTA (por defecto dist/bot-ventas.json)
"""
import json, os, sys, urllib.error, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def opt(nombre, defecto):
    if nombre in sys.argv:
        i = sys.argv.index(nombre)
        v = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return v
    return defecto


CFG = opt('--config', 'config.json')
ARCH = opt('--archivo', 'dist/bot-ventas.json')
ruta = lambda p: p if os.path.isabs(p) else os.path.join(RAIZ, p)


def api(metodo, camino, cuerpo=None):
    base = os.environ.get('N8N_URL', '').rstrip('/')
    clave = os.environ.get('N8N_API_KEY', '')
    if not base or not clave:
        sys.exit('Faltan N8N_URL y/o N8N_API_KEY en el entorno (ver CLAUDE.md). No las pongas en archivos.')
    req = urllib.request.Request(base + '/api/v1' + camino, method=metodo,
                                 data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
                                 headers={'X-N8N-API-KEY': clave, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read().decode()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        sys.exit(f'n8n respondió {e.code} en {metodo} {camino}: {e.read().decode()[:400]}')


def leer_cfg():
    p = ruta(CFG)
    if not os.path.exists(p):
        sys.exit(f'No existe {CFG}. Copiá config.example.json como config.json.')
    return json.load(open(p, encoding='utf-8'))


def guardar_cfg(c):
    json.dump(c, open(ruta(CFG), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def probar():
    d = api('GET', '/workflows?limit=1')
    print('OK: n8n responde. Flujos visibles:', len(d.get('data', [])), '(muestra de 1)')


def tablas():
    c = leer_cfg()
    c.setdefault('n8n', {}).setdefault('tablas', {})
    pref = str(c['n8n'].get('prefijo_tablas') or '')
    existentes = {t['name']: t['id'] for t in api('GET', '/data-tables?limit=100').get('data', [])}
    for t in json.load(open(ruta('n8n/tablas.json'), encoding='utf-8'))['tablas']:
        t = dict(t, nombre=pref + t['nombre'])
        if c['n8n']['tablas'].get(t['clave']):
            print(f'{t["nombre"]}: ya está en config ({c["n8n"]["tablas"][t["clave"]]})')
            continue
        if t['nombre'] in existentes:
            tid = existentes[t['nombre']]
            if not pref:
                sys.exit(f'Ya existe una tabla "{t["nombre"]}" en este n8n (puede ser de otro bot). '
                         'Poné un prefijo en config.json (n8n.prefijo_tablas, ej. "admin_") y corré de nuevo.')
            print(f'{t["nombre"]}: ya existía en n8n, uso esa ({tid}).')
        else:
            r = api('POST', '/data-tables', {'name': t['nombre'], 'columns': [{'name': n, 'type': ty} for n, ty in t['columnas']]})
            tid = r['id']
            print(f'{t["nombre"]}: creada ({tid}, {len(r.get("columns", []))} columnas)')
        c['n8n']['tablas'][t['clave']] = tid
    guardar_cfg(c)


def importar():
    c = leer_cfg()
    f = ruta(ARCH)
    if not os.path.exists(f):
        sys.exit(f'No existe {ARCH}. Corré primero: python3 scripts/armar.py')
    w = json.load(open(f, encoding='utf-8'))
    cuerpo = {k: w[k] for k in ('name', 'nodes', 'connections', 'settings')}
    wid = (c.get('n8n') or {}).get('workflow_id')
    if wid:
        r = api('PUT', f'/workflows/{wid}', cuerpo)
        print(f'Actualizado el flujo {wid} ({len(r.get("nodes", []))} nodos). Activo: {r.get("active")}')
    else:
        r = api('POST', '/workflows', cuerpo)
        c.setdefault('n8n', {})['workflow_id'] = r['id']
        guardar_cfg(c)
        print(f'Importado como flujo {r["id"]} ({len(r.get("nodes", []))} nodos), APAGADO.')
    print('Webhook de producción para Kommo:', os.environ.get('N8N_URL', '').rstrip('/') + '/webhook/' + c['n8n']['webhook_id'])


def wid_cfg():
    wid = (leer_cfg().get('n8n') or {}).get('workflow_id')
    if not wid:
        sys.exit('config.json no tiene n8n.workflow_id: importá primero.')
    return wid


def activar(on):
    wid = wid_cfg()
    r = api('POST', f'/workflows/{wid}/{"activate" if on else "deactivate"}', {})
    print('Activo:', r.get('active'))


def ejecuciones(n):
    wid = wid_cfg()
    for e in api('GET', f'/executions?workflowId={wid}&limit={n}').get('data', []):
        print(e['id'], e.get('mode'), e.get('status'), e.get('startedAt'))


def borrar_flujo():
    c = leer_cfg()
    wid = wid_cfg()
    if input(f'Borrar el flujo {wid} de n8n? Escribí BORRAR: ').strip() != 'BORRAR':
        sys.exit('Cancelado.')
    api('DELETE', f'/workflows/{wid}')
    c['n8n'].pop('workflow_id', None)
    guardar_cfg(c)
    print('Borrado.')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    {'probar': probar, 'tablas': tablas, 'importar': importar, 'activar': lambda: activar(True),
     'desactivar': lambda: activar(False), 'borrar-flujo': borrar_flujo,
     'ejecuciones': lambda: ejecuciones(int(sys.argv[2]) if len(sys.argv) > 2 else 10)}.get(cmd, lambda: print(__doc__))()
