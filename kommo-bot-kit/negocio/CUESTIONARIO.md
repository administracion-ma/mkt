# Cuestionario para definir el negocio

Preguntas para el dueño o el responsable comercial. Las respuestas completan `negocio/contexto.md`, `negocio/textos.json` y una parte de `config.json`.
Hacelas de a pocas, en una charla. Donde dice "pedí ejemplos", pedí chats reales, no descripciones.

## 1. Qué se vende → contexto.md: CÓMO FUNCIONA LA EMPRESA, PRODUCTOS Y PRECIOS
- ¿Qué vendés, en una frase que entienda un cliente?
- ¿Cuáles son los productos o planes, con precio de referencia ("desde")? ¿Hay costos aparte: mantenimiento, abono, envío, instalación?
- ¿Qué preguntan siempre los clientes? Pedí las 10 preguntas más comunes con la respuesta que dan hoy.
- Formas de pago aceptadas y, sobre todo, las que **no** aceptan.
- Garantías, contratos, plazos de entrega, zona de cobertura.
- ¿Qué está prohibido prometer? Rentabilidad, plazos, descuentos, stock.

## 2. A quién vale la pena llamar → contexto.md: CALIFICACIÓN; config.json: calificacion
El flujo califica con tres datos fijos: **objetivo**, **presupuesto** y **plazo**. Definí cada uno para este negocio:
- **Objetivo:** ¿qué busca el cliente? 2 o 3 opciones cortas que van a ser los botones (ej. "Bajar la factura / Independizarme / Solo estoy viendo"). ¿Alguna opción descalifica o cambia el discurso?
- **Presupuesto:** ¿cuál es el mínimo para que valga la pena una llamada (`presupuesto_minimo`)? ¿Qué rangos van en los botones?
- **Plazo:** ¿para cuándo lo quiere? ¿Hay que saberlo antes de ofrecer la llamada (`plazo_antes_de_llamada`) o se ve en la llamada?
- ¿En qué moneda se habla de precios y presupuesto?
- ¿Qué se le dice a quien no llega al mínimo? (`sin_presupuesto`) Si después dice que sí llega, ¿cómo se le pide que lo confirme y qué se le dice si no? (`confirmar_presupuesto`, `no_confirma_presupuesto`)
- Ojo: el flujo solo descarta automáticamente por presupuesto. Cualquier otro motivo (objetivo que no encaja, plazo muy lejano, edad, zona) se escribe en `contexto.md` como instrucción para el bot. El bot lo dice, pero el lead no se mueve de etapa solo.

## 3. La llamada → contexto.md: CUANDO CALIFICA; textos.json: pase_a_llamada, horarios_llamada, reviso_agenda
- ¿Qué se ofrece cuando califica: llamada, videollamada, visita, reunión en oficina? ¿Cuánto dura?
- Días y horarios de atención, con zona horaria.
- Si el cliente prefiere seguir por chat, ¿qué se le dice? (`prefiere_chat`)
- Textos de los botones: objetivo, presupuesto, "coordinar llamada / seguir por chat", "sí / no" para confirmar. Máximo 20 caracteres cada uno.

## 4. Cómo escribe el equipo → contexto.md: TONO Y ESTILO, IDENTIDAD
- ¿El bot habla como una persona del equipo (con su nombre) o como "la empresa"?
- Voseo o tuteo. ¿Emojis? ¿Signos ¿¡? ¿Mensajes largos o cortos?
- Pedí ejemplos: 5 a 10 respuestas reales del mejor vendedor a preguntas típicas.
- ¿Qué se responde si preguntan "¿sos un bot?"? Recomendación: no mentir, responder en persona y seguir.
- Temas que el bot **no** contesta (reclamos, deudas, legales, descuentos especiales) y la frase para esos casos.

## 5. Embudo y equipo → config.json: kommo, vendedores
- ¿En qué embudo de Kommo entran los leads de WhatsApp? ¿Hay etapas para "contacto inicial", "calificado" y "seguimiento pasivo"? Si no hay, `scripts/kommo_preparar.py embudo` crea un embudo nuevo.
- ¿Qué vendedores atienden y cómo se reparten los leads nuevos?
- ¿Desde qué teléfono se va a probar?
- ¿Al mismo WhatsApp escriben clientes actuales (soporte, pagos)? Si es así, conviene `alcance.solo_embudo_del_bot = true` y que esos chats no entren al embudo del bot.
- ¿En qué horario se pueden mandar seguimientos (`hora_desde` / `hora_hasta`)?
- ¿Hay hoy algún Salesbot o mensaje automático de bienvenida en Kommo? Hay que apagarlo para que no se pise con el bot.

## 6. Textos fijos y seguimientos → textos.json
- Saludo inicial (`apertura`): presentación + la primera pregunta (objetivo). `{asesor}` se reemplaza por el nombre del vendedor en todos los textos fijos, salvo `reviso_agenda`.
- 3 seguimientos por cada fase (objetivo, presupuesto, plazo, llamada, general) y 4 más largos para los días 2, 5, 10 y 20.
- Lo que mejor funciona en seguimientos: el nombre del cliente, una pregunta al final y algo concreto (un dato, una opción, un número). Pedir la llamada de entrada funciona mal.
- `{nombre}` nunca al principio ni al final del texto. Meta no aprueba plantillas así.
