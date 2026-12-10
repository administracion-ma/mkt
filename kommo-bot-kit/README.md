# kommo-bot-kit

Plantilla reutilizable del bot de ventas de Coinbox (n8n + Kommo + WhatsApp) para instalarlo en otro Kommo.

Guía completa en **[CLAUDE.md](CLAUDE.md)**: está escrita para que una sesión de Claude Code sin contexto la siga paso a paso.

Resumen:
1. `cp config.example.json config.json`, y completar con `python3 scripts/kommo_relevar.py`. Ver [mapa-kommo.md](mapa-kommo.md).
2. Escribir `negocio/contexto.md` y `negocio/textos.json` (modelo: `ejemplo-coinbox/`).
3. Crear tablas, armar, importar y activar:
   ```
   python3 scripts/n8n.py tablas
   python3 scripts/armar.py
   python3 scripts/n8n.py importar
   python3 scripts/n8n.py activar
   ```
4. Webhook `add_message` de Kommo → n8n. Probar desde el teléfono de prueba antes de abrirlo a todos.

Sin claves en ningún archivo: van como variables de entorno o en las credenciales de n8n.
