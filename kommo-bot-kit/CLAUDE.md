# Kit: bot de ventas para Kommo + n8n (cualquier negocio)

Guía para armar **desde cero** un bot de ventas por WhatsApp que corre en n8n y trabaja sobre Kommo, y dejarlo funcionando en producción. Sirve para cualquier negocio que venda por chat y cierre con una llamada o reunión.

## Qué hace el bot

- Responde las dudas generales con la información del negocio.
- Califica al lead con tres datos, de a una pregunta por vez:
  - **objetivo:** qué busca;
  - **presupuesto:** cuánto piensa invertir;
  - **plazo:** para cuándo lo quiere.
- Si califica, pide días y horarios para una llamada. Le contesta "reviso agenda y te confirmo", deja una tarea **AGENDAR LLAMADA** al vendedor, pasa el lead a Calificado y se calla.
- Si no llega al presupuesto mínimo, se despide con respeto y pasa el lead a Perdido. Si después corrige, lo reabre.
- Si escribe un vendedor en el chat, se pausa en ese lead (etiqueta `stop_ai`).
- Si el cliente manda varios mensajes seguidos, espera 8 segundos y los responde todos juntos en una sola respuesta.
- Si el cliente deja de contestar, manda 7 seguimientos cada vez más espaciados: 1 h, 5 h, ~22 h, día 2, 5, 10 y 20. El texto depende de en qué parte quedó el chat. Después pasa el lead a Seguimiento pasivo.
- Habla en nombre del vendedor asignado, reparte los leads nuevos entre los vendedores y transcribe las notas de voz.

## Cómo está armado

```
WhatsApp → Kommo → webhook add_message → n8n (flujo "bot-ventas") → IA (DeepSeek) → respuesta por API de Kommo
                                            ├─ tablas de n8n: historial, seguimientos, reparto
                                            └─ cada 15 min: revisa seguimientos pendientes
```

Esta carpeta trae el flujo como plantilla con marcadores. Vos completás tres archivos y los scripts arman, importan y prueban:

| Archivo | Quién lo completa | Qué tiene |
|---|---|---|
| `config.json` (copia de `config.example.json`) | Vos, con `kommo_relevar.py` y `kommo_preparar.py` | IDs de Kommo (embudo, etapas, campos, vendedores, Salesbots), presupuesto mínimo, IDs de credenciales y tablas de n8n, teléfonos de prueba |
| `negocio/contexto.md` | Vos, con el dueño (`negocio/CUESTIONARIO.md`) | Tono, preguntas frecuentes, productos, calificación. Va dentro del prompt |
| `negocio/textos.json` | Vos, con el dueño | Textos fijos: saludo, pase a llamada, "reviso agenda", 19 seguimientos |

Referencias:
- `ejemplo/`: un negocio **ficticio** (Solarix, paneles solares) con los tres archivos completos;
- `mapa-kommo.md`: qué es cada cosa en Kommo y en n8n.

Scripts (solo Python 3, sin dependencias):

| Script | Qué hace |
|---|---|
| `scripts/kommo_relevar.py` | Lista embudos, etapas, campos y usuarios del Kommo. Solo lectura |
| `scripts/kommo_preparar.py` | Crea embudo, campos y webhook. Sin `--aplicar` solo muestra lo que haría |
| `scripts/armar.py` | Valida todo y genera `dist/bot-ventas.json`. Frena si falta un dato, si queda algo sin completar o si ve algo parecido a una clave |
| `scripts/n8n.py` | Prueba la conexión, crea tablas, importa, activa y desactiva el flujo, y lista ejecuciones |

`config.json` y `dist/` están en `.gitignore`: son de cada instalación.

## Reglas (no negociables)

1. **Ninguna clave en archivos, commits ni chat.**
   - Las claves van como variables de entorno (`KOMMO_DOMINIO`, `KOMMO_TOKEN`, `N8N_URL`, `N8N_API_KEY`) o las inyecta el proxy del entorno.
   - En n8n viven en sus credenciales. `config.json` solo guarda IDs.
   - Si alguien pega una clave en el chat, pedile que la rote.
2. **No escribas en un Kommo real sin preguntar.** Leer está bien. Crear campos, embudos o webhooks, mover leads o mandar mensajes: con confirmación explícita del dueño. Los scripts que escriben piden `--aplicar`.
3. **El bot arranca restringido.**
   - `prueba.abierto_a_todos = false`: solo responde a `prueba.telefonos`.
   - Seguimientos en `TEST`: 1 por minuto.
   - Abrirlo a todos es el último paso y lo decide el dueño.
4. **Un bot por cuenta de Kommo.** Si ya hay otro bot respondiendo (otro webhook `add_message`, un Salesbot de bienvenida automático), se pisan. Revisalo antes de prender.
5. **Datos del negocio en `config.json` y `negocio/`, no en la plantilla.** `n8n/bot-ventas.plantilla.json` se toca solo para cambiar la lógica (ver "Cambiar la lógica").

## Paso 0. Cuentas que hacen falta (el dueño)

| Qué | Para qué | Nota |
|---|---|---|
| **Kommo** con WhatsApp Business conectado (API oficial) | El CRM y el canal | Si se quiere detectar cuando un vendedor responde desde el celular, hace falta poder leer mensajes por API (en algunas cuentas es un complemento pago) |
| **n8n** (Cloud o propio) | Donde corre el bot | En producción: ~1 ejecución por cada mensaje del chat (entrante o saliente) + 96 por día del revisor de seguimientos. En modo TEST el revisor corre cada minuto (~800 por día): no lo dejes así |
| **API de DeepSeek** | El modelo que escribe | Se puede cambiar por otro modelo de chat de n8n (OpenAI, Anthropic…) en el nodo "DeepSeek Chat Model" |
| **API de OpenAI** | Transcribir notas de voz | n8n no deja activar el flujo sin esta credencial |
| Un **teléfono de prueba** | Probar sin molestar clientes | Cualquier WhatsApp que no sea el de la empresa |

## Paso 1. Entender el negocio

- Charlá con el dueño usando `negocio/CUESTIONARIO.md`.
- Confirmá que encaja: venta por chat → calificar con objetivo, presupuesto y plazo → llamada o reunión.
- Si el bot tiene que hacer otra cosa (soporte, cobranzas, atención a clientes actuales), avisá que hay que cambiar la lógica y acordá el alcance antes de seguir.
- Preguntá también:
  - qué subdominio de Kommo es y **si es una cuenta de prueba o real**;
  - qué n8n se usa y si ya corre otro bot ahí (en ese caso, `n8n.prefijo_tablas`);
  - quiénes son los vendedores;
  - desde qué teléfono se va a probar.

## Paso 2. Accesos (sin claves en archivos)

- **Kommo:** el dueño crea una integración privada (Ajustes > Integraciones > Crear integración).
  - Como Redirect URI puede poner ya `https://TU-N8N/rest/oauth2-credential/callback`. Si en el paso 4 n8n muestra otra, se edita después.
  - El token de larga duración se pasa así:
  - en Claude Code en la nube: `request_credential` para el host `SUBDOMINIO.kommo.com`, y `KOMMO_TOKEN=proxy-injected`;
  - en local: el dueño exporta la variable en su terminal.
- **n8n:** clave de API (Settings > n8n API):
  - en la nube: `request_credential` para el host de n8n con encabezado `X-N8N-API-KEY`, y `N8N_API_KEY=proxy-injected`.
- Comprobá:
  ```
  export KOMMO_DOMINIO=sub.kommo.com KOMMO_TOKEN=... N8N_URL=https://xxx.app.n8n.cloud N8N_API_KEY=...
  python3 scripts/kommo_relevar.py
  python3 scripts/n8n.py probar
  ```

## Paso 3. Kommo: embudo, campos y `config.json`

```
cp config.example.json config.json
python3 scripts/kommo_relevar.py              # qué hay
python3 scripts/kommo_preparar.py embudo      # muestra qué crearía (solo si config no tiene embudo)
python3 scripts/kommo_preparar.py campos      # reutiliza campos por nombre y muestra cuáles crearía
```

- Con permiso del dueño, repetí los comandos con `--aplicar`.
- Si el negocio ya tiene un embudo, usalo y poné sus IDs a mano.
- Completá el resto de `config.json` (detalle de cada campo en `mapa-kommo.md`):
  - `empresa`;
  - `vendedores` (IDs de usuario de `kommo_relevar.py`);
  - `calificacion` y `estilo`;
  - `seguimientos.hora_desde` y `hora_hasta`;
  - `prueba.telefonos`: los últimos 10 dígitos.
- **Que los leads de WhatsApp entren al embudo del bot.** En Kommo, abrí el embudo y, en la primera columna (leads entrantes), revisá las fuentes. Ahí tiene que estar el número de WhatsApp. Si entra a otro embudo, cambialo ahí. La pantalla exacta varía según la versión de Kommo: si no la encontrás, pedile al dueño que te muestre dónde entran hoy los chats nuevos.
- **Que no haya otro bot respondiendo.** En el mismo embudo, mirá las automatizaciones de la primera etapa (Salesbots o mensajes automáticos de bienvenida) y en Ajustes > Salesbot. Lo que responda solo a los chats nuevos hay que apagarlo antes de prender el bot.
- **Clientes actuales:** con `alcance.solo_embudo_del_bot = true`, el bot ignora leads de otros embudos y clientes ganados.
- **Salesbots (botones):** los arma el dueño en Kommo siguiendo `mapa-kommo.md`, y te pasa los IDs. Son opcionales: sin ellos, las preguntas salen como texto.

## Paso 4. n8n: credenciales y tablas

- El dueño crea en n8n las 4 credenciales: OAuth2 de Kommo, token de Kommo, DeepSeek y OpenAI. Cómo cargar cada una: `mapa-kommo.md`.
- Te pasa los IDs, que salen de la URL de cada credencial. Van en `n8n.credenciales.*.id`; los secretos quedan en n8n.
- Crear las tablas (guarda los IDs en `config.json`):
  ```
  python3 scripts/n8n.py tablas
  ```

## Paso 5. Negocio: `negocio/contexto.md` y `negocio/textos.json`

- Escribilos con las respuestas del cuestionario. El formato está en `ejemplo/`; **no copies sus datos**, son ficticios.
- Para el tono, lo que más sirve son 5 a 10 respuestas reales del mejor vendedor (sección TONO Y ESTILO).
- Mantené los títulos `## ...` y las claves del JSON.
- `{asesor}` (nombre del vendedor) funciona en todos los textos fijos salvo `reviso_agenda`. `{nombre}` (nombre del cliente) funciona solo en los seguimientos. `armar.py` avisa si están mal usados.
- Para revisar esta parte antes de tener n8n listo: `python3 scripts/armar.py --sin-n8n`.
- `{nombre}` nunca va al principio ni al final de un seguimiento (regla de Meta). `armar.py` avisa.

## Paso 6. Armar, importar y activar

```
python3 scripts/armar.py            # lista lo que falta; la 1.ª vez guarda n8n.webhook_id en config.json
python3 scripts/n8n.py importar     # lo sube apagado y muestra la URL del webhook
python3 scripts/n8n.py activar
```

Si `activar` falla, n8n dice qué nodo tiene problemas (casi siempre una credencial). Corregí `config.json`, armá e importá de nuevo: `importar` actualiza el mismo flujo.

## Paso 7. Conectar Kommo con n8n

```
python3 scripts/kommo_preparar.py webhook https://TU-N8N/webhook/<n8n.webhook_id>             # muestra
python3 scripts/kommo_preparar.py webhook https://TU-N8N/webhook/<n8n.webhook_id> --aplicar   # crea (con permiso)
```

Desde ese momento el bot responde, pero solo a `prueba.telefonos`.

## Paso 8. Probar (con el dueño, desde el teléfono de prueba)

| # | Prueba | Qué tiene que pasar |
|---|---|---|
| 1 | Mandar `#reset` y después `Hola` | Llega `textos.apertura` (y los botones de objetivo, si hay Salesbot) |
| 2 | Contestar objetivo → presupuesto → plazo | Pregunta de a una cosa, en el tono pedido, sin inventar precios |
| 3 | Preguntar algo de `CÓMO FUNCIONA LA EMPRESA` | Responde corto y vuelve a la pregunta pendiente |
| 4 | Presupuesto menor al mínimo | Despedida y lead en Perdido con `descartado_presupuesto` |
| 5 | Calificar y proponer un horario | Responde `textos.reviso_agenda`, crea la tarea AGENDAR LLAMADA, pasa a Calificado y pone `stop_ai` |
| 6 | Avanzar hasta una fase y no contestar | En TEST llega un seguimiento por minuto con el texto de esa fase. Contestar corta la secuencia. Probá cada fase: objetivo, presupuesto, plazo, llamada, general |
| 7 | Que un vendedor escriba en el chat | El bot se pausa (`stop_ai`) |
| 7b | Mandar 3 mensajes seguidos, rápido | Una sola respuesta que contesta los 3. **No** tiene que aparecer `stop_ai` |
| 8 | Mandar una nota de voz | La entiende y responde |
| 9 | `python3 scripts/n8n.py ejecuciones 30` | Todas en `success`. Si hay `error`, abrí esa ejecución en n8n y mirá el nodo en rojo |

Anotá lo que no guste del tono o de los textos, ajustá `negocio/`, y repetí `armar.py` + `importar`.

En modo TEST todo pasa en minutos, así que nunca se cierra la ventana de 24 h de WhatsApp. El caso "ventana cerrada → tarea al vendedor" recién se ve en producción. Revisalo en los primeros días.

## Paso 9. Producción (solo cuando el dueño lo pida)

1. En `config.json`: `seguimientos.modo = "PROD"` (el revisor pasa a cada 15 min) y `prueba.abierto_a_todos = true`.
2. Correr `armar.py`, `n8n.py importar` y `n8n.py activar`.
3. Revisar las primeras conversaciones reales con el dueño durante uno o dos días: `n8n.py ejecuciones` y los chats en Kommo.
4. **Plantillas de WhatsApp.** Pasadas 24 h del último mensaje del cliente, WhatsApp solo permite mandar plantillas aprobadas por Meta. Los seguimientos 4 a 7 (días 2 a 20) caen ahí. Hoy, cuando la ventana está cerrada, el flujo **crea una tarea al vendedor en vez de escribir**. Para que salgan solos:
   - Crear las plantillas en Kommo (Ajustes > Plantillas, tipo WhatsApp), una por cada texto de `seguimientos.largos`:
     - categoría Marketing;
     - idioma el del negocio;
     - el nombre del cliente como variable `{{1}}` en el lugar de `{nombre}`;
     - el nombre del vendedor fijo (una plantilla por vendedor) o como segunda variable `{{2}}`.
     También se pueden crear por la API de Kommo (`/api/v4/chats/templates`, `type: "waba"`), pero el alta por API no está probada en el kit.
   - Esperar la aprobación de Meta.
   - Armar un Salesbot por plantilla y cambiar la rama de escalado de "FU: Acción" para que lo dispare. **Esta parte no está armada ni probada en el kit.**
   - Las plantillas de marketing cuestan por mensaje (tarifa de Meta según país). Calculá el costo con el dueño.

## Mantenimiento

- **Cambiar precios, textos o tono:** editar `negocio/`, después `armar.py` + `n8n.py importar`. No hace falta desactivar.
- **Pausar el bot en un chat:** poner la etiqueta `stop_ai` al lead. Para reactivarlo, sacarla.
- **Apagar todo:** `python3 scripts/n8n.py desactivar`.
- **Sumar un vendedor:** agregarlo a `vendedores` y volver a armar e importar.

## Problemas comunes

| Síntoma | Causa probable |
|---|---|
| No responde nada | No existe el webhook o apunta a otra URL; el flujo está apagado; el teléfono no está en `prueba.telefonos` (últimos 10 dígitos); el lead tiene `stop_ai` |
| Responde dos veces, o él y otro bot | Dos webhooks `add_message` hacia n8n, o un Salesbot automático de Kommo respondiendo también |
| Mensajes viejos que "aparecen" de golpe | Reintentos de Kommo después de una caída de n8n. El filtro "¿Mensaje reciente?" descarta los de más de 10 minutos |
| `activar`: "Missing required credential" | Falta el ID de una credencial en `config.json` (la de OpenAI es obligatoria) |
| `importar`: "credentials that are not shared with you" | Ese ID de credencial es de otra cuenta o proyecto de n8n |
| No hay botones | Falta el Salesbot en `salesbots`, o el Salesbot falla y el flujo manda texto (normal) |
| No salen seguimientos | Lead fuera de `pipeline_id`; lead con `stop_ai`; fuera de `hora_desde`/`hora_hasta`; o en PROD, ventana de 24 h cerrada (crea tarea) |
| Se agotan las ejecuciones de n8n | Quedó en modo TEST: el revisor corre cada minuto |
| El bot inventa datos | Falta esa información en `contexto.md`, o hay que agregar la regla "no inventes X" en la sección que corresponda |

## Cambiar la lógica

La plantilla es un flujo de n8n común. Los nodos con lógica de negocio son:

| Nodo | Qué decide |
|---|---|
| "Respuesta: Ajustar" | Textos fijos, botones, presupuesto mínimo y pase a llamada. Reconoce pedidos de llamada con frases en español |
| "Hist: Armar contexto" | Historial que ve la IA y país del cliente por el prefijo del teléfono |
| "Cita: Evaluar disponibilidad" | Texto de la tarea AGENDAR LLAMADA |
| "Encuesta: Preparar campos" | Qué se guarda en los campos del lead |
| "FU: Iniciar secuencia" | Columna `fase`: en qué parte quedó el chat |
| "FU: Evaluar secuencias" y "FU: Texto del seguimiento" | Cuándo y qué seguimiento mandar |
| "Mensajes: Partes" | Cómo se corta la respuesta en mensajes de WhatsApp |
| Prompt | `n8n/prompt_sistema.plantilla.md` + `contexto.md` |

- Las tres preguntas (objetivo, presupuesto, plazo) están en el prompt, en el "Structured Output Parser" y en "Respuesta: Ajustar". Cambiarlas implica tocar los tres.
- Los botones solo se usan en objetivo, presupuesto, llamada y confirmar.
- Después de cualquier cambio en la plantilla: `armar.py` (revisa la sintaxis de todos los nodos de código), `importar` y repetir el paso 8.
