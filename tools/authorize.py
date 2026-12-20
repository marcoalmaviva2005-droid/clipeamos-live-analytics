"""Autoriza UNA cuenta de TikTok con OAuth oficial (Login Kit para escritorio + PKCE).

Tu nunca escribes la contrasena de TikTok aqui: inicias sesion en la web oficial
de TikTok y TikTok nos devuelve un codigo temporal que cambiamos por tokens.
Los tokens se guardan cifrados en secrets/tokens.enc.

Uso (PowerShell, desde la carpeta del proyecto):
    python tools/authorize.py cuenta1
    python tools/authorize.py cuenta1 --no-browser   (copias el enlace en una ventana InPrivate)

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
import sys
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from collector import storage, tiktok, tokens  # noqa: E402

PORT = 3455
REDIRECT_URI = f"http://localhost:{PORT}/callback/"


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("account_id", help="id de config/accounts.json, p. ej. cuenta1")
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    cfg = storage.load_config()
    acc = next((a for a in cfg["accounts"] if a["id"] == args.account_id), None)
    if not acc:
        sys.exit(f"No existe '{args.account_id}' en config/accounts.json")

    client_key = os.environ.get("TIKTOK_CLIENT_KEY") or input("Client key de tu app de TikTok: ").strip()
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET") or getpass.getpass("Client secret (oculto): ").strip()

    verifier = secrets.token_urlsafe(64)[:96]
    challenge = hashlib.sha256(verifier.encode()).hexdigest()  # TikTok exige SHA256 en hexadecimal
    state = secrets.token_urlsafe(16)
    url = tiktok.AUTHORIZE_URL + "?" + urllib.parse.urlencode({
        "client_key": client_key, "scope": tiktok.SCOPES, "response_type": "code",
        "redirect_uri": REDIRECT_URI, "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256", "disable_auto_auth": 1,
    })

    print(f"\nAutorizando '{acc['name']}' ({args.account_id}).")
    print("Abre este enlace en una ventana donde hayas iniciado sesion SOLO con esa cuenta de TikTok")
    print("(recomendado: ventana InPrivate de Edge, Ctrl+Mayus+N):\n")
    print(url + "\n")
    if not args.no_browser:
        webbrowser.open(url)

    server = HTTPServer(("localhost", PORT), _Handler)
    server.timeout = 600
    print(f"Esperando la respuesta de TikTok en {REDIRECT_URI} (maximo 10 min)...")
    server.handle_request()
    res = _Handler.result
    if not res:
        sys.exit("Tiempo agotado sin respuesta.")
    if res.get("state") != state:
        sys.exit("El parametro state no coincide: se aborta por seguridad.")
    if "code" not in res:
        sys.exit(f"TikTok devolvio un error: {res.get('error')} {res.get('error_description', '')}")

    try:
        tok = tiktok.exchange_code(client_key, client_secret, res["code"], REDIRECT_URI, verifier)
    except tiktok.TikTokError as e:
        sys.exit(f"TikTok rechazo el canje del codigo: {e}. Revisa client key/secret y vuelve a intentarlo.")
    granted = set((tok.get("scope") or "").split(","))
    missing = set(tiktok.SCOPES.split(",")) - granted
    if "video.list" in missing:
        sys.exit("No se concedio el permiso video.list: sin el no hay contadores de vistas.")
    try:
        info = tiktok.user_info(tok["access_token"])
    except tiktok.TikTokError as e:
        info = {}
        print(f"Aviso: no se pudo leer el perfil ({e})")
    who = f"@{info.get('username')}" if info.get("username") else info.get("display_name", "?")
    print(f"\nTikTok confirma la cuenta: {who}  ({info.get('display_name', '')})")
    if missing:
        print(f"Aviso: permisos no concedidos: {', '.join(sorted(missing))}")
    expected = (acc.get("handle") or "").lower()
    if info.get("username") and expected and not expected.startswith("@cuenta") \
            and "@" + info["username"].lower() != expected:
        print(f"\n*** ATENCION: esperabamos {acc['handle']} pero has iniciado sesion como {who}. ***")
        print("*** Responde N, cierra sesion en TikTok y repite con la cuenta correcta.      ***")
    if input(f"Guardar esta autorizacion como '{args.account_id}'? [s/N] ").strip().lower() != "s":
        sys.exit("Cancelado: no se ha guardado nada.")

    key_existed = tokens.LOCAL_KEY_FILE.exists() or bool(os.environ.get("CLIPEAMOS_TOKENS_KEY"))
    key = tokens.load_key(create=True)
    store = tokens.load_tokens(key)
    store[args.account_id] = tok
    tokens.save_tokens(key, store)

    if info.get("username") and acc.get("handle", "").startswith("@cuenta"):
        raw = json.loads(storage.CONFIG_FILE.read_text(encoding="utf-8"))
        for a in raw["accounts"]:
            if a["id"] == args.account_id:
                a["handle"] = "@" + info["username"]
        storage.CONFIG_FILE.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"config/accounts.json: handle actualizado a @{info['username']}")

    print(f"\nGuardado cifrado en {tokens.TOKENS_FILE.relative_to(ROOT)}.")
    if not key_existed:
        print(f"Se ha creado la clave de cifrado en {tokens.LOCAL_KEY_FILE.relative_to(ROOT)}.")
        print("Copia su contenido al secreto de GitHub CLIPEAMOS_TOKENS_KEY (ver docs/INSTALACION.md).")

    print("\n================ PRUEBA DE LA API CON DATOS REALES ================")
    import probe  # noqa: E402  (mismo directorio tools/)
    try:
        probe.run(argparse.Namespace(account_id=args.account_id, wait=0))
    except tiktok.TikTokError as e:
        print(f"ERROR de la API de TikTok: {e} (codigo {e.code}, HTTP {e.status})")


if __name__ == "__main__":
    main()
