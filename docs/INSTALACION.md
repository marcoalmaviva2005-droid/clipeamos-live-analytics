# Instalación paso a paso — CLIPEAMOS LIVE ANALYTICS

Orden pensado para **comprobar primero que TikTok da datos reales** y solo después configurar GitHub.
Nunca se te pedirá la contraseña de TikTok en ningún script: siempre inicias sesión en la web oficial.

| Fase | Qué | Quién |
|---|---|---|
| A | App de desarrollador de TikTok + sandbox con @_influenciados, @_redsound, @_almaviva | Tú (web de TikTok) |
| B | Autorizar una cuenta y **prueba real** de la API | Tú inicias sesión; el script hace el resto |
| C | Repositorio privado en GitHub, secretos y primera recogida | Tú (web de GitHub) + Claude |
| D | Widget con datos reales en el iPhone | Tú (iPhone) |

---

## A. App de desarrollador de TikTok

1. https://developers.tiktok.com → **Log in** → acepta los términos de desarrollador.
2. **Manage apps** (https://developers.tiktok.com/apps) → **Connect an app** → propietario: **Individual**.
   * Nombre: `CLIPEAMOS Live Analytics` (no puede mencionar redes sociales).
   * Icono: `docs/icono-app.png` (1024×1024).
   * Categoría: *Utilities* / *Productivity*. Descripción: "Panel privado de estadísticas de mis propias cuentas".
   * Plataforma: **Desktop**. Si pide URL de la web oficial y no deja continuar, avísame.
3. **Add products → Login Kit**. Redirect URI (Desktop): `http://localhost:3455/callback/`
4. **Scopes**: `user.info.basic`, `user.info.profile`, `user.info.stats`, `video.list`.
5. Pestaña **Sandbox → Create sandbox** (nombre `clipeamos`). Comprueba que Login Kit, el redirect URI y los scopes están también en el sandbox.
6. **Target users → Add account**: añade las 3 cuentas (iniciando sesión con cada una en la ventana de TikTok). Puede tardar hasta 1 h.
7. Copia **Client key** y **Client secret** del sandbox. El secret no se pega en ningún archivo ni chat.

## B. Prueba real de la API (antes de GitHub)

En PowerShell, en la carpeta del proyecto:

```powershell
python tools/authorize.py influenciados --no-browser
```

1. Escribe el client key y el client secret (oculto, no se guarda).
2. Abre el enlace en una **ventana InPrivate** de Edge (Ctrl+Mayús+N), inicia sesión como **@_influenciados** y acepta.
3. Responde `s`. El script hace la **prueba real** al momento: perfil, número de vídeos, suma de vistas y los 5 vídeos más vistos.
4. Para confirmar que los contadores se mueven (base del cálculo de 24 h):

```powershell
python tools/probe.py influenciados --wait 15
```

Si la prueba sale bien, repite el paso 1 con `redsound` y `almaviva` (cerrando la ventana InPrivate entre cuentas).
Si sale "NO devuelve vídeos" o contadores a 0 → el sandbox no da datos reales: ver anexo A.

## C. GitHub (solo si B funciona)

1. Cuenta en https://github.com/signup si no tienes.
2. https://github.com/new → nombre `clipeamos-live-analytics` → **Private** → sin README → Create.
3. Claude conecta el repositorio local y lo sube (te pedirá iniciar sesión en GitHub en el navegador).
4. https://github.com/TU_USUARIO/clipeamos-live-analytics/settings/secrets/actions → **New repository secret**, tres veces:

| Nombre | Valor |
|---|---|
| `TIKTOK_CLIENT_KEY` | client key del sandbox |
| `TIKTOK_CLIENT_SECRET` | client secret del sandbox |
| `CLIPEAMOS_TOKENS_KEY` | contenido de `.secrets/tokens.key` (en tu PC) |

5. **Actions → "Recoger vistas TikTok" → Run workflow**. Debe terminar en verde. Después se ejecuta solo cada hora y guarda los datos en la rama `data`.

Durante las primeras 24 h el widget mostrará **"parcial"** con la ventana disponible: es lo correcto.

## D. Widget en el iPhone

1. Instala **Scriptable** (App Store, gratis): https://apps.apple.com/app/scriptable/id1405459188
2. Token de solo lectura: https://github.com/settings/personal-access-tokens/new
   * Nombre `clipeamos-widget`; caducidad: la máxima (renuévalo cada año).
   * Repository access: **Only select repositories** → `clipeamos-live-analytics`.
   * Permissions → Repository → **Contents: Read-only**. Nada más.
3. Scriptable → **+** → pega `scriptable/CLIPEAMOS.js` (Claude te dará la versión con tu usuario ya puesto) → nombre `CLIPEAMOS` → ▶ → pega el token (se guarda en el Llavero de iOS).
4. Pantalla de inicio → mantén pulsado → **Editar → Añadir widget** → Scriptable → **mediano** → mantén pulsado el widget → **Editar widget** → Script `CLIPEAMOS`.

## Uso diario

* "act. 14:23" = hora del cálculo. En rojo = dato de más de 3 h o una cuenta con error.
* **≈** = aproximado; "parcial" = ventana distinta de 24 h; sin marca = medición exacta de la ventana indicada.
* Cuenta en rojo con "!" → `python tools/authorize.py <cuenta>` y subir `secrets/tokens.enc`.

## Cambiar o añadir cuentas

Edita `config/accounts.json`, añade la cuenta como *target user* del sandbox (A.6), autorízala (B) y sube los cambios. El widget mediano muestra las 3 con más vistas; el total incluye todas.

---

## Anexo A — Si el sandbox no da datos reales

La revisión para producción exige que la app no sea de uso personal y tenga web pública con política de privacidad y términos; una herramienta privada probablemente sería rechazada. Alternativas, por orden:
1. Revisar que las cuentas estén aceptadas como *target users* y esperar 1 h.
2. TikTok Business API (cuentas Business): vistas diarias de la cuenta, con hasta 24 h de retraso (no es ventana móvil).
3. Introducir los datos a mano desde TikTok Studio (no automático).

## Anexo B — Seguridad

* Ninguna contraseña. Solo tokens OAuth, cifrados (Fernet: AES + HMAC).
* Clave de cifrado solo en tu PC (`.secrets/`, fuera de git) y en un secreto de GitHub.
* Token del widget de solo lectura, limitado a este repositorio y guardado en el Llavero de iOS.
* Revocar acceso: TikTok → Ajustes y privacidad → Seguridad → Apps y servicios.
