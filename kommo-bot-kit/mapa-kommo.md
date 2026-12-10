# Mapa del Kommo que espera el bot

Todo lo que el flujo lee o escribe en Kommo, y dónde va su ID en `config.json`.
Los IDs de un Kommo se ven con `python3 scripts/kommo_relevar.py`.
Entre paréntesis está el valor que usa Coinbox (`ejemplo-coinbox/config.json`).

## Requisitos de la cuenta

- **WhatsApp conectado a Kommo** (también funciona con Instagram, que entra por el mismo webhook).
- **Integración privada** (Ajustes > Integraciones > Crear integración). De ahí salen:
  - el **token de larga duración**, que se usa en la credencial `kommo_token` de n8n y en `KOMMO_TOKEN` para los scripts;
  - el **client id y client secret**, que se usan en la credencial OAuth2 `kommo_oauth2` de n8n.
- **API de mensajes habilitada.** El nodo "Humano: Leer chat" usa `GET /api/v4/talks/{id}/messages` para notar si escribió una persona. En Coinbox hubo que pagar el complemento de API de mensajes. Sin él, ese nodo falla y el bot sigue, pero no detecta cuando interviene un vendedor desde el celular.

## Embudo y etapas → `kommo.pipeline_id`, `kommo.etapas`

| Clave | Para qué | Nodos que la usan | Coinbox |
|---|---|---|---|
| `pipeline_id` | Embudo donde trabaja el bot. Los seguimientos se cancelan si el lead sale de este embudo | Mover a Lead calificado, Cita: Marcar lead, Perdido, Reabrir, Reset, FU: Config | 14564164 (Filtrado) |
| `etapas.contacto_inicial` | A donde vuelve el lead con `#reset` o si corrige el capital | Reset: Limpiar lead, Reabrir | 112517740 |
| `etapas.calificado` | Lead calificado o que ya propuso horario | Mover a Lead calificado, Cita: Marcar lead | 112517744 |
| `etapas.seguimiento_pasivo` | Después de 7 seguimientos sin respuesta | FU: Pasar a Seguimiento pasivo | 113108752 |
| 143 (fijo de Kommo) | Perdido, cuando no llega al capital mínimo | Perdido: Mover a Ventas perdidas | 143 |

Los leads nuevos tienen que **entrar a ese embudo** (Ajustes del embudo > fuente WhatsApp). El bot responde en cualquier etapa, pero los seguimientos solo corren dentro de `pipeline_id`.

## Campos del lead → `kommo.campos`

Si no existen, se crean en Ajustes > Campos del lead, o por API con `POST /api/v4/leads/custom_fields`. En un Kommo real, preguntá antes de crear nada.

| Clave | Tipo | Qué guarda el bot | Coinbox |
|---|---|---|---|
| `respuesta_ia` | texto | La última pregunta del bot. El Salesbot la muestra junto a los botones | 1028771 |
| `objetivo` | texto | Objetivo del cliente | 1028741 (Interes) |
| `capital` | texto | Capital que dijo | 1028795 (CAPITAL) |
| `notas` | área de texto | Resumen "[IA] Objetivo: … \| Capital: … \| Plazo: …". Solo la pisa si está vacía o la escribió el bot | 1028793 |
| `calificado` | casilla | Se tilda cuando califica | 1028769 |

## Etiquetas (se crean solas al usarlas)

| Etiqueta | Significado |
|---|---|
| `stop_ai` | El bot no responde en ese lead. La pone el bot cuando escribe un vendedor o cuando el cliente propone horario. Sacarla reactiva el bot |
| `agenda_pendiente` | El cliente propuso horario y falta confirmárselo |
| `llamada_agendada` | Se usa para no iniciar seguimientos. `#reset` la borra |
| `descartado_capital` | Pasó a perdido por capital insuficiente |
| `sin_respuesta_seguimientos` | Terminó los 7 seguimientos sin contestar |

## Usuarios → `vendedores`

Lista de `{ "id", "nombre", "salesbot_audios" }`.
- Los leads sin responsable se reparten en orden (round robin).
- El bot se presenta con el `nombre` del responsable del lead.
- `salesbot_audios` es opcional: el ID de un Salesbot que manda audios de presentación de ese vendedor en la pregunta de capital. Usá `null` si no hay.

## Salesbots → `salesbots` (opcionales)

Los botones de WhatsApp salen de Salesbots de Kommo, que se arman a mano en Ajustes > Salesbot (la API no los crea).
- Cada Salesbot manda un mensaje con el valor del campo `respuesta_ia` y botones de respuesta rápida.
- Cuando el cliente toca un botón, el texto del botón llega como mensaje del cliente.
- Antes de armarlos, mirá los de Coinbox como referencia (IDs abajo).

| Clave | Pregunta | Botones en Coinbox | Coinbox |
|---|---|---|---|
| `objetivo` | Qué busca | Acumular BTC / Ingresos en USD / Estoy explorando | 61219 |
| `presupuesto` | Capital | Menos de 4.500 USD / 4.500 a 10.000 USD / +15.000 USD | 61221 |
| `cantidad` | Cuántos equipos (opcional) | | 61201 |
| `plazo` | Cuándo arranca. **Hoy no se usa**: el flujo solo pone botones en objetivo, presupuesto, llamada y confirmar | | 61223 |
| `llamada` | Seguir por llamada o por chat | Coordinemos llamado / Prefiero hablar acá | 61223 |
| `confirmar` | Confirmar capital (opcional) | | 61201 |

Puede repetirse un mismo ID en dos claves. En Coinbox, `plazo` y `llamada` comparten el 61223 y `cantidad` y `confirmar` comparten el 61201.

- Si falta un Salesbot, esa pregunta sale como texto sin botones. `armar.py` avisa.
- Los textos de los botones tienen que coincidir con la config, en minúsculas. Con eso el flujo reconoce qué tocó el cliente.

## Calificación → `calificacion` y `estilo`

| Clave | Qué es |
|---|---|
| `capital_minimo` / `capital_minimo_texto` | Mínimo para calificar, como número (`4000`) y como lo lee el cliente (`"USD 4.000"`). Si el negocio cobra un abono, es el presupuesto mínimo: el flujo lo llama "capital", pero es el presupuesto del cliente |
| `etiquetas_botones` | Texto de botón (minúsculas) → qué pregunta respondió. Valores posibles: `"objetivo"`, `"presupuesto"`, `"llamada"` |
| `etiquetas_capital_bajo` / `etiquetas_capital_ok` | Pedazos de texto que, si aparecen **dentro** del mensaje del cliente, significan "no llega" o "llega" al mínimo. Se comparan como subcadena, en minúsculas. Ej.: `"menos de 4.000"` |
| `etiqueta_prefiero_chat` | Pedazo del botón "prefiero seguir por chat" (minúsculas) |
| `regex_pregunta_capital` | Palabras con las que el bot pregunta el capital (expresión regular). Sirve para saber si ya lo preguntó y para elegir los seguimientos de la fase capital. **Obligatoria.** Ej.: `"capital\|presupuesto"` |
| `regex_pregunta_objetivo` | Palabras de la pregunta de objetivo, para los seguimientos de esa fase. Vacío = se deduce de lo que falta |
| `regex_objetivo_preferente` | Si el cliente usa estas palabras, en la pregunta de capital se manda `textos.pregunta_capital_objetivo_preferente` y no se mandan audios (en Coinbox: `"btc\|bitcoin\|acumul"`). Vacío = no aplica |
| `estilo.quitar_signos_apertura_y_punto_final` | `true` saca ¿ ¡ y el punto final de cada línea antes de mandar |

## Otros campos de `config.json`

- `empresa.pais_base`: tiene que estar escrito igual que en la lista de países del nodo "Hist: Armar contexto" (por ejemplo `"Argentina"`, `"México"`, `"España"`). Si el país del cliente es otro, la tarea de agenda avisa la diferencia horaria.
- `empresa.zona_horaria`: nombre IANA, por ejemplo `"America/Argentina/Buenos_Aires"`. Se usa para el horario de los seguimientos y la hora de las tareas.
- `prueba.telefonos`: los **últimos 10 dígitos** del número tal como está en Kommo (sin `+`, sin código de país, sin el 9 de celular argentino). El flujo compara con "termina en".
- `n8n.webhook_id`: lo genera `armar.py` la primera vez y lo guarda en `config.json`. No lo cambies después: es la URL que tiene cargada Kommo.
- `n8n.tablas.*` y `n8n.workflow_id`: los escribe `scripts/n8n.py`. Son IDs de texto de n8n, por ejemplo `"phZ6R8heMRHvPa6U"`.

## Webhook

- Hay un webhook de Kommo con el evento `add_message` que apunta a `https://TU-N8N/webhook/<n8n.webhook_id>`.
- Recibe mensajes entrantes y salientes. Los salientes sirven para detectar a un vendedor escribiendo.
- Se crea en Ajustes > Integraciones > Webhooks, o por API: `POST /api/v4/webhooks {"destination": URL, "settings": ["add_message"]}`.
- Mientras no exista, el bot no se entera de nada. Es el interruptor más seguro.

## Tablas de n8n → `n8n.tablas`

Las crea `scripts/n8n.py tablas` (esquema en `n8n/tablas.json`):

| Tabla | Contenido |
|---|---|
| `ia_historial_chat` | Memoria de cada conversación |
| `ia_followups` | Estado de los seguimientos, una fila por lead |
| `ia_round_robin` | Último vendedor asignado |

Si en el mismo n8n ya hay otro bot, poné `n8n.prefijo_tablas` (ej. `"admin_"`) para que no compartan tablas.

## Credenciales de n8n → `n8n.credenciales` (solo IDs)

| Clave | Tipo en n8n | Uso |
|---|---|---|
| `kommo_oauth2` | OAuth2 API (ver abajo) | Casi todas las llamadas a Kommo (leads, tareas, Salesbot) |
| `kommo_token` | Header Auth (`Authorization: Bearer <token>`) | Mandar mensajes (`talks/{id}/send_message`) y leer el chat |
| `deepseek` | DeepSeek | Modelo del bot (`deepseek-flash`) |
| `openai` | OpenAI | Transcribir notas de voz. n8n no deja activar el flujo sin esta credencial |

El ID aparece en la URL al abrir la credencial en n8n (`.../credentials/<ID>`).

### Cómo cargar `kommo_oauth2` en n8n

Credencial "OAuth2 API", Grant Type "Authorization Code":

| Campo | Valor |
|---|---|
| Authorization URL | `https://www.kommo.com/oauth` |
| Access Token URL | `https://SUBDOMINIO.kommo.com/oauth2/access_token` |
| Client ID / Client Secret | Los de la integración privada de Kommo |
| Authentication | Body |

- n8n muestra una "OAuth Redirect URL". Esa URL tiene que estar cargada como Redirect URI en la integración de Kommo.
- Después tocá "Connect" y autorizá con un usuario administrador.
- Estos valores siguen la documentación de OAuth de Kommo. Si Kommo cambió algo, revisá su documentación.
