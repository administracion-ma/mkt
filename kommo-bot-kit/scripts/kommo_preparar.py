#!/usr/bin/env python3
"""Prepara un Kommo para el bot: embudo, campos del lead y webhook.

Sin --aplicar solo muestra lo que haría (no escribe nada en Kommo).
Con --aplicar escribe en Kommo y guarda los IDs en config.json.
En una cuenta real, pedí confirmación al dueño antes de usar --aplicar.

Variables de entorno (nunca en archivos): KOMMO_DOMINIO, KOMMO_TOKEN (ver CLAUDE.md).

Comandos:
  python3 scripts/kommo_preparar.py embudo  [--aplicar]   # crea el embudo "Bot de ventas" con sus etapas, si config no tiene uno
  python3 scripts/kommo_preparar.py campos  [--aplicar]   # crea (o reutiliza por nombre) los 5 campos del lead
  python3 scripts/kommo_preparar.py webhook URL [--aplicar]  # crea el webhook add_message hacia n8n
Opción: --config RUTA (por defecto config.json)
"""
import json, os, sys, urllib.error, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APLICAR = '--aplicar' in sys.argv
args = [a for a in sys.argv[1:] if a != '--aplicar']
CFG = 'config.json'
if '--config' in args:
    i = args.index('--config'); CFG = args[i + 1]; del args[i:i + 2]
ruta = lambda p: p if os.path.isabs(p) else os.path.join(RAIZ, p)

dom = os.environ.get('KOMMO_DOMINIO', '').replace('https://', '').strip('/')
tok = os.environ.get('KOMMO_TOKEN', '')
if not dom or not tok:
    sys.exit('Faltan KOMMO_DOMINIO y/o KOMMO_TOKEN en el entorno (ver CLAUDE.md). No los pongas en archivos.')

CAMPOS = [  # clave en config, nombre en Kommo, tipo de campo
    ('respuesta_ia', 'Respuesta IA', 'text'),
    ('objetivo', 'Objetivo', 'text'),
    ('presupuesto', 'Presupuesto', 'text'),
    ('notas', 'Notas IA', 'textarea'),
    ('calificado', 'Calificado', 'checkbox'),
]
ETAPAS = [('contacto_inicial', 'Contacto inicial'), ('calificado', 'Calificado'), ('seguimiento_pasivo', 'Seguimiento pasivo')]


def api(metodo, camino, cuerpo=None):
    req = urllib.request.Request(f'https://{dom}/api/v4/{camino}', method=metodo,
                                 data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
                                 headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            t = r.read().decode()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        sys.exit(f'Kommo respondió {e.code} en {metodo} {camino}: {e.read().decode()[:400]}')


def leer_cfg():
    p = ruta(CFG)
    if not os.path.exists(p):
        sys.exit(f'No existe {CFG}. Copiá config.example.json como config.json.')
    return json.load(open(p, encoding='utf-8'))


def guardar(c):
    json.dump(c, open(ruta(CFG), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def embudo():
    c = leer_cfg()
    k = c.setdefault('kommo', {})
    if k.get('pipeline_id'):
        print(f'config ya tiene pipeline_id {k["pipeline_id"]}: no se crea nada. Completá las etapas con kommo_relevar.py.')
        return
    print('Se va a crear el embudo "Bot de ventas" con etapas: ' + ', '.join(n for _, n in ETAPAS) + ' (+ ganado/perdido de Kommo).')
    if not APLICAR:
        print('(prueba: no se escribió nada; agregá --aplicar para crearlo)')
        return
    cuerpo = [{'name': 'Bot de ventas', 'is_main': False, 'is_unsorted_on': True, 'sort': 100,
               '_embedded': {'statuses': [{'name': n, 'sort': 10 * (i + 1), 'color': '#99ccff'} for i, (_, n) in enumerate(ETAPAS)]}}]
    r = api('POST', 'leads/pipelines', cuerpo)
    p = r['_embedded']['pipelines'][0]
    k['pipeline_id'] = p['id']
    por_nombre = {s['name']: s['id'] for s in p['_embedded']['statuses']}
    k['etapas'] = {clave: por_nombre.get(n, 0) for clave, n in ETAPAS}
    guardar(c)
    print('Creado. pipeline_id', p['id'], 'etapas', k['etapas'])


def campos():
    c = leer_cfg()
    k = c.setdefault('kommo', {}); k.setdefault('campos', {})
    existentes = {}
    pagina = 1
    while True:
        r = api('GET', f'leads/custom_fields?limit=250&page={pagina}')
        lst = (r.get('_embedded') or {}).get('custom_fields', [])
        for f in lst:
            existentes[f['name'].strip().lower()] = (f['id'], f['type'])
        if len(lst) < 250:
            break
        pagina += 1
    crear = []
    for clave, nombre, tipo in CAMPOS:
        if k['campos'].get(clave):
            print(f'{clave}: ya en config ({k["campos"][clave]})')
        elif nombre.lower() in existentes:
            fid, t = existentes[nombre.lower()]
            print(f'{clave}: existe en Kommo "{nombre}" ({fid}, tipo {t}) -> se usa ese')
            k['campos'][clave] = fid
        else:
            print(f'{clave}: se va a crear "{nombre}" (tipo {tipo})')
            crear.append((clave, nombre, tipo))
    if crear and APLICAR:
        r = api('POST', 'leads/custom_fields', [{'name': n, 'type': t} for _, n, t in crear])
        nuevos = {f['name']: f['id'] for f in (r.get('_embedded') or {}).get('custom_fields', [])}
        for clave, nombre, _ in crear:
            k['campos'][clave] = nuevos.get(nombre, 0)
        print('Creados:', {cl: k['campos'][cl] for cl, _, _ in crear})
    elif crear:
        print('(prueba: no se creó nada; agregá --aplicar)')
    if APLICAR or not crear:
        guardar(c)


def webhook():
    if not args[1:]:
        sys.exit('Uso: kommo_preparar.py webhook https://TU-N8N/webhook/<webhook_id> [--aplicar]')
    url = args[1]
    hooks = (api('GET', 'webhooks').get('_embedded') or {}).get('webhooks', [])
    mismos = [h for h in hooks if 'add_message' in (h.get('settings') or [])]
    for h in mismos:
        print('ya hay un webhook add_message hacia:', h.get('destination'))
    if any(h.get('destination') == url for h in mismos):
        print('Ese webhook ya existe. Nada que hacer.')
        return
    if mismos:
        print('OJO: con dos webhooks add_message hacia bots distintos, los dos van a responder el mismo chat.')
    print('Se va a crear el webhook add_message ->', url)
    if not APLICAR:
        print('(prueba: no se creó; agregá --aplicar)')
        return
    api('POST', 'webhooks', {'destination': url, 'settings': ['add_message']})
    print('Creado.')


{'embudo': embudo, 'campos': campos, 'webhook': webhook}.get(args[0] if args else '', lambda: print(__doc__))()
