# Investigación técnica — CLIPEAMOS LIVE ANALYTICS

Verificado el 20/12/2026 en la documentación oficial. Cada punto indica de dónde sale.

> **Cambio de métrica (20/12/2026).** La métrica principal ya no es la ventana móvil de 24 h, sino las
> **visualizaciones de los vídeos publicados hoy** (día natural, Europe/Madrid). Es más simple y exacta:
> para cada vídeo de hoy basta su `view_count` actual, que da directamente `video/list` (ordenado del más
> nuevo al más antiguo, así que suele bastar 1 petición por cuenta). No hace falta comparar instantáneas.
> Se sigue midiendo cada vídeo durante 7 días y su evolución queda en `data/days/`. Las secciones sobre
> la ventana de 24 h se conservan como contexto.

## 1. ¿Da TikTok la métrica "vistas de la cuenta en las últimas 24 h"?

**No, en ninguna API accesible para este caso.** Lo comprobé uno por uno:

| Vía | Qué ofrece | ¿Sirve? |
|---|---|---|
| **Display API v2** (Login Kit + scopes) | `user.info.stats`: `follower_count`, `following_count`, `likes_count`, `video_count`. **Ningún campo de vistas de la cuenta.** `video.list`: lista de los vídeos **públicos** del usuario con `view_count` (contador acumulado de cada vídeo), 20 por página, paginada por `cursor`/`has_more`. | **Sí, de forma indirecta**: base de esta solución |
| **Business API** (`business/get`, cuentas Business) | Vistas diarias de la cuenta (según proveedores externos; la documentación oficial de este endpoint no apareció en la búsqueda). Datos del día anterior en UTC, con hasta ~24 h de retraso. Requiere cuenta Business y aprobación de la app. | No da una ventana móvil de 24 h. Posible complemento futuro |
| **Research API** | Solo para investigadores académicos aprobados | No aplicable |
| **Contadores públicos de la web (scraping)** | Técnicamente posible | **No permitido**: los Términos de TikTok (sección 4.5) prohíben *"extract any data or content from the Platform using any automated system"* sin aprobación escrita. Descartado |

Fuentes: [Scopes](https://developers.tiktok.com/doc/tiktok-api-scopes), [Get User Info](https://developers.tiktok.com/doc/tiktok-api-v2-get-user-info), [List Videos](https://developers.tiktok.com/doc/tiktok-api-v2-video-list), [Video Object](https://developers.tiktok.com/docs/en/tiktok-api-v2-video-object), [Términos EEE](https://www.tiktok.com/legal/page/eea/terms-of-service/en).

## 2. Cómo se obtiene entonces la métrica (cálculo propio)

Cada hora se guarda una **instantánea** del `view_count` de todos los vídeos públicos de cada cuenta. Las vistas de las últimas 24 h son:

```
vistas_24h = Σ (contador_ahora − contador_hace_24h)       para vídeos presentes en ambas
           + Σ contador_ahora                              para vídeos publicados dentro de la ventana
```

Así **se incluyen las vistas de vídeos antiguos**, que es justo lo que se pide (no las vistas totales de los vídeos publicados ayer).

Casos especiales (código en `collector/metrics.py`, probados en `tests/`):

| Situación | Tratamiento | Calidad mostrada |
|---|---|---|
| Ventana real entre 23 h 40 y 24 h 20, sin incidencias | Cálculo directo | **exacta** (sin marca) |
| Vídeo borrado u ocultado | Sus vistas de la ventana se pierden; no se inventan | **aprox.** (≈) + nota |
| Vídeo que aparece pero se publicó antes (p. ej. pasa de privado a público) | No se suma (no se sabe cuántas vistas son de la ventana) | **aprox.** + nota |
| Contador que baja (TikTok depura vistas) | Esa diferencia cuenta 0 | **aprox.** + nota |
| Ventana entre 22 y 26 h (retrasos del programador) | Se usa la instantánea más cercana a 24 h y se indica la ventana real | **aprox.** |
| Menos de 22 h de historial (primer día) o hueco > 26 h | Se calcula sobre la ventana disponible y se muestra su duración | **parcial** |
| Fallo de red / lista incompleta | La instantánea incompleta **se descarta** (nunca se mezcla) | se reutiliza la última buena; si tiene > 2,5 h, "dato antiguo" |
| Token caducado o revocado | Se muestra la cuenta en rojo con "!" y el motivo | la cuenta no suma; total **parcial** |

Ninguna estimación se presenta como exacta: el widget antepone **≈** y escribe "aprox." o "parcial".

Limitaciones honestas:
* `video.list` solo devuelve vídeos **públicos**. Las vistas de vídeos privados o "solo amigos" no se cuentan.
* El `view_count` de la API puede no coincidir exactamente con las "visualizaciones" de TikTok Studio (TikTok usa criterios internos propios).
* El "hace 24 h" se aproxima a la instantánea más cercana (recogida horaria), no al segundo exacto. La ventana real se muestra en el widget grande.

## 3. Acceso autorizado a cuentas propias

* **Login Kit para escritorio** permite redirección a `http://localhost:PUERTO/...` y exige **PKCE** con SHA-256 **en hexadecimal** ([Login Kit Desktop](https://developers.tiktok.com/doc/login-kit-desktop)). Por eso la autorización se hace desde tu PC con `tools/authorize.py`, sin servidor web y **sin escribir nunca tu contraseña en ningún script**: inicias sesión en la web oficial de TikTok.
* Tokens ([gestión de tokens](https://developers.tiktok.com/doc/oauth-user-access-token-management)): el texto oficial dice *access token* 2 h y *refresh token* 180 días; los ejemplos muestran 24 h / 365 días. El código usa los valores `expires_in`/`refresh_expires_in` que devuelva TikTok. **Los refresh tokens rotan**: el anterior deja de valer al emitirse uno nuevo, así que el recolector guarda el nuevo inmediatamente (cifrado) y el paso de guardado se ejecuta aunque falle la recogida.
* Límite de uso: 600 peticiones/minuto por endpoint ([rate limits](https://developers.tiktok.com/docs/en/tiktok-api-v2-rate-limit)). Una recogida de 3 cuentas con 300 vídeos usa ~50 peticiones por hora.
* **Sandbox** ([Add a sandbox](https://developers.tiktok.com/doc/add-a-sandbox)): permite probar sin revisión de la app, con hasta 10 cuentas propias como *target users*. **La documentación no aclara si `video.list` devuelve datos reales en sandbox** → se comprobará en la instalación (paso 4). Si no los da, plan B: enviar la app a revisión (ver INSTALACION.md, anexo).

## 4. Ejecución programada y almacenamiento gratuitos (sin tu PC encendido)

**Elegido: GitHub Actions + el propio repositorio como almacén.**

* Cron cada hora en el minuto 23. Intervalo mínimo permitido: 5 min. GitHub avisa de que el cron **puede retrasarse en horas de mucha carga, sobre todo al inicio de cada hora** (por eso el minuto 23) ([eventos schedule](https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#schedule)). El cálculo tolera retrasos.
* Coste: repos públicos gratis; repos privados consumen del crédito incluido en GitHub Free (12 USD/mes ≈ 2.000 min de Linux). Una ejecución horaria ≈ 744 min/mes facturados → **dentro del gratuito** ([facturación](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions)).
* En repos públicos los cron se desactivan tras 60 días sin actividad; aquí cada ejecución hace un commit, así que no aplica (y se recomienda repo **privado**).
* Almacén: rama `data` del repositorio con `data/state.json` (instantáneas por vídeo de ~30 h), `data/totals/AAAA-MM.csv` (histórico horario permanente y ligero), `data/tokens.enc` y `public/clipeamos.json` (lo que lee el widget). La rama se **reescribe con un único commit** en cada ejecución: medí el estado (~0,3–0,8 MB) y con un commit por hora en `main` el repositorio superaría 1 GB al año; así se mantiene en pocos MB indefinidamente.
* Alternativas evaluadas: Cloudflare Workers (cron + KV gratis, pero más piezas y tokens en otro proveedor), Google Apps Script (cuotas y OAuth más incómodos), tu PC con el Programador de tareas (descartado: requiere el PC encendido).

## 4 bis. Sostenibilidad a largo plazo (coste 0 €)

| Recurso | Límite | Uso previsto | Margen |
|---|---|---|---|
| GitHub Actions, repo privado (GitHub Free) | 12 USD/mes de cómputo incluido (≈ 2.000 min Linux) | 24 ejecuciones/día × ~1 min facturado = ~744 min/mes (≈ 4,5 USD) | ~63 % libre. Si se superase, GitHub **detiene** las ejecuciones, no cobra sin tarjeta y presupuesto configurados |
| GitHub Actions, alternativa repo público | Ilimitado | — | Los tokens van cifrados, pero las cifras serían públicas |
| Tamaño del repositorio | Recomendado < 1 GB | Pocos MB (rama `data` de un solo commit) | Amplio |
| API TikTok `video.list` | 600 peticiones/min | 3 cuentas × (nº vídeos ÷ 20) por hora ≈ 20–60/hora | > 99 % libre |
| Refresh token de TikTok | 180 días (rota en cada refresco) | Se renueva solo cada ~2 h | Solo caduca si el sistema está parado 180 días seguidos |
| Token de lectura de GitHub (widget) | Caducidad máxima elegible | — | **Renovarlo una vez al año** (único mantenimiento previsto) |

**Riesgo principal (no técnico): el modo sandbox de TikTok.** Las guías de revisión de TikTok dicen *"Apps must not be for private or personal use"*, así que una app de uso personal muy probablemente **no sería aprobada para producción**. La solución depende, por tanto, del **sandbox**, que la documentación permite usar sin revisión con hasta 10 cuentas propias y para el que **no indica caducidad**, pero tampoco garantiza que sea permanente ni que devuelva datos reales. Por eso lo primero es la prueba real con `tools/probe.py`, antes de configurar GitHub. Fuentes: [App Review Guidelines](https://developers.tiktok.com/docs/en/app-review-guidelines), [Add a sandbox](https://developers.tiktok.com/docs/en/add-a-sandbox), [Register your app](https://developers.tiktok.com/docs/en/getting-started-create-an-app).

## 5. Widget en iOS

* **Scriptable** (gratis): widgets pequeño, mediano, grande y de pantalla de bloqueo, `Request` para HTTP, **Llavero de iOS** (`Keychain`) para guardar el token sin escribirlo en el código, `DrawContext` para el gráfico por horas. Fuentes redondeadas confirmadas en [docs.scriptable.app/font](https://docs.scriptable.app/font).
* **Restricción de iOS**: el sistema decide cuándo refresca un widget con un presupuesto diario limitado (Apple lo documenta en *Keeping a widget up to date*; la cifra que suele citarse es de 40–70 recargas al día, que no pude verificar en esta sesión porque esa página no carga sin navegador). `refreshAfterDate` es **una sugerencia**, no una garantía. Con 30 min de sugerencia y datos nuevos cada hora, lo normal es ver el dato con 0–60 min de retraso. Por eso el widget muestra siempre la hora de la última actualización y avisa en rojo si el dato tiene más de 3 h.
* Alternativa evaluada: widget de la app de Claude (requiere iOS 26.4 y la app más reciente). Scriptable funciona en cualquier iOS reciente y es lo que pediste estudiar.
