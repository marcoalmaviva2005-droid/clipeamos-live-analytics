"""Calculo de visualizaciones de una cuenta en una ventana movil de 24 h.

TikTok no ofrece la metrica "visualizaciones recibidas por la cuenta en las
ultimas 24 h". Lo que si ofrece (Display API, scope video.list) es el contador
acumulado `view_count` de cada video publico. Por eso guardamos instantaneas
periodicas de esos contadores y calculamos:

    vistas_24h = suma por video de (contador_ahora - contador_hace_24h)
               + contador_ahora de los videos publicados dentro de la ventana

Asi se incluyen las vistas de videos antiguos, que es lo que se pide.

Casos especiales (todos se marcan, nunca se ocultan):
  * Video nuevo publicado dentro de la ventana: todas sus vistas cuentan.
  * Video que aparece pero se publico antes de la instantanea base (p. ej.
    paso de privado a publico): no sabemos cuantas vistas recibio dentro de la
    ventana -> no se suma y la cifra pasa a "aprox".
  * Video que desaparece (borrado u oculto): sus vistas de la ventana se
    pierden -> la cifra pasa a "aprox".
  * Contador que baja (TikTok depura vistas): esa diferencia se cuenta como 0
    y la cifra pasa a "aprox".
  * Si no existe una instantanea completa a ~24 h de distancia, la ventana real
    se indica en minutos y la calidad es "parcial".
"""
from __future__ import annotations

TARGET_S = 24 * 3600
EXACT_TOL_S = 20 * 60      # ventana real entre 23h40 y 24h20 -> "exacta"
APPROX_TOL_S = 2 * 3600    # entre 22h y 26h -> como mucho "aprox"

QUALITY_ORDER = ["exacta", "aprox", "parcial", "sin_datos"]


def worst_quality(qualities):
    qs = [q for q in qualities if q]
    if not qs:
        return "sin_datos"
    return max(qs, key=QUALITY_ORDER.index)


def delta_between(base: dict, cur: dict, created: dict) -> dict:
    """Vistas recibidas entre dos instantaneas completas de una cuenta.

    base/cur: {"t": unix_s, "v": {video_id: view_count}}
    created:  {video_id: create_time_unix_s}
    """
    bt, bv, cv = base["t"], base["v"], cur["v"]
    views = 0
    new_videos = unknown_videos = negative = 0
    for vid, now in cv.items():
        if vid in bv:
            d = now - bv[vid]
            if d < 0:
                negative += 1
                d = 0
            views += d
        else:
            ct = created.get(vid)
            if ct is not None and ct >= bt:
                views += now
                new_videos += 1
            else:
                unknown_videos += 1
    removed = sum(1 for vid in bv if vid not in cv)
    return {
        "views": views,
        "new_videos": new_videos,
        "unknown_videos": unknown_videos,
        "removed_videos": removed,
        "negative_adjustments": negative,
    }


def pick_baseline(snapshots: list, cur_t: int):
    """Instantanea completa cuya distancia a cur_t se acerque mas a 24 h."""
    older = [s for s in snapshots if s.get("ok") and s["t"] < cur_t]
    if not older:
        return None
    return min(older, key=lambda s: abs((cur_t - s["t"]) - TARGET_S))


def rolling_24h(snapshots: list, created: dict) -> dict:
    """Resultado para la ultima instantanea completa de la cuenta."""
    complete = sorted((s for s in snapshots if s.get("ok")), key=lambda s: s["t"])
    if not complete:
        return {"views": None, "quality": "sin_datos", "window_minutes": 0,
                "measured_at": None, "baseline_at": None, "notes": ["Sin instantaneas completas todavia"]}
    cur = complete[-1]
    base = pick_baseline(complete, cur["t"])
    if base is None:
        return {"views": None, "quality": "sin_datos", "window_minutes": 0,
                "measured_at": cur["t"], "baseline_at": None,
                "notes": ["Acumulando historial: hace falta una segunda instantanea"]}

    d = delta_between(base, cur, created)
    window = cur["t"] - base["t"]
    off = abs(window - TARGET_S)
    notes = []
    anomalies = False
    if d["removed_videos"]:
        anomalies = True
        notes.append(f"{d['removed_videos']} video(s) ya no publicos: sus vistas de la ventana no se cuentan")
    if d["unknown_videos"]:
        anomalies = True
        notes.append(f"{d['unknown_videos']} video(s) aparecidos sin historial: no se suman")
    if d["negative_adjustments"]:
        anomalies = True
        notes.append(f"{d['negative_adjustments']} contador(es) bajaron (depuracion de TikTok): cuentan 0")

    if off > APPROX_TOL_S:
        quality = "parcial"
        hours = window / 3600
        if window < TARGET_S:
            notes.insert(0, f"Historial insuficiente: ventana de solo {hours:.1f} h")
        else:
            notes.insert(0, f"Hueco en la recogida: ventana de {hours:.1f} h")
    elif off > EXACT_TOL_S or anomalies:
        quality = "aprox"
    else:
        quality = "exacta"

    return {
        "views": d["views"],
        "quality": quality,
        "window_minutes": round(window / 60),
        "measured_at": cur["t"],
        "baseline_at": base["t"],
        "new_videos": d["new_videos"],
        "notes": notes,
    }


def hourly_series(snapshots: list, created: dict, end_t: int, hours: int = 24) -> dict:
    """Vistas por hora (cubos UTC) a partir de pares consecutivos de instantaneas.

    Devuelve {hora_inicio_unix: vistas}. Un intervalo se asigna a la hora en
    que termina. Las horas sin datos no aparecen.
    """
    complete = sorted((s for s in snapshots if s.get("ok")), key=lambda s: s["t"])
    start = end_t - hours * 3600
    out = {}
    for a, b in zip(complete, complete[1:]):
        if b["t"] <= start or b["t"] > end_t:
            continue
        if b["t"] - a["t"] > 3 * 3600:   # hueco demasiado grande para repartir por horas
            continue
        bucket = b["t"] - b["t"] % 3600
        out[bucket] = out.get(bucket, 0) + delta_between(a, b, created)["views"]
    return out
