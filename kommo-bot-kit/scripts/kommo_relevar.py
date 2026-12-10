#!/usr/bin/env python3
"""Lee un Kommo (solo lectura) y muestra los IDs que pide config.json: embudos y etapas, campos de lead, usuarios.

Variables de entorno (nunca se escriben en archivos):
  KOMMO_DOMINIO   ej. miempresa.kommo.com
  KOMMO_TOKEN     token de larga duración de una integración privada de Kommo.
                  En entornos con proxy que inyecta el token, cualquier valor.

Uso:
  python3 scripts/kommo_relevar.py            # imprime el relevamiento
  python3 scripts/kommo_relevar.py --json     # lo mismo en JSON
"""
import json, os, sys, urllib.error, urllib.request

dom = os.environ.get('KOMMO_DOMINIO', '').replace('https://', '').strip('/')
tok = os.environ.get('KOMMO_TOKEN', '')
if not dom or not tok:
    sys.exit('Faltan KOMMO_DOMINIO y/o KOMMO_TOKEN en el entorno (ver CLAUDE.md). No los pongas en archivos.')


def get(camino):
    out, url = [], f'https://{dom}/api/v4/{camino}'
    while url:
        req = urllib.request.Request(url, headers={'Authorization': f'Bearer {tok}', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                t = r.read().decode()
        except urllib.error.HTTPError as e:
            sys.exit(f'Kommo respondió {e.code} en {camino}: {e.read().decode()[:300]}')
        if not t:
            break
        d = json.loads(t)
        emb = d.get('_embedded') or {}
        out += next(iter(emb.values()), []) if emb else []
        url = ((d.get('_links') or {}).get('next') or {}).get('href')
    return out


pipes = get('leads/pipelines')
campos = get('leads/custom_fields?limit=250')
users = get('users?limit=250')
res = {
    'embudos': [{'id': p['id'], 'nombre': p['name'], 'etapas': [{'id': s['id'], 'nombre': s['name']} for s in (p.get('_embedded') or {}).get('statuses', [])]} for p in pipes],
    'campos_lead': [{'id': c['id'], 'nombre': c['name'], 'tipo': c['type']} for c in campos],
    'usuarios': [{'id': u['id'], 'nombre': u['name']} for u in users],
}
if '--json' in sys.argv:
    print(json.dumps(res, ensure_ascii=False, indent=1))
    sys.exit()
print(f'Kommo: {dom}\n')
for p in res['embudos']:
    print(f'EMBUDO {p["id"]}  {p["nombre"]}')
    for s in p['etapas']:
        print(f'    etapa {s["id"]:>10}  {s["nombre"]}')
print('\nCAMPOS DE LEAD')
for c in res['campos_lead']:
    print(f'    {c["id"]:>10}  {c["nombre"]}  ({c["tipo"]})')
print('\nUSUARIOS')
for u in res['usuarios']:
    print(f'    {u["id"]:>10}  {u["nombre"]}')
print('\nLos Salesbots no salen por API: sus IDs se ven en Kommo > Ajustes > Salesbot (en la URL al abrir cada uno).')
