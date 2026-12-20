# CLIPEAMOS LIVE ANALYTICS

Widget para la pantalla de inicio del iPhone con las **visualizaciones de las últimas 24 h** de varias cuentas de TikTok, su suma y la hora de actualización.

```
TikTok Display API (oficial, cuentas propias autorizadas)
        │  cada hora: view_count de cada vídeo público
        ▼
GitHub Actions (gratis, sin PC encendido) ── collector/ ──► data/state.json (instantáneas 30 h)
        │                                                  data/totals/*.csv (histórico)
        ▼
public/clipeamos.json  ◄── ventana móvil de 24 h, calidad (exacta / aprox. / parcial)
        │  HTTPS + token de solo lectura (Llavero de iOS)
        ▼
Scriptable (iPhone) ── widget pequeño, mediano, grande y pantalla de bloqueo
```

* **Instalación:** [docs/INSTALACION.md](docs/INSTALACION.md)
* **Investigación y cálculo de la métrica:** [docs/INVESTIGACION.md](docs/INVESTIGACION.md)
* **Vista previa en el PC:** `python -m http.server 8765` y abre http://127.0.0.1:8765/preview/
* **Datos simulados:** `python -m collector.simulate` (marcados como SIMULADO)
* **Tests:** `python -m pytest -q tests`

| Carpeta | Contenido |
|---|---|
| `collector/` | Cliente de la API de TikTok, cálculo de 24 h, almacén, generador del feed |
| `tools/authorize.py` | Autorización OAuth (Login Kit Desktop + PKCE) de cada cuenta |
| `config/accounts.json` | Cuentas configurables |
| `scriptable/CLIPEAMOS.js` | El widget |
| `.github/workflows/collect.yml` | Recogida horaria |
| `preview/` | Vista previa del widget en el navegador |
