# kommo-bot-kit

Kit para armar un **bot de ventas por WhatsApp** con **n8n + Kommo**, para cualquier negocio que venda por chat y cierre con una llamada o reunión.

El bot:
- responde dudas;
- califica al cliente (objetivo, presupuesto y plazo);
- pide horarios y le deja una tarea al vendedor;
- mueve el lead de etapa;
- hace seguimientos si el cliente deja de contestar.

Guía completa, de cero a producción: **[CLAUDE.md](CLAUDE.md)**. Está escrita para que una sesión de Claude Code sin contexto previo la siga paso a paso; una persona también puede seguirla.

Resumen:
1. Cuentas: Kommo con WhatsApp, n8n, DeepSeek y OpenAI.
2. Definir el negocio con [negocio/CUESTIONARIO.md](negocio/CUESTIONARIO.md) y escribir `negocio/contexto.md` y `negocio/textos.json`. Modelo ficticio en `ejemplo/`.
3. Preparar Kommo y completar `config.json`:
   ```
   cp config.example.json config.json
   python3 scripts/kommo_relevar.py
   python3 scripts/kommo_preparar.py campos
   ```
   Detalle de cada campo en [mapa-kommo.md](mapa-kommo.md).
4. Armar, importar y activar en n8n:
   ```
   python3 scripts/n8n.py tablas
   python3 scripts/armar.py
   python3 scripts/n8n.py importar
   python3 scripts/n8n.py activar
   ```
5. Webhook `add_message` de Kommo hacia n8n. Probar desde un teléfono de prueba y recién después abrirlo a todos.

Sin claves en ningún archivo: van como variables de entorno o en las credenciales de n8n.
