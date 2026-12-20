# Instalación paso a paso — CLIPEAMOS LIVE ANALYTICS

Tiempo estimado: 45–60 min la primera vez. Todo es gratuito.
Nunca se te pedirá la contraseña de TikTok en ningún script: siempre inicias sesión en la web oficial.

Resumen:
1. Probar el widget en el iPhone con datos simulados (5 min).
2. Subir el proyecto a un repositorio **privado** de GitHub.
3. Crear la app de desarrollador de TikTok (sandbox).
4. Autorizar las 3 cuentas desde tu PC.
5. Guardar los 3 secretos en GitHub y lanzar la primera recogida.
6. Conectar el widget a los datos reales.

---

## 1. Probar el widget ya (datos simulados)

1. En el iPhone instala **Scriptable** (App Store, gratis, de Simon B. Støvring).
2. Abre Scriptable → **+** (nuevo script) → pega todo el contenido de `scriptable/CLIPEAMOS.js` → arriba, renombra el script a `CLIPEAMOS`.
   * Para pasarlo del PC al iPhone: envíatelo por correo/notas, o cópialo a `iCloud Drive/Scriptable/` si usas iCloud para Windows.
3. Pulsa ▶. Elige "Vista previa mediano". Verás la etiqueta roja **SIMULADO**.
4. Pantalla de inicio → mantén pulsado → **Editar → Añadir widget** → Scriptable → tamaño **mediano** → Añadir. Mantén pulsado el widget → **Editar widget** → Script: `CLIPEAMOS`; Al interactuar: `Run Script`.

Mientras `feedUrl` contenga `TU_USUARIO`, el widget enseña datos simulados.

## 2. Repositorio privado en GitHub

1. Crea cuenta en https://github.com si no tienes.
2. **New repository** → nombre `clipeamos-live-analytics` → **Private** → sin README → Create.
3. En PowerShell, en la carpeta del proyecto (sustituye TU_USUARIO):

```powershell
git remote add origin https://github.com/TU_USUARIO/clipeamos-live-analytics.git
```

```powershell
git push -u origin main
```

(El repositorio local ya está creado y con el primer commit. Git abrirá el navegador para que inicies sesión en GitHub.)

## 3. App de desarrollador de TikTok

1. Entra en https://developers.tiktok.com → **Log in** (con tu cuenta principal) → acepta los términos de desarrollador.
2. **Manage apps → Connect an app** (o "Create app"). Tipo: individual. Nombre: `CLIPEAMOS Live Analytics`. Descripción: "Panel privado de estadísticas de mis propias cuentas". Icono: cualquiera.
3. **Platforms**: marca **Desktop**.
4. **Add products**: **Login Kit**. En Login Kit → *Redirect URI* de Desktop:
   `http://localhost:3455/callback/`
5. **Scopes**: añade `user.info.basic`, `user.info.profile`, `user.info.stats`, `video.list`.
6. Arriba, cambia a **Sandbox** → **Create sandbox** (nombre `clipeamos`). Dentro del sandbox repite los pasos 3–5 si no se copian solos.
7. **Sandbox settings → Target users → Add account**: añade tus 3 cuentas de TikTok (iniciando sesión con cada una en la ventana que abre TikTok). Puede tardar hasta 1 h en activarse.
8. Copia el **Client key** y el **Client secret** del sandbox. El secret no se lo des a nadie ni lo pegues en ningún archivo.

## 4. Autorizar cada cuenta (desde tu PC)

Por cada cuenta, en PowerShell dentro de la carpeta del proyecto:

```powershell
python -m pip install -r requirements.txt
```

```powershell
python tools/authorize.py cuenta1 --no-browser
```

1. Te pedirá el *client key* y el *client secret* (este último se escribe oculto y no se guarda).
2. Copia el enlace que imprime y ábrelo en una **ventana InPrivate** de Edge (Ctrl+Mayús+N), inicia sesión en TikTok **con esa cuenta** y acepta los permisos.
3. PowerShell mostrará qué cuenta ha confirmado TikTok (`@usuario`). Escribe `s` para guardar.
4. Repite con `cuenta2` y `cuenta3` (cierra la ventana InPrivate entre una y otra para cambiar de cuenta).

Edita `config/accounts.json` y pon en `name` el nombre que quieres ver en el widget (el `handle` se rellena solo).

La primera vez se crea la clave de cifrado en `.secrets/tokens.key` (esta carpeta **no** se sube a GitHub).

**Comprobación de sandbox**: si al autorizar todo va bien pero la primera recogida (paso 5) muestra 0 vídeos o error de permisos, el sandbox no está devolviendo datos reales → ver el anexo A.

Sube los tokens cifrados:

```powershell
git add config secrets/tokens.enc; git commit -m "Autorizar cuentas"; git push
```

## 5. Secretos de GitHub y primera recogida

En GitHub → tu repositorio → **Settings → Secrets and variables → Actions → New repository secret**. Crea tres:

| Nombre | Valor |
|---|---|
| `TIKTOK_CLIENT_KEY` | client key del sandbox |
| `TIKTOK_CLIENT_SECRET` | client secret del sandbox |
| `CLIPEAMOS_TOKENS_KEY` | el contenido del archivo `.secrets/tokens.key` de tu PC |

Luego **Actions → "Recoger vistas TikTok" → Run workflow**. En 1 min debe terminar en verde y el registro mostrará cuántos vídeos tiene cada cuenta. A partir de ahí se ejecuta solo cada hora.

Durante las primeras 24 h el widget mostrará **"parcial"** con la ventana disponible (p. ej. "ventana 6 h"): es lo correcto, todavía no hay historial de 24 h.

## 6. Conectar el widget a los datos reales

1. GitHub → foto de perfil → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
   * Nombre: `clipeamos-widget`. Caducidad: la máxima que permita (apúntate renovarlo).
   * Repository access: **Only select repositories** → `clipeamos-live-analytics`.
   * Permissions → Repository → **Contents: Read-only**. Nada más.
2. En Scriptable, edita `CONFIG.feedUrl` del script: sustituye `TU_USUARIO` por tu usuario de GitHub.
3. Pulsa ▶ → te pedirá el token → pégalo (se guarda en el **Llavero de iOS**, no en el script). Para cambiarlo más tarde: ▶ → "Cambiar token de GitHub".
4. La etiqueta SIMULADO desaparece y verás los datos reales.

## Uso diario

* El widget se refresca cuando iOS lo permite (normalmente cada 15–60 min); los datos se recalculan cada hora.
* "act. 14:23" = hora en que se calcularon los datos. En rojo = dato con más de 3 h o alguna cuenta con error.
* **≈** delante de un número = aproximado; "parcial" = ventana menor/mayor de 24 h. Sin marca = medición exacta de la ventana indicada.
* Una cuenta en rojo con "!" necesita reautorización: `python tools/authorize.py cuentaX` y `git push`.

## Cambiar o añadir cuentas

1. Edita `config/accounts.json` (añade un objeto con `id` nuevo, `name`, `handle`, `enabled: true`).
2. Añade la cuenta como *target user* del sandbox (paso 3.7) y autorízala (paso 4).
3. `git add config secrets/tokens.enc; git commit -m "Nueva cuenta"; git push`.
El widget mediano muestra las 3 con más vistas; el total siempre incluye todas.

---

## Anexo A — Si el sandbox no da datos reales

1. En developers.tiktok.com, cambia la app a **Production** y rellena: URL de política de privacidad y términos (puede ser una página de GitHub Pages o Google Sites), descripción del uso ("panel privado que lee el contador de vistas de los vídeos públicos de mis propias cuentas") y un vídeo corto de demostración (graba la autorización con `tools/authorize.py` y el widget).
2. Envía a revisión. Cuando la aprueben, usa el *client key/secret* de producción en los secretos de GitHub y vuelve a autorizar las cuentas (paso 4).

## Anexo B — Seguridad

* No se guarda ninguna contraseña. Solo tokens OAuth, cifrados (Fernet: AES + HMAC) en `secrets/tokens.enc`.
* La clave de cifrado solo está en tu PC (`.secrets/`, ignorada por git) y en un secreto de GitHub.
* El token del widget es de **solo lectura** y limitado a este repositorio, guardado en el Llavero de iOS.
* Puedes revocar el acceso de la app en cualquier momento desde TikTok → Ajustes → Seguridad → Aplicaciones con permiso.
