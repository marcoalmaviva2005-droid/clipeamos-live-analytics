# CLIPEAMOS LIVE ANALYTICS

Widget para la pantalla de inicio del iPhone con las **visualizaciones de los vídeos publicados hoy** (día natural, hora de Madrid) en 3 cuentas de TikTok: cada publicación, el total por cuenta, el total combinado, los vídeos publicados frente al objetivo de 3 diarios por cuenta, una marca verde al llegar a 10.000 vistas y la hora de actualización. Los vídeos de días anteriores no cuentan.

```
TikTok Display API (oficial, cuentas propias autorizadas)
        │  cada hora: view_count de los vídeos de la última semana (1 petición por cuenta)
        ▼
GitHub Actions (gratis, sin PC encendido) ── collector/ ──► data/days/AAAA-MM-DD.json
        │                                     (historial permanente: cada vídeo, hora a hora, 7 días)
        ▼
public/clipeamos.json  ◄── vídeos publicados HOY; a medianoche empieza un día nuevo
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
| `collector/` | Cliente de la API de TikTok, historial diario, generador del feed |
| `tools/probe.py` | Prueba real de la API para una cuenta (sin GitHub) |
| `tools/authorize.py` | Autorización OAuth (Login Kit Desktop + PKCE) de cada cuenta |
| `config/accounts.json` | Cuentas configurables |
| `scriptable/CLIPEAMOS.js` | El widget |
| `.github/workflows/collect.yml` | Recogida horaria |
| `preview/` | Vista previa del widget en el navegador |
