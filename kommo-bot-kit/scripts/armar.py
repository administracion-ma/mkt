#!/usr/bin/env python3
"""Arma el flujo de n8n listo para importar, a partir de la plantilla + config.json + negocio/.

Uso:
  python3 scripts/armar.py                        # usa config.json y negocio/, escribe dist/bot-ventas.json
  python3 scripts/armar.py --config /tmp/ejemplo.json --negocio ejemplo --salida dist/ejemplo.json   (copiá antes ejemplo/config.json a /tmp: armar.py puede escribir webhook_id)
  python3 scripts/armar.py --sin-n8n              # deja credenciales/tablas sin completar (solo para revisar)

No necesita claves y nunca las escribe. Falla si falta un dato, si queda un marcador sin reemplazar
o si algo en la salida parece una clave.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, uuid

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECCIONES = ['TONO Y ESTILO', 'ORDEN DE LA CONVERSACIÓN', 'CÓMO FUNCIONA LA EMPRESA', 'PRODUCTOS Y PRECIOS',
             'CALIFICACIÓN', 'CUANDO CALIFICA', 'LO QUE NO RESPONDÉS', 'IDENTIDAD']
TEXTOS = ['apertura', 'pregunta_presupuesto_objetivo_preferente', 'intro_audios', 'pregunta_presupuesto_con_audios', 'pase_a_llamada',
          'horarios_llamada', 'prefiere_chat', 'sin_presupuesto', 'confirmar_presupuesto', 'no_confirma_presupuesto', 'reviso_agenda']
FASES = ['objetivo', 'presupuesto', 'plazo', 'llamada', 'general']
errores = []


def error(msg):
    errores.append(msg)


def ruta(p):
    return p if os.path.isabs(p) else os.path.join(RAIZ, p)


def leer_secciones(md):
    partes = re.split(r'^## +(.+?)\s*$', md, flags=re.M)
    return {partes[i].strip(): partes[i + 1].strip() for i in range(1, len(partes) - 1, 2)}


def num(cfg, camino):
    v = cfg
    for k in camino.split('.'):
        v = v.get(k) if isinstance(v, dict) else None
    if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
        error(f'config: "{camino}" tiene que ser un número mayor a 0 (ahora: {v!r})')
        return 0
    return v


def txt(cfg, camino, opcional=False):
    v = cfg
    for k in camino.split('.'):
        v = v.get(k) if isinstance(v, dict) else None
    if not opcional and (not isinstance(v, str) or not v.strip() or 'MI-SUBDOMINIO' in v):
        error(f'config: falta "{camino}"')
        return ''
    return v or ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--negocio', default='negocio')
    ap.add_argument('--salida', default='dist/bot-ventas.json')
    ap.add_argument('--sin-n8n', action='store_true', help='no exigir IDs de credenciales ni tablas (solo para revisar)')
    a = ap.parse_args()

    cfg_path = ruta(a.config)
    if not os.path.exists(cfg_path):
        sys.exit(f'No existe {a.config}. Copiá config.example.json como config.json y completalo.')
    cfg = json.load(open(cfg_path, encoding='utf-8'))
    tpl = json.load(open(ruta('n8n/bot-ventas.plantilla.json'), encoding='utf-8'))
    skel = open(ruta('n8n/prompt_sistema.plantilla.md'), encoding='utf-8').read()
    ctx_md = open(ruta(os.path.join(a.negocio, 'contexto.md')), encoding='utf-8').read()
    T = json.load(open(ruta(os.path.join(a.negocio, 'textos.json')), encoding='utf-8'))

    # ---------- negocio ----------
    sec = leer_secciones(ctx_md)
    for s in SECCIONES:
        if not sec.get(s):
            error(f'contexto.md: falta la sección "## {s}"')
        elif 'COMPLETAR' in sec[s]:
            error(f'contexto.md: la sección "{s}" todavía dice COMPLETAR')
        elif '{{' in sec[s] or '}}' in sec[s]:
            error('contexto.md: la sección "' + s + '" tiene llaves dobles {{ }} (n8n las toma como código)')
    for k in TEXTOS:
        v = T.get(k)
        opcional = k in ('pregunta_presupuesto_objetivo_preferente',)
        if not isinstance(v, str) or (not v.strip() and not opcional) or 'COMPLETAR' in v:
            if k in ('intro_audios', 'pregunta_presupuesto_con_audios') and not any(x.get('salesbot_audios') for x in cfg.get('vendedores', [])):
                T[k] = v if isinstance(v, str) and 'COMPLETAR' not in v else ''
                continue
            error(f'textos.json: falta "{k}"')
    for k in TEXTOS:
        if '{nombre}' in str(T.get(k, '')):
            error(f'textos.json: "{k}" usa {{nombre}}, que solo funciona en los seguimientos')
    if '{asesor}' in str(T.get('reviso_agenda', '')):
        error('textos.json: "reviso_agenda" no puede usar {asesor} (va tal cual dentro del prompt)')
    if '{asesor}' not in T.get('apertura', ''):
        print('aviso: textos.json "apertura" no usa {asesor}: todos los vendedores van a decir lo mismo')
    S = T.get('seguimientos') or {}
    for f in FASES:
        lst = (S.get('cortos') or {}).get(f)
        if not isinstance(lst, list) or len(lst) != 3 or any(not isinstance(x, str) or not x.strip() or 'COMPLETAR' in x for x in lst):
            error(f'textos.json: seguimientos.cortos.{f} tiene que tener 3 textos completos')
    lar = S.get('largos')
    if not isinstance(lar, list) or len(lar) != 4 or any(not isinstance(x, str) or not x.strip() or 'COMPLETAR' in x for x in lar):
        error('textos.json: seguimientos.largos tiene que tener 4 textos completos')

    # ---------- config ----------
    emp, equipo = txt(cfg, 'empresa.nombre'), txt(cfg, 'empresa.equipo')
    zona, pais = txt(cfg, 'empresa.zona_horaria'), txt(cfg, 'empresa.pais_base')
    dominio = txt(cfg, 'kommo.dominio').replace('https://', '').strip('/')
    vend = [v for v in cfg.get('vendedores', []) if isinstance(v, dict)]
    if not vend:
        error('config: "vendedores" necesita al menos uno')
    for i, v in enumerate(vend):
        if not isinstance(v.get('id'), int) or v['id'] <= 0 or not str(v.get('nombre', '')).strip():
            error(f'config: vendedores[{i}] necesita id (número de usuario de Kommo) y nombre')
    sb = cfg.get('salesbots') or {}
    faltan_sb = [k for k in ['objetivo', 'presupuesto', 'llamada'] if not (isinstance(sb.get(k), int) and sb.get(k) > 0)]
    if faltan_sb:
        print('aviso: sin Salesbot para ' + ', '.join(faltan_sb) + ': esas preguntas salen como texto, sin botones')
    cal = cfg.get('calificacion') or {}
    num(cfg, 'calificacion.presupuesto_minimo')
    txt(cfg, 'calificacion.presupuesto_minimo_texto')
    seg = cfg.get('seguimientos') or {}
    modo = seg.get('modo', 'TEST')
    if modo not in ('TEST', 'PROD'):
        error('config: seguimientos.modo tiene que ser "TEST" o "PROD"')
    desde, hasta = int(seg.get('hora_desde', 9)), int(seg.get('hora_hasta', 22))
    pr = cfg.get('prueba') or {}
    tels = [re.sub(r'\D', '', str(t)) for t in pr.get('telefonos', []) if re.sub(r'\D', '', str(t))]
    abierto = bool(pr.get('abierto_a_todos'))
    if not abierto and not tels:
        print('aviso: prueba.telefonos está vacío y el bot no está abierto a todos: no va a responder a nadie')

    n8 = cfg.get('n8n') or {}
    creds = {}
    for clave, tok in [('kommo_oauth2', '__CRED_KOMMO_OAUTH2__'), ('kommo_token', '__CRED_KOMMO_TOKEN__'), ('deepseek', '__CRED_DEEPSEEK__'), ('openai', '__CRED_OPENAI__')]:
        c = (n8.get('credenciales') or {}).get(clave) or {}
        if not str(c.get('id', '')).strip() and not a.sin_n8n:
            error(f'config: falta n8n.credenciales.{clave}.id (ver CLAUDE.md, paso de credenciales)'
                  + (' — n8n no deja activar el flujo sin ella: la usa para transcribir notas de voz' if clave == 'openai' else ''))
        creds[tok] = {'id': str(c['id']), 'name': str(c.get('nombre') or clave)} if str(c.get('id', '')).strip() else None
    tablas = {}
    for clave, tok in [('followups', '__TABLA_FOLLOWUPS__'), ('historial', '__TABLA_HISTORIAL__'), ('round_robin', '__TABLA_ROUND_ROBIN__')]:
        v = str((n8.get('tablas') or {}).get(clave) or '')
        if not v and not a.sin_n8n:
            error(f'config: falta n8n.tablas.{clave} (python3 scripts/n8n.py tablas)')
        tablas[tok] = v or 'COMPLETAR_EN_N8N'
    webhook = str(n8.get('webhook_id') or '')
    webhook_nuevo = not webhook
    if webhook_nuevo:
        webhook = str(uuid.uuid4())
    for c in ['kommo.pipeline_id', 'kommo.etapas.contacto_inicial', 'kommo.etapas.calificado', 'kommo.etapas.seguimiento_pasivo',
              'kommo.campos.respuesta_ia', 'kommo.campos.objetivo', 'kommo.campos.presupuesto', 'kommo.campos.notas', 'kommo.campos.calificado']:
        num(cfg, c)

    # lo que va crudo al prompt no puede tener {{ }} (n8n lo evaluaría como código)
    for nombre_v, v in [('empresa.nombre', emp), ('empresa.equipo', equipo), ('calificacion.presupuesto_minimo_texto', cal.get('presupuesto_minimo_texto', '')),
                        ('textos.json reviso_agenda', T.get('reviso_agenda', ''))]:
        if '{{' in str(v) or '}}' in str(v):
            error(nombre_v + ' tiene llaves dobles {{ }} (n8n las toma como código)')
    # regla de Meta para plantillas: la variable no puede ir al principio ni al final
    for i, x in enumerate([y for f in FASES for y in ((S.get('cortos') or {}).get(f) or [])] + list(S.get('largos') or [])):
        x = str(x).strip()
        if x.startswith('{nombre}') or x.rstrip('?!. ').endswith('{nombre}'):
            print('aviso: un seguimiento empieza o termina con {nombre}; Meta no aprueba plantillas así: ' + x[:60])
    for k in ('regex_pregunta_presupuesto', 'regex_pregunta_objetivo', 'regex_objetivo_preferente'):
        try:
            re.compile(cal.get(k) or '')
        except re.error as e:
            error(f'config: calificacion.{k} no es una expresión regular válida ({e})')
    if not (cal.get('regex_pregunta_presupuesto') or '').strip():
        error('config: falta calificacion.regex_pregunta_presupuesto (palabras con las que el bot pregunta el presupuesto, ej. "presupuesto|cuánto")')

    if errores:
        print('\nNo se armó el flujo. Faltan datos:')
        for e in errores:
            print('  -', e)
        sys.exit(1)

    if webhook_nuevo:
        n8['webhook_id'] = webhook
        cfg['n8n'] = n8
        json.dump(cfg, open(cfg_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f'webhook_id nuevo guardado en {a.config}: {webhook}')

    # ---------- prompt ----------
    presupuesto_txt = cal['presupuesto_minimo_texto']
    p = skel
    for s in SECCIONES:
        p = p.replace('[[' + s + ']]', sec[s])
    rep_p = {'[[EMPRESA]]': emp, '[[EMPRESA_MAYUS]]': emp.upper(), '[[EQUIPO_JSON]]': json.dumps(equipo, ensure_ascii=False),
             '[[ZONA_HORARIA]]': zona, '[[ZONA_HORARIA_JSON]]': json.dumps(zona), '[[PRESUPUESTO_MINIMO_TXT]]': presupuesto_txt,
             '[[TXT_REVISO_AGENDA]]': T['reviso_agenda']}
    for k, v in rep_p.items():
        p = p.replace(k, v)
    if '[[' in p:
        sys.exit('prompt: quedó un marcador [[...]] sin reemplazar: ' + re.search(r'\[\[[^\]]*\]\]', p).group(0))

    # ---------- marcadores del flujo ----------
    J = lambda x: json.dumps(x, ensure_ascii=False)
    et, ca = cfg['kommo']['etapas'], cfg['kommo']['campos']
    crudos = {
        '__KOMMO_DOMINIO__': dominio, '__NOMBRE_FLUJO__': cfg.get('nombre_flujo') or 'Bot de ventas - Kommo',
        '__PIPELINE_ID__': str(num(cfg, 'kommo.pipeline_id')),
        '__ETAPA_CONTACTO_INICIAL__': str(num(cfg, 'kommo.etapas.contacto_inicial')),
        '__ETAPA_CALIFICADO__': str(num(cfg, 'kommo.etapas.calificado')),
        '__ETAPA_SEGUIMIENTO_PASIVO__': str(num(cfg, 'kommo.etapas.seguimiento_pasivo')),
        '__CAMPO_RESPUESTA_IA__': str(num(cfg, 'kommo.campos.respuesta_ia')), '__CAMPO_OBJETIVO__': str(num(cfg, 'kommo.campos.objetivo')),
        '__CAMPO_PRESUPUESTO__': str(num(cfg, 'kommo.campos.presupuesto')), '__CAMPO_NOTAS__': str(num(cfg, 'kommo.campos.notas')),
        '__CAMPO_CALIFICADO__': str(num(cfg, 'kommo.campos.calificado')),
        '__WEBHOOK_ID__': webhook, '__PRESUPUESTO_MINIMO__': str(cal['presupuesto_minimo']),
        '__HORA_DESDE__': str(desde), '__HORA_HASTA__': str(hasta),
        '__CRON_SEGUIMIENTOS__': (f'* {desde}-{hasta - 1} * * *' if modo == 'TEST' else f'*/15 {desde}-{hasta - 1} * * *'),
        '__PROMPT_SISTEMA__': p,
        **tablas,
    }
    if errores:
        sys.exit('\n'.join(errores))
    textos_fijos = {k: T.get(k, '') for k in TEXTOS}
    jsons = {
        '__TEXTOS_FIJOS__': J(textos_fijos), '__TEXTOS_SEGUIMIENTO__': J({'cortos': S['cortos'], 'largos': S['largos']}),
        '__TXT_EQUIPO__': J(equipo), '__TXT_REVISO_AGENDA__': J(T['reviso_agenda']), '__PAIS_BASE__': J(pais), '__ZONA_HORARIA__': J(zona),
        '__MAPA_VENDEDORES__': J({str(v['id']): v['nombre'] for v in vend}),
        '__LISTA_VENDEDORES__': J([{'id': v['id'], 'name': v['nombre']} for v in vend]),
        '__IDS_VENDEDORES__': J([v['id'] for v in vend]),
        '__MAPA_AUDIOS_SALESBOT__': J({str(v['id']): v['salesbot_audios'] for v in vend if v.get('salesbot_audios')}),
        '__MAPA_BOTONES_SALESBOT__': J({k: v for k, v in sb.items() if isinstance(v, int) and v > 0}),
        '__ETIQUETAS_BOTONES__': J({str(k).lower(): v for k, v in (cal.get('etiquetas_botones') or {}).items()}),
        '__ETIQUETAS_PRESUPUESTO_BAJO__': J([str(x).lower() for x in cal.get('etiquetas_presupuesto_bajo') or []]),
        '__ETIQUETAS_PRESUPUESTO_OK__': J([str(x).lower() for x in cal.get('etiquetas_presupuesto_ok') or []]),
        '__ETIQUETA_PREFIERO_CHAT__': J(str(cal.get('etiqueta_prefiero_chat') or '').lower()),
        '__TELEFONOS_PRUEBA__': J(tels), '__BOT_ABIERTO__': J(abierto), '__MODO_SEGUIMIENTOS__': J(modo),
        '__REGEX_OBJETIVO_PREFERENTE__': 'new RegExp(' + J(cal.get('regex_objetivo_preferente') or '(?!)') + ', \'i\')',
        '__REGEX_PREGUNTA_PRESUPUESTO__': 'new RegExp(' + J(cal.get('regex_pregunta_presupuesto')) + ', \'i\')',
        '__REGEX_PREGUNTA_OBJETIVO__': 'new RegExp(' + J(cal.get('regex_pregunta_objetivo') or '(?!)') + ', \'i\')',
        '__PLAZO_ANTES_DE_LLAMADA__': J(bool(cal.get('plazo_antes_de_llamada', True))),
        '__SOLO_EMBUDO_DEL_BOT__': J(bool((cfg.get('alcance') or {}).get('solo_embudo_del_bot', True))),
        '__QUITAR_SIGNOS__': J(bool((cfg.get('estilo') or {}).get('quitar_signos_apertura_y_punto_final', True))),
    }

    def sustituir(x):
        if isinstance(x, dict):
            return {k: sustituir(v) for k, v in x.items()}
        if isinstance(x, list):
            return [sustituir(v) for v in x]
        if isinstance(x, str):
            for k in sorted(jsons, key=len, reverse=True):
                x = x.replace(k, jsons[k])
            for k in sorted(crudos, key=len, reverse=True):
                x = x.replace(k, crudos[k])
        return x

    for n in tpl['nodes']:
        if n.get('credentials'):
            n['credentials'] = {t: creds[c['id']] for t, c in n['credentials'].items() if creds[c['id']]}
            if not n['credentials']:
                del n['credentials']
    flujo = sustituir(tpl)
    flujo['settings']['timezone'] = zona

    salida_txt = json.dumps(flujo, ensure_ascii=False, indent=1)
    resto = sorted(set(re.findall(r'__[A-Z][A-Z0-9_]*__', salida_txt)))
    if resto:
        sys.exit('Quedaron marcadores sin reemplazar: ' + ', '.join(resto))
    sospechoso = re.search(r'eyJ[A-Za-z0-9_-]{20,}|\bsk-[A-Za-z0-9]{16,}|-----BEGIN|Bearer [A-Za-z0-9._-]{20,}', salida_txt)
    if sospechoso:
        sys.exit('La salida tiene algo que parece una clave. No se escribe. Revisá config/negocio: ' + sospechoso.group(0)[:12] + '...')

    # chequeo de sintaxis de los nodos de código (si hay node instalado)
    if shutil.which('node'):
        with tempfile.TemporaryDirectory() as d:
            for n in flujo['nodes']:
                code = (n.get('parameters') or {}).get('jsCode')
                if not code:
                    continue
                f = os.path.join(d, 'n.js')
                open(f, 'w', encoding='utf-8').write('async function nodo($, $input, $json, $now, $items) {\n' + code + '\n}\n')
                r = subprocess.run(['node', '--check', f], capture_output=True, text=True)
                if r.returncode != 0:
                    sys.exit(f'Error de sintaxis en el nodo "{n["name"]}":\n{r.stderr[-600:]}')
    else:
        print('aviso: no hay node instalado, no se revisó la sintaxis de los nodos de código')

    out = ruta(a.salida)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(salida_txt)
    print(f'OK: {a.salida} ({len(flujo["nodes"])} nodos, seguimientos en modo {modo}, '
          f'{"abierto a todos" if abierto else str(len(tels)) + " teléfono(s) de prueba"})')
    print(f'Webhook para Kommo (cuando lo importes): https://TU-N8N/webhook/{webhook}')


if __name__ == '__main__':
    main()
