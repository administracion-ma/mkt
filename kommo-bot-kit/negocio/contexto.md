# Contexto de negocio: COMPLETAR NOMBRE DE LA EMPRESA

Reescribí este archivo para cada Kommo. `scripts/armar.py` mete cada sección `## ...` dentro del prompt del bot.
No cambies los títulos de las secciones. Mirá `ejemplo/contexto.md` (empresa ficticia) para ver un caso completo. Para juntar la información, usá `negocio/CUESTIONARIO.md` con el dueño del negocio.
Escribí en segunda persona, como instrucciones al bot ("escribís...", "respondé...").
Si alguna sección que va al prompt sigue diciendo COMPLETAR, `armar.py` falla a propósito. Para revisar solo esta carpeta antes de tener n8n listo: `python3 scripts/armar.py --sin-n8n`.

## TONO Y ESTILO

COMPLETAR: cómo escribe la persona que el bot representa.
- Largo de los mensajes, saludos típicos, si usa emojis o signos ¿¡, voseo o tuteo.
- Frases prohibidas (lenguaje de folleto o de bot).
- 4 a 8 ejemplos reales "Cliente: ... / Vos: ..." sacados de chats verdaderos. Son lo que más mejora el tono.

## ORDEN DE LA CONVERSACIÓN

COMPLETAR: en qué orden avanza la charla.
El saludo y la primera pregunta los manda el sistema (`textos.json` → `apertura`).
Después: objetivo → presupuesto → plazo → propuesta de llamada.
Agregá qué no hacer antes de tiempo (por ejemplo, no dar precios antes de saber objetivo y presupuesto).

## CÓMO FUNCIONA LA EMPRESA

COMPLETAR: las respuestas a las preguntas frecuentes, en viñetas cortas y concretas.
Qué vende, cómo funciona el servicio, dónde está, garantías, contratos, formas de pago (y cuáles NO aceptan), tiempos.

## PRODUCTOS Y PRECIOS

COMPLETAR: productos con precio de referencia y lo que cuesta mantenerlos.
Incluí reglas: no inventar precios, promos ni stock; cómo calcular cuántas unidades le alcanzan; cómo hablar de rentabilidad sin prometer.

## CALIFICACIÓN

COMPLETAR: qué tiene que averiguar el bot, de a una pregunta por vez.
Los tres datos son fijos en el flujo: objetivo, presupuesto y plazo. Acá definís qué significa cada uno en este negocio y qué opciones hay.
Qué hacer si el presupuesto no llega al mínimo (el mínimo se pone en `config.json`).
Cómo tratar cada objetivo (por ejemplo, uno que no encaja con el producto).

## CUANDO CALIFICA

COMPLETAR: cómo proponer la llamada.
Duración, días y horarios de atención, y qué hacer si prefiere seguir por chat.

## LO QUE NO RESPONDÉS

COMPLETAR: temas que el bot no contesta (deudas, reclamos, casos legales, descuentos especiales…) y la frase corta que usa en esos casos.

## IDENTIDAD

COMPLETAR: reglas de identidad, en viñetas que empiecen con "- ".
Por ejemplo: no decir que deriva a otra persona, qué responder si le preguntan si es un bot (sin mentir).

## CRITERIO DE ETAPAS

(Esta sección no va al prompt: describe qué hace el flujo con las etapas de `config.json`. Ajustala si cambiás el embudo.)

- Lead nuevo que escribe: el bot lo atiende en la etapa donde entra.
- Califica (objetivo + presupuesto ≥ mínimo + plazo): pasa a `etapas.calificado`.
- Propone día u horario: respuesta fija `reviso_agenda`, tarea "AGENDAR LLAMADA" al vendedor, pasa a `etapas.calificado` con etiquetas `agenda_pendiente` y `stop_ai`.
- Presupuesto menor al mínimo: pasa a Perdido (143) con etiqueta `descartado_presupuesto`. Si después lo corrige, vuelve a `etapas.contacto_inicial`.
- Un vendedor escribe en el chat: etiqueta `stop_ai` y el bot se calla en ese lead.
- 7 seguimientos sin respuesta: pasa a `etapas.seguimiento_pasivo` con etiqueta `sin_respuesta_seguimientos`.
