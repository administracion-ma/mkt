# Mapa del Kommo que espera el bot

Todo lo que el flujo lee o escribe en Kommo, y dónde va cada ID en `config.json`.
- `python3 scripts/kommo_relevar.py` lista los IDs de una cuenta.
- `python3 scripts/kommo_preparar.py` crea lo que falte (embudo, campos, webhook).

## Requisitos de la cuenta

- **WhatsApp Business conectado a Kommo** (API oficial de WhatsApp). Instagram también funciona: entra por el mismo webhook.
- **Integración privada** (Ajustes > Integraciones > Crear integración > privada). De ahí salen:
  - el **token de larga duración**, para la credencial `kommo_token` de n8n y para `KOMMO_TOKEN` en los scripts;
  - el **client id y client secret**, para la credencial OAuth2 `kommo_oauth2` de n8n.
- **Lectura de mensajes por API.** El nodo "Humano: Leer chat" usa `GET /api/v4/talks/{id}/messages` para notar si escribió una persona. En algunas cuentas es un complemento pago de Kommo. Sin él, ese nodo falla y el bot sigue, pero no detecta cuando un vendedor responde desde el celular.

## Embudo y etapas → `kommo.pipeline_id`, `kommo.etapas`

| Clave | Para qué | Nodos que la usan |
|---|---|---|
| `pipeline_id` | Embudo donde trabaja el bot. Los seguimientos se cancelan si el lead sale de él | Mover a Lead calificado, Cita: Marcar lead, Perdido, Reabrir, Reset, FU: Config |
| `etapas.contacto_inicial` | A donde vuelve el lead con `#reset` o si corrige el presupuesto | Reset: Limpiar lead, Reabrir |
| `etapas.calificado` | Lead calificado o que ya propuso horario | Mover a Lead calificado, Cita: Marcar lead |
| `etapas.seguimiento_pasivo` | Después de 7 seguimientos sin respuesta | FU: Pasar a Seguimiento pasivo |
| 143 (fijo en todo Kommo) | Perdido, cuando no llega al presupuesto mínimo | Perdido: Mover a Ventas perdidas |

- Los leads nuevos de WhatsApp tienen que **entrar a ese embudo**: se configura en el embudo, en la fuente del canal.
- El bot responde en cualquier etapa, pero los seguimientos solo corren dentro de `pipeline_id`.
- `kommo_preparar.py embudo` crea un embudo "Bot de ventas" con las tres etapas, si todavía no hay uno.

## Campos del lead → `kommo.campos`

`kommo_preparar.py campos` los busca por nombre y crea los que falten.

| Clave | Nombre sugerido | Tipo | Qué guarda el bot |
|---|---|---|---|
| `respuesta_ia` | Respuesta IA | texto | La última pregunta del bot. El Salesbot la muestra junto con los botones |
| `objetivo` | Objetivo | texto | Qué busca el cliente |
| `presupuesto` | Presupuesto | texto | El presupuesto que dijo |
| `notas` | Notas IA | área de texto | Resumen "[IA] Objetivo: … \| Presupuesto: … \| Plazo: …". Solo la pisa si está vacía o la escribió el bot |
| `calificado` | Calificado | casilla | Se tilda cuando califica |

## Etiquetas (se crean solas al usarlas)

| Etiqueta | Significado |
|---|---|
| `stop_ai` | El bot no responde en ese lead. La pone el bot cuando escribe un vendedor o cuando el cliente propone horario. Sacarla reactiva el bot |
| `agenda_pendiente` | El cliente propuso horario y falta confirmárselo |
| `llamada_agendada` | No se inician seguimientos. `#reset` la borra |
| `descartado_presupuesto` | Pasó a perdido por presupuesto insuficiente |
| `sin_respuesta_seguimientos` | Terminó los 7 seguimientos sin contestar |

## Vendedores → `vendedores`

Lista de `{ "id", "nombre", "salesbot_audios" }`. Los `id` son los usuarios de Kommo que lista `kommo_relevar.py`.
- Los leads sin responsable se reparten en orden (round robin).
- El bot se presenta con el `nombre` del responsable del lead (`{asesor}` en los textos).
- `salesbot_audios` es opcional: el ID de un Salesbot que manda audios de presentación de ese vendedor en la pregunta de presupuesto. Usá `null` si no hay.

## Salesbots (botones) → `salesbots`, todos opcionales

Los botones de WhatsApp salen de Salesbots de Kommo. Se arman a mano en Ajustes > Salesbot (la API no los crea), uno por pregunta:
1. Paso "Enviar mensaje" con el texto `{{lead.cf.<ID del campo respuesta_ia>}}`. Usá el insertador de campos de Kommo para elegir "Respuesta IA".
2. Agregá botones de respuesta rápida con las opciones. WhatsApp permite hasta 3.
3. Guardalo. El ID aparece en la URL al abrirlo.

| Clave | Pregunta | Botones de ejemplo |
|---|---|---|
| `objetivo` | Qué busca | Bajar la factura / Independizarme / Solo estoy viendo |
| `presupuesto` | Presupuesto | Menos de USD 3.000 / USD 3.000 a 8.000 / Más de USD 8.000 |
| `llamada` | Seguir por llamada o por chat | Coordinar llamada / Sigamos por chat |
| `confirmar` | Confirmar presupuesto después de haber dicho que no llegaba | Sí / No |

- **Máximo 20 caracteres por botón** (límite de WhatsApp).

- Cuando el cliente toca un botón, el texto del botón llega como mensaje del cliente.
- El flujo reconoce cada botón por su texto:
  - objetivo y presupuesto: tienen que coincidir con `calificacion` (ver abajo);
  - "prefiero chat": por `etiqueta_prefiero_chat`;
  - **pedir la llamada:** por frases fijas en español del nodo "Respuesta: Ajustar" ("coordinar llamada", "coordinemos llamado", "quiero una llamada", "agendar", "me pueden llamar"…). Usá un texto así en el botón o agregá el tuyo a la expresión `pideLlamada` de ese nodo.
- Si falta un Salesbot, esa pregunta sale como texto sin botones. `armar.py` avisa.
- El flujo no pone botones en plazo ni en cantidad.

## Calificación → `calificacion` y `estilo`

| Clave | Qué es |
|---|---|
| `presupuesto_minimo` / `presupuesto_minimo_texto` | Mínimo para calificar, como número (`3000`) y como lo lee el cliente (`"USD 3.000"`) |
| `etiquetas_botones` | Texto de botón en minúsculas → qué pregunta respondió. Valores posibles: `"objetivo"`, `"presupuesto"`, `"llamada"` |
| `etiquetas_presupuesto_bajo` / `etiquetas_presupuesto_ok` | Pedazos de texto que, si aparecen **dentro** del mensaje del cliente, significan "no llega" o "llega" al mínimo. Se comparan en minúsculas, como subcadena |
| `etiqueta_prefiero_chat` | Pedazo del botón "prefiero seguir por chat", en minúsculas |
| `regex_pregunta_presupuesto` | Palabras con las que el bot pregunta el presupuesto (expresión regular). Sirve para saber si ya lo preguntó y qué seguimientos mandar. **Obligatoria.** Ej.: `"presupuesto\|cuánto"` |
| `regex_pregunta_objetivo` | Palabras de la pregunta de objetivo, para los seguimientos de esa fase. Vacío = se deduce de lo que falta |
| `regex_objetivo_preferente` | Opcional. Si el cliente usa estas palabras, en la pregunta de presupuesto se manda `textos.pregunta_presupuesto_objetivo_preferente` y no se mandan audios. Vacío = no aplica |
| `plazo_antes_de_llamada` | `true` (recomendado): no propone la llamada hasta saber objetivo, presupuesto y plazo. `false`: apenas el presupuesto llega al mínimo, propone la llamada y el plazo se ve en la llamada |
| `estilo.quitar_signos_apertura_y_punto_final` | `true` saca ¿ ¡ y el punto final de cada línea antes de mandar (estilo chat) |

## Otros campos de `config.json`

- `nombre_flujo`: nombre del flujo en n8n.
- `empresa.nombre`: cómo se nombra la empresa en el prompt ("las consultas de …").
- `empresa.equipo`: cómo se presenta el bot si el lead no tiene vendedor asignado (ej. "Equipo de Solarix").
- `alcance.solo_embudo_del_bot`: `true` (recomendado) hace que el bot ignore los leads de otros embudos y los clientes ganados (142). Así no le contesta a clientes actuales que escriben al mismo WhatsApp por otro tema.

- `empresa.zona_horaria`: nombre IANA, ej. `"America/Argentina/Buenos_Aires"`, `"America/Mexico_City"`. Se usa para el horario de los seguimientos y la hora de las tareas.
- `empresa.pais_base`: escrito igual que en la lista de países del nodo "Hist: Armar contexto" (ej. `"Argentina"`, `"México"`, `"España"`). Si el cliente es de otro país, la tarea de agenda avisa la diferencia horaria.
- `seguimientos.hora_desde` / `hora_hasta`: solo se mandan seguimientos en esa franja.
- `prueba.telefonos`: los **últimos 10 dígitos** del número tal como está en Kommo (sin `+`, sin código de país, sin el 9 de celular argentino). El flujo compara con "termina en".
- `n8n.webhook_id`: lo genera `armar.py` la primera vez y lo guarda. No lo cambies después: es la URL que tiene cargada Kommo.
- `n8n.tablas.*` y `n8n.workflow_id`: los escribe `scripts/n8n.py`.

**Límite conocido:** para reabrir un lead descartado, el flujo toma el número más alto del mensaje sin mirar la moneda ("100 mil pesos" cuenta como 100.000). Si el negocio cobra en otra moneda que la del mínimo, aclaralo en `contexto.md` y revisá esos casos a mano.

## Webhook

- Un webhook de Kommo con el evento `add_message` apunta a `https://TU-N8N/webhook/<n8n.webhook_id>`.
- Recibe mensajes entrantes y salientes. Los salientes sirven para detectar a un vendedor escribiendo.
- `kommo_preparar.py webhook URL --aplicar` lo crea. También se puede crear en Ajustes > Integraciones > Webhooks.
- Mientras no exista, el bot no se entera de nada: es el interruptor más seguro.
- **Un solo bot por cuenta:** dos webhooks `add_message` hacia bots distintos hacen que los dos respondan el mismo chat.

## Tablas de n8n → `n8n.tablas`

Las crea `scripts/n8n.py tablas` (esquema en `n8n/tablas.json`):

| Tabla | Contenido |
|---|---|
| `ia_historial_chat` | Memoria de cada conversación |
| `ia_followups` | Estado de los seguimientos, una fila por lead |
| `ia_round_robin` | Último vendedor asignado |

Si en el mismo n8n ya hay otro bot, poné `n8n.prefijo_tablas` (ej. `"tienda_"`).

## Credenciales de n8n → `n8n.credenciales` (solo IDs, nunca la clave)

| Clave | Tipo en n8n | Uso |
|---|---|---|
| `kommo_oauth2` | OAuth2 API (ver abajo) | Casi todas las llamadas a Kommo (leads, tareas, Salesbot) |
| `kommo_token` | Header Auth: nombre `Authorization`, valor `Bearer <token de larga duración>` | Mandar mensajes (`talks/{id}/send_message`) y leer el chat |
| `deepseek` | DeepSeek | Modelo del bot (`deepseek-flash`). Se puede cambiar por otro modelo de chat en el nodo "DeepSeek Chat Model" |
| `openai` | OpenAI | Transcribir notas de voz. **Obligatoria:** n8n no deja activar el flujo sin ella |

El ID aparece en la URL al abrir la credencial en n8n (`.../credentials/<ID>`).

### Cómo cargar `kommo_oauth2` en n8n

Credencial "OAuth2 API", Grant Type "Authorization Code":

| Campo | Valor |
|---|---|
| Authorization URL | `https://www.kommo.com/oauth` |
| Access Token URL | `https://SUBDOMINIO.kommo.com/oauth2/access_token` |
| Client ID / Client Secret | Los de la integración privada de Kommo |
| Authentication | Body |

- La "OAuth Redirect URL" que muestra n8n (normalmente `https://TU-N8N/rest/oauth2-credential/callback`) tiene que estar cargada como Redirect URI en la integración de Kommo. Se puede editar la integración después de crearla.
- Después tocá "Connect" y autorizá con un usuario administrador.
- Estos valores siguen la documentación de OAuth de Kommo. Si no conecta, revisala por si Kommo cambió algo.
