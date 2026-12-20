"""Autoriza UNA cuenta de TikTok con OAuth oficial (Login Kit para escritorio + PKCE).

Tu nunca escribes la contrasena de TikTok aqui: inicias sesion en la web oficial
de TikTok y TikTok nos devuelve un codigo temporal que cambiamos por tokens.
Los tokens se guardan cifrados en secrets/tokens.enc.

Uso (PowerShell, desde la carpeta del proyecto):
    python tools/authorize.py                 (todas las cuentas que falten, una tras otra)
    python tools/authorize.py almaviva        (solo esa)
La autorizacion se guarda en la cuenta con la que se inicie sesion (se comprueba con TikTok).

Variables opcionales: TIKTOK_CLIENT_KEY (si no, se pregunta) y TIKTOK_CLIENT_SECRET
(si no, se pide de forma oculta; no se guarda en disco).
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import secrets
import socket
import sys
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from collector import storage, tiktok, tokens  # noqa: E402

PORT = 3455
REDIRECT_URI = f"http://localhost:{PORT}/callback/"


class _DualStackServer(HTTPServer):
    address_family = socket.AF_INET6
    allow_reuse_address = False  # que falle si otro proceso ocupa el puerto, en vez de robarle la respuesta

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


class _Handler(BaseHTTPRequestHandler):
    result: dict = {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.rstrip("/") != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        _Handler.result = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        ok = "code" in _Handler.result
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        msg = "Autorizacion recibida. Ya puedes cerrar esta pestana y volver a PowerShell." if ok \
            else "TikTok no devolvio el codigo. Vuelve a PowerShell para ver el error."
        self.wfile.write(f"<html><body style='background:#000;color:#fff;font:20px sans-serif;padding:40px'>"
                         f"<b style='color:#ff3040'>CLIPEAMOS</b><p>{msg}</p></body></html>".encode())

    def log_message(self, *args):
        pass


APP_FILE = ROOT / ".secrets" / "tiktok_app.json"  # fuera de git (.gitignore: .secrets/)


def _ask(name, check):
    while True:
        value = input(f"Pega aqui el {name} del SANDBOX y pulsa Enter: ").strip()
        problem = check(value)
        if not problem:
            return value
        print(f"   {problem} Vuelve a copiarlo desde Sandbox -> CLIPEAMOS -> Credentials.")


def app_credentials():
    """Client key/secret del Sandbox: se piden UNA vez y se guardan solo en este PC (.secrets/)."""
    if os.environ.get("TIKTOK_CLIENT_KEY") and os.environ.get("TIKTOK_CLIENT_SECRET"):
        return os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"]
    if APP_FILE.exists():
        d = json.loads(APP_FILE.read_text(encoding="utf-8"))
        return d["client_key"], d["client_secret"]
    print("Necesito el Client key y el Client secret del SANDBOX (pulsa el ojo para verlos).")
    print("Para pegar: clic derecho dentro de esta ventana.\n")
    key = _ask("Client key", lambda v: None if v.startswith("sb") and len(v) >= 12 and " " not in v
               else "No parece el Client key del Sandbox (empieza por 'sb').")
    secret = _ask("Client secret", lambda v: None if len(v) >= 24 and " " not in v and v != key
                  else "No parece un Client secret (unos 32 caracteres, distinto del key).")
    APP_FILE.parent.mkdir(exist_ok=True)
    APP_FILE.write_text(json.dumps({"client_key": key, "client_secret": secret}), encoding="utf-8")
    os.system("cls" if os.name == "nt" else "clear")  # no dejar el secret a la vista
    print(f"Credenciales guardadas solo en este PC ({APP_FILE.relative_to(ROOT)}, fuera de git).")
    return key, secret


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("account_ids", nargs="*", help="ids de config/accounts.json; sin nada = todas las que falten")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    cfg = storage.load_config()
    enabled = [a for a in cfg["accounts"] if a.get("enabled", True)]
    if args.account_ids:
        unknown = set(args.account_ids) - {a["id"] for a in enabled}
        if unknown:
            sys.exit(f"No existe {', '.join(sorted(unknown))} en config/accounts.json")
        pending = [a for a in enabled if a["id"] in args.account_ids]
    else:
        try:
            done = set(tokens.load_tokens(tokens.load_key()))
        except RuntimeError:
            done = set()
        pending = [a for a in enabled if a["id"] not in done] or enabled

    client_key, client_secret = app_credentials()
    # Solo en memoria de este proceso (la prueba los usa si tiene que refrescar el token)
    os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"] = client_key, client_secret

    while pending:
        print("\nCuentas pendientes: " + ", ".join(a["handle"] or a["id"] for a in pending))
        saved = authorize_one(cfg, pending, client_key, client_secret, args.no_browser)
        if saved:
            pending = [a for a in pending if a["id"] != saved]
        if pending:
            print("\nSiguiente cuenta. Si el navegador vuelve a entrar con una cuenta ya autorizada,")
            print("en la pagina de TikTok cierra sesion o cambia de cuenta antes de aceptar.")
            if input("Pulsa Enter para continuar (o escribe 'no' para terminar)... ").strip().lower() == "no":
                break
    print("\nListo. Cuentas autorizadas guardadas cifradas en secrets/tokens.enc.")


def authorize_one(cfg, pending, client_key, client_secret, no_browser):
    """Autoriza la cuenta con la que se inicie sesion y la guarda en su id. Devuelve el id o None."""
    acc = pending[0]
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = hashlib.sha256(verifier.encode()).hexdigest()  # TikTok exige SHA256 en hexadecimal
    state = secrets.token_urlsafe(16)
    url = tiktok.AUTHORIZE_URL + "?" + urllib.parse.urlencode({
        "client_key": client_key, "scope": tiktok.SCOPES, "response_type": "code",
        "redirect_uri": REDIRECT_URI, "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256", "disable_auto_auth": 1,
    })

    print(f"\nInicia sesion en TikTok con una de las cuentas pendientes (por ejemplo {acc['handle']}) y acepta.")
    print("Si el navegador no se abre, copia este enlace:\n")
    print(url + "\n")
    if not no_browser:
        webbrowser.open(url)

    server = _DualStackServer(("::", PORT), _Handler)  # localhost por IPv4 y por IPv6
    server.timeout = 5
    print(f"Esperando la respuesta de TikTok en {REDIRECT_URI} (maximo 10 min)...")
    deadline = time.time() + 600
    while not _Handler.result and time.time() < deadline:
        server.handle_request()  # ignora peticiones sueltas (favicon, recargas) hasta recibir el codigo
    server.server_close()
    res = _Handler.result
    _Handler.result = {}
    if not res:
        print("Tiempo agotado sin respuesta.")
        return None
    if res.get("state") != state:
        sys.exit("El parametro state no coincide: se aborta por seguridad.")
    if "code" not in res:
        print(f"TikTok devolvio un error: {res.get('error')} {res.get('error_description', '')}")
        return None

    try:
        tok = tiktok.exchange_code(client_key, client_secret, res["code"], REDIRECT_URI, verifier)
    except tiktok.TikTokError as e:
        sys.exit(f"TikTok rechazo el canje del codigo: {e}. Revisa client key/secret y vuelve a intentarlo.")
    granted = set((tok.get("scope") or "").split(","))
    missing = set(tiktok.SCOPES.split(",")) - granted
    if "video.list" in missing:
        print("No se concedio el permiso video.list: sin el no hay contadores de vistas. Repite y acepta todo.")
        return None
    try:
        info = tiktok.user_info(tok["access_token"])
    except tiktok.TikTokError as e:
        info = {}
        print(f"Aviso: no se pudo leer el perfil ({e})")
    who = f"@{info.get('username')}" if info.get("username") else info.get("display_name", "?")
    print(f"\nTikTok confirma la cuenta: {who}  ({info.get('display_name', '')})")
    if missing:
        print(f"Aviso: permisos no concedidos: {', '.join(sorted(missing))}")

    # Se guarda en la cuenta configurada cuyo handle coincide con la sesion iniciada.
    match = next((a for a in cfg["accounts"]
                  if info.get("username") and (a.get("handle") or "").lower() == "@" + info["username"].lower()), None)
    if not match:
        print(f"{who} no es ninguna de las cuentas de config/accounts.json: no se guarda.")
        return None
    aid = match["id"]

    key_existed = tokens.LOCAL_KEY_FILE.exists() or bool(os.environ.get("CLIPEAMOS_TOKENS_KEY"))
    key = tokens.load_key(create=True)
    store = tokens.load_tokens(key)
    store[aid] = tok
    tokens.save_tokens(key, store)
    print(f"Guardada como '{aid}', cifrada en {tokens.TOKENS_FILE.relative_to(ROOT)}.")
    if not key_existed:
        print(f"Se ha creado la clave de cifrado en {tokens.LOCAL_KEY_FILE.relative_to(ROOT)}.")

    print(f"\n========== PRUEBA DE LA API CON DATOS REALES: {who} ==========")
    import probe  # noqa: E402  (mismo directorio tools/)
    try:
        probe.run(argparse.Namespace(account_id=aid, wait=0))
    except tiktok.TikTokError as e:
        print(f"ERROR de la API de TikTok: {e} (codigo {e.code}, HTTP {e.status})")
    return aid


if __name__ == "__main__":
    main()
