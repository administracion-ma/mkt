# Kit: bot de ventas de Kommo en n8n

Esta carpeta replica en otro Kommo el bot de ventas que corre en Coinbox. El bot:
- responde dudas generales;
- califica al lead (objetivo, capital, plazo);
- cuando califica, pide horarios para una llamada y le deja una tarea al vendedor;
- mueve el lead de etapa;
- hace seguimientos si el cliente deja de contestar.

Lo arma un flujo de n8n a partir de una plantilla. Vos completás datos y textos, y los scripts lo arman, lo importan y lo prueban.

## Reglas (no negociables)

1. **Ninguna clave en archivos.** Ni en esta carpeta, ni en commits, ni en el chat.
   - Las claves van como variables de entorno (`N8N_URL`, `N8N_API_KEY`, `KOMMO_DOMINIO`, `KOMMO_TOKEN`) o las inyecta el proxy del entorno.
   - En n8n, las claves viven en sus credenciales. `config.json` solo guarda IDs.
   - Si el usuario pega una clave en el chat, decile que la rote y usá el método de credenciales del entorno.
2. **No toques un Kommo real sin preguntar.** Leer está bien. Antes de crear campos o webhooks, mover leads o mandar mensajes en una cuenta que no sea de prueba, pedí confirmación explícita.
3. **El bot arranca apagado y restringido.**
   - `prueba.abierto_a_todos = false`: solo responde a `prueba.telefonos`.
   - Seguimientos en `TEST`: 1 por minuto.
   - Abrirlo a todos es el último paso y lo decide el usuario.
4. **No edites `n8n/bot-ventas.plantilla.json` a mano** para cambiar datos de un negocio. Los datos van en `config.json` y `negocio/`. Tocá la plantilla solo para cambiar la lógica, y después volvé a correr `armar.py`.

## Qué hay en la carpeta

| Archivo | Para qué |
|---|---|
| `config.example.json` | Molde de `config.json`: IDs de Kommo, vendedores, Salesbots, mínimos, IDs de credenciales y tablas de n8n |
| `negocio/contexto.md` | Tono, preguntas frecuentes, productos, calificación, criterio de etapas. Se reescribe por cada Kommo |
| `negocio/textos.json` | Textos fijos: saludo, pase a llamada, "reviso agenda", los 19 seguimientos |
| `ejemplo-coinbox/` | Los tres archivos completos de Coinbox, como referencia |
| `mapa-kommo.md` | Etapas, campos, etiquetas, Salesbots y webhook que espera el bot |
| `n8n/bot-ventas.plantilla.json` | El flujo, con marcadores `__ASI__` en lugar de los datos |
| `n8n/prompt_sistema.plantilla.md` | Esqueleto del prompt; `armar.py` lo completa con `contexto.md` |
| `n8n/tablas.json` | Esquema de las 3 tablas de n8n |
| `scripts/kommo_relevar.py` | Lee el Kommo y lista embudos, etapas, campos y usuarios con sus IDs (solo lectura) |
| `scripts/armar.py` | Valida todo y genera `dist/bot-ventas.json` |
| `scripts/n8n.py` | Crea tablas, importa, activa y desactiva el flujo, y lista ejecuciones |

`config.json` y `dist/` están en `.gitignore`: son de cada instalación.

## Pasos, en este orden

### 1. Preguntar al usuario
- Qué Kommo es (subdominio) y **si es una cuenta de prueba o real**.
- Qué n8n se usa (URL). ¿Ya hay otro bot ahí? Si hay, usar `n8n.prefijo_tablas`.
- Quiénes son los vendedores.
- Desde qué teléfono va a probar.
- **Qué tiene que hacer el bot.** El flujo está hecho para *vender calificando*: objetivo, presupuesto ("capital" en el flujo) y plazo, y después propone una llamada. Si el bot tiene que hacer otra cosa (soporte, cobranzas, atención a clientes actuales), avisá que hay que cambiar la lógica (ver "Cambiar la lógica" al final) y acordá el alcance antes de seguir. El nombre de la empresa no dice nada: preguntá.

### 2. Accesos (sin claves en archivos)
- **Kommo:** el usuario crea una integración privada y te da acceso al token.
  - En Claude Code en la nube: pedilo con `request_credential` para el host `SUBDOMINIO.kommo.com` y usá `KOMMO_TOKEN=proxy-injected`.
  - En local: el usuario lo exporta como variable de entorno.
- **n8n:** clave de API (Settings > n8n API).
  - En la nube: `request_credential` para el host de n8n, con encabezado `X-N8N-API-KEY`, y `N8N_API_KEY=proxy-injected`.
- Comprobá ambos:
  ```
  export KOMMO_DOMINIO=sub.kommo.com KOMMO_TOKEN=... N8N_URL=https://xxx.app.n8n.cloud N8N_API_KEY=...
  python3 scripts/kommo_relevar.py
  python3 scripts/n8n.py probar
  ```

### 3. Kommo: relevar y completar `config.json`
```
cp config.example.json config.json
python3 scripts/kommo_relevar.py
```
- Con la salida, completá `kommo.dominio`, `pipeline_id`, `etapas`, `campos` y `vendedores`. Leé `mapa-kommo.md` para saber qué es cada cosa.
- Si faltan etapas o campos, proponé crearlos. En una cuenta real, **preguntá antes**. Campos: `POST /api/v4/leads/custom_fields`. Etapas: a mano en Kommo.
- **Salesbots:** los arma el usuario en Kommo (`mapa-kommo.md` explica cómo) y te pasa sus IDs. Sin Salesbots el bot funciona igual, con preguntas en texto.
- Completá `calificacion` y `estilo`. Qué es cada campo: `mapa-kommo.md`, sección Calificación.
- `prueba.telefonos` = los últimos 10 dígitos del teléfono de prueba del usuario.

### 4. n8n: credenciales y tablas
- El usuario crea en n8n las 4 credenciales (tabla en `mapa-kommo.md`) y te pasa los IDs, que salen de la URL de cada una. Van en `n8n.credenciales.*.id`. Los secretos quedan en n8n.
- Crear las tablas (guarda los IDs en `config.json`):
  ```
  python3 scripts/n8n.py tablas
  ```

### 5. Negocio: `negocio/contexto.md` y `negocio/textos.json`
- Escribilos **con el usuario**. Usá como modelo `ejemplo-coinbox/`, pero no copies datos de Coinbox.
- Si hay chats reales disponibles, sacá de ahí los ejemplos de tono (sección TONO Y ESTILO).
- Mantené los títulos `## ...` y las claves del JSON. `{asesor}` y `{nombre}` se reemplazan solos.
- En los seguimientos, `{nombre}` no puede ir ni al principio ni al final del texto: es una regla de Meta para plantillas.

### 6. Armar e importar (apagado)
```
python3 scripts/armar.py            # lista lo que falta; la 1.ª vez guarda n8n.webhook_id en config.json
python3 scripts/n8n.py importar     # lo sube apagado y muestra la URL del webhook
python3 scripts/n8n.py activar
```
Si `activar` falla, n8n dice qué nodo tiene problemas (por ejemplo, una credencial). Corregí `config.json`, armá e importá de nuevo.

### 7. Conectar el webhook de Kommo
- En Kommo: Ajustes > Integraciones > Webhooks, evento `add_message`, URL `https://TU-N8N/webhook/<n8n.webhook_id>`.
- O por API: `POST /api/v4/webhooks`. **Preguntá antes si el Kommo es real.**
- Mientras `prueba.abierto_a_todos` sea `false`, el bot ignora a todos menos a los teléfonos de prueba.

### 8. Probar antes de prender (con el usuario, desde el teléfono de prueba)
1. Mandar `#reset` y después `Hola`. Tiene que llegar el saludo (`textos.apertura`) con los botones de objetivo.
2. Contestar objetivo → capital → plazo. Revisar que pregunte de a una cosa y en el tono pedido.
3. Capital menor al mínimo: tiene que pasar a Perdido con `descartado_capital`.
4. Calificar y proponer un horario. Tiene que pasar todo esto:
   - responde `textos.reviso_agenda`;
   - crea una tarea "AGENDAR LLAMADA";
   - pasa a `etapas.calificado`;
   - pone `stop_ai` y deja de hablar.
5. Seguimientos: con `#reset`, avanzar hasta una fase y no contestar. En modo TEST llega uno por minuto, con el texto de esa fase. Contestar corta la secuencia. Probá cada fase: objetivo, capital, plazo, llamada, general.
6. Que un vendedor escriba en el chat: el bot tiene que pausarse (`stop_ai`).
7. Mirá `python3 scripts/n8n.py ejecuciones 20`: todas en `success`. Si hay `error`, abrí esa ejecución en n8n.

### 9. Producción (solo cuando el usuario lo pida)
- `seguimientos.modo = "PROD"`: 1 h, 5 h, ~22 h, día 2, 5, 10 y 20. El revisor pasa a correr cada 15 minutos.
- `prueba.abierto_a_todos = true`.
- Correr `armar.py`, `n8n.py importar` y `n8n.py activar`.
- Recordale al usuario que los seguimientos 4 a 7 caen fuera de la ventana de 24 h de WhatsApp. Ahí solo se puede mandar una plantilla aprobada por Meta. Hasta conectar plantillas, el flujo crea una tarea al vendedor en vez de escribir.

## Problemas comunes

| Síntoma | Causa probable |
|---|---|
| No responde nada | El webhook no existe o apunta a otra URL; el flujo está apagado; el teléfono no está en `prueba.telefonos`; el lead tiene `stop_ai` |
| Responde dos veces o "se vuelve loco" | Hay dos webhooks `add_message` apuntando a n8n (Kommo manda cada mensaje a todos). El filtro "¿Mensaje reciente?" descarta reintentos de más de 10 minutos |
| `activar` dice "Missing required credential" | Falta un ID de credencial en `config.json`, o esa credencial no es del mismo usuario de n8n |
| `importar` dice "credentials that are not shared with you" | El ID de credencial es de otra cuenta o proyecto de n8n |
| No hay botones | Falta el Salesbot en `salesbots`, o falla y el flujo cae a texto (normal) |
| Los seguimientos no salen | Lead fuera de `pipeline_id`, lead con `stop_ai`, fuera del horario (`hora_desde`/`hora_hasta`) o ventana de 24 h cerrada (en PROD) |
| Se agotaron las ejecuciones de n8n | En TEST el revisor corre cada minuto. Pasá a PROD (cada 15 min) cuando termines de probar |

## Cambiar la lógica

- La plantilla es el flujo de Coinbox con los datos sacados.
- Los nodos con lógica de negocio son:
  - "Audios: Ajustar respuesta": textos fijos, botones y capital; reconoce pedidos de llamada con frases en español;
  - "Hist: Armar contexto": historial y país por teléfono (lista de prefijos);
  - "Cita: Evaluar disponibilidad": tarea de agenda;
  - "Encuesta: Preparar campos": qué datos se guardan en el lead;
  - "FU: Iniciar secuencia": fase del chat (columna `fase`, con expresiones en español);
  - "FU: Evaluar secuencias" y "FU: Texto del seguimiento": seguimientos;
  - "Mensajes: Partes": cómo se corta la respuesta en mensajes;
  - el prompt.
- Los botones solo se usan en objetivo, presupuesto, llamada y confirmar. Para sumar plazo, agregalo a la lista `k` de "Audios".
- Las tres preguntas de calificación (objetivo, presupuesto, plazo) están en el prompt, en el parser de salida y en "Audios"; cambiarlas implica tocar los tres.
- Después de cualquier cambio: `armar.py` (revisa la sintaxis de todos los nodos de código), `importar` y probar de nuevo con el paso 8.
