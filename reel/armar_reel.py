#!/usr/bin/env python3
"""
Reel "Un camino con corazón" — flashes de naturaleza + cierre de venta.

Uso:
    python3 reel/armar_reel.py                       # usa los clips de reel/clips/
    python3 reel/armar_reel.py --musica cancion.mp3  # con música
    python3 reel/armar_reel.py --flash 9 --corte 0.35

Pone tus videos (.mp4 .mov .webm) y/o fotos (.jpg .png .webp) en reel/clips/.
Sale un MP4 vertical 1080x1920, 30 fps, listo para subir a Instagram.
Necesita: ffmpeg y Pillow.
"""
import argparse
import math
import random
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30

# Paleta y tipografías de la marca (docs/BRIEF.md, globals.css)
VERDE, CREMA, FONDO = "#5b6440", "#f6ebd8", "#f1ece6"
MALVA, NARANJA, TEXTO = "#c295b3", "#e0a358", "#353535"
F_SANS = AQUI / "fuentes/opensauce-500.ttf"
F_SERIF = AQUI / "fuentes/cormorant-italic.ttf"
F_SERIF_N = AQUI / "fuentes/cormorant.ttf"

# Cada tarjeta: (líneas, duración s, tipografía, tamaño máx, tracking px, color)
# Las 4 primeras flotan sobre clips de naturaleza oscurecidos; la última es el cierre
# de marca sobre crema. Zona segura de Instagram: texto al centro.
TARJETAS = [
    (["Este fin de semana"], 1.4, F_SANS, 104, 0, CREMA),
    (["Retiro inmersivo", "en la naturaleza"], 2.0, F_SANS, 104, 0, CREMA),
    (["Queda un solo lugar"], 1.6, F_SANS, 104, 0, CREMA),
    (["Dejá de pensarla", "tanto y vení"], 2.3, F_SANS, 104, 0, CREMA),
]
FINAL = -1   # el cierre de marca ahora lo arma hacer_cierre()

# Cierre: la fecha y el lugar aparecen con un clic de mouse.
FECHA = "12 y 13 de diciembre"
LUGAR = "Diego Gaynor"
CIERRE_DUR = 6.0      # s
T_CLIC = 1.45         # s dentro del cierre en que se hace el clic
VIDS = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
FOTOS = {".jpg", ".jpeg", ".png", ".webp"}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg falló:\n{' '.join(map(str, cmd))}\n{r.stderr[-1500:]}")
    return r.stdout


def duracion(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip() or 0)


ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
       "-r", str(FPS), "-an"]
# Look limpio: un poco de contraste y color, grano muy fino de película.
GRADO = "eq=contrast=1.05:saturation=1.08"
CUADRO = f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W*2}:{H*2},setsar=1"


def zoom_expr(n, k):
    """Golpe de zoom: alterna entrar y salir para que cada corte empuje distinto."""
    return f"1+0.04*on/{n}"


def vf_corte(dur, k, flash):
    n = max(2, int(dur * FPS))
    vf = (f"fps={FPS},{CUADRO},"
          f"zoompan=z='{zoom_expr(n, k)}':d=1:s={W}x{H}:fps={FPS}"
          f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',{GRADO}")
    return vf


def segmento_video(src, inicio, dur, out, k, flash):
    run(["ffmpeg", "-y", "-ss", f"{inicio:.2f}", "-t", f"{dur:.2f}", "-i", str(src),
         "-vf", vf_corte(dur, k, flash), "-t", f"{dur:.2f}", *ENC, str(out)])


def segmento_foto(src, dur, out, k, flash):
    run(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-vf", vf_corte(dur, k, flash),
         "-t", f"{dur:.2f}", *ENC, str(out)])


def ritmo_trailer(total, inicio, minimo):
    """Cortes que se aceleran como el montaje de un trailer: largo → relámpago."""
    durs, t, d = [], 0.0, inicio
    while t < total:
        d = max(minimo, d * 0.92)
        d = round(d * 30) / 30
        durs.append(d)
        t += d
    return durs


def hacer_flashes(clips_dir, total, corte, minimo, tmp, semilla):
    archivos = sorted(p for p in clips_dir.iterdir() if p.suffix.lower() in VIDS | FOTOS)
    if not archivos:
        sys.exit(f"No hay clips en {clips_dir}. Poné ahí tus videos/fotos de naturaleza.")
    rnd = random.Random(semilla)
    durs = ritmo_trailer(total, corte, minimo)
    largo = {f: (duracion(f) if f.suffix.lower() in VIDS else 0.0) for f in archivos}
    # Orden sin repetir: primero cada archivo una vez; las vueltas siguientes solo usan
    # los videos largos (así el segundo tramo es otro y no se nota la repetición).
    orden, previo, vuelta = [], None, 0
    while len(orden) < len(durs):
        lote = [f for f in archivos if vuelta == 0 or largo[f] >= 6.0] or archivos[:]
        rnd.shuffle(lote)
        if lote[0] == previo and len(lote) > 1:
            lote[0], lote[-1] = lote[-1], lote[0]
        orden += lote
        previo = lote[-1]
        vuelta += 1
    usados, segs = {}, []
    for i, (f, dur) in enumerate(zip(orden, durs)):
        out = tmp / f"flash_{i:03d}.mp4"
        flash = False
        if f.suffix.lower() in VIDS:
            d = largo[f]
            veces = usados.get(f, 0)
            usados[f] = veces + 1
            # primera vez: tramo de la primera mitad; segunda: de la segunda mitad
            lo, hi = [(0.05, 0.40), (0.55, 0.85), (0.40, 0.55)][veces % 3]
            ini = rnd.uniform(lo, hi) * max(0.0, d - dur - 0.1)
            segmento_video(f, ini, dur, out, i, flash)
        else:
            segmento_foto(f, dur, out, i, flash)
        segs.append(out)
    print(f"{len(segs)} cortes de {durs[0]:.2f}s a {durs[-1]:.2f}s")
    return segs, archivos


def ancho(f, t, tr):
    return f.getlength(t) + tr * (len(t) - 1)


def ajustar_fuente(ruta, lineas, ancho_max, tam_max, tr):
    tam = tam_max
    while tam > 36:
        f = ImageFont.truetype(str(ruta), tam)
        if max(ancho(f, t, tr) for t in lineas) <= ancho_max:
            return f
        tam -= 4
    return ImageFont.truetype(str(ruta), 36)


def dibujar(d, x, y, t, f, tr, fill):
    for ch in t:
        d.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + tr


def capa_texto(lineas, fuente, color, tr, sombra):
    """Texto centrado en una capa transparente del tamaño del cuadro."""
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    asc, desc = fuente.getmetrics()
    alto = int((asc + desc) * 1.0)
    y0 = (H - alto * len(lineas)) // 2 - 30
    if sombra:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        for i, t in enumerate(lineas):
            dibujar(ds, (W - ancho(fuente, t, tr)) / 2, y0 + i * alto + 4, t, fuente, tr, (0, 0, 0, 150))
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        capa = Image.alpha_composite(capa, sh)
    d = ImageDraw.Draw(capa)
    for i, t in enumerate(lineas):
        dibujar(d, (W - ancho(fuente, t, tr)) / 2, y0 + i * alto, t, fuente, tr, color)
    return capa


def fondo_tarjeta(clips, dur, tmp, idx, rnd):
    """Clip de naturaleza oscurecido y suave para que el texto respire encima."""
    f = rnd.choice(clips)
    out = tmp / f"fondo_{idx}.mp4"
    vf = (f"fps={FPS},{CUADRO},"
          f"zoompan=z='1.0+0.06*on/{int(dur*FPS)}':d=1:s={W}x{H}:fps={FPS}"
          f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',"
          f"gblur=sigma=2.5,eq=brightness=-0.20:contrast=1.04:saturation=1.0")
    if f.suffix.lower() in VIDS:
        d = duracion(f)
        run(["ffmpeg", "-y", "-ss", f"{max(0, d*rnd.uniform(0.1, 0.6)):.2f}", "-t", f"{dur:.2f}",
             "-i", str(f), "-vf", vf, "-t", f"{dur:.2f}", *ENC, str(out)])
    else:
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(f), "-vf", vf, "-t", f"{dur:.2f}", *ENC, str(out)])
    return out


def hacer_tarjeta(idx, spec, tmp, clips, rnd):
    lineas, dur, ruta, tam, tr, color = spec
    final = idx == FINAL
    fuente = ajustar_fuente(ruta, lineas, W - 200, tam, tr)
    texto = capa_texto(lineas, fuente, color, tr, sombra=not final)
    decor = None
    if final:
        decor = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(decor)
        d.rounded_rectangle((W / 2 - 60, H / 2 - 330, W / 2 + 60, H / 2 - 318), radius=6, fill=MALVA)
        d.rounded_rectangle((W / 2 - 60, H / 2 + 300, W / 2 + 60, H / 2 + 312), radius=6, fill=MALVA)
    n = int(dur * FPS)
    carpeta = tmp / f"tarjeta_{idx}"
    carpeta.mkdir()
    for k in range(n):
        t = k / max(1, n - 1)
        esc = 1.0 + 0.03 * t                       # empuje muy lento
        alfa = min(1.0, (k + 1) / 8)                # fundido suave de 8 cuadros
        w2, h2 = int(W * esc), int(H * esc)
        capa = texto.resize((w2, h2), Image.BILINEAR)
        capa = capa.crop(((w2 - W) // 2, (h2 - H) // 2, (w2 - W) // 2 + W, (h2 - H) // 2 + H))
        if alfa < 1.0:
            capa.putalpha(capa.getchannel("A").point(lambda v: int(v * alfa)))
        cuadro = Image.new("RGBA", (W, H), FONDO if final else (0, 0, 0, 0))
        if decor:
            cuadro = Image.alpha_composite(cuadro, decor)
        cuadro = Image.alpha_composite(cuadro, capa)
        cuadro.save(carpeta / f"{k:04d}.png")
    out = tmp / f"tarjeta_{idx}.mp4"
    if final:
        run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(carpeta / "%04d.png"),
             "-vf", "format=rgb24", *ENC, str(out)])
    else:
        bg = fondo_tarjeta(clips, dur, tmp, idx, rnd)
        run(["ffmpeg", "-y", "-i", str(bg), "-framerate", str(FPS), "-i", str(carpeta / "%04d.png"),
             "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p",
             "-t", f"{dur:.2f}", *ENC, str(out)])
    shutil.rmtree(carpeta)
    return out



def flecha(escala=7, ss=4):
    """Puntero de mouse clásico (blanco con borde negro y sombra). Devuelve (imagen, pad)."""
    pts = [(0, 0), (0, 17), (4.5, 13), (7.5, 20), (10, 19), (7, 12.5), (12.5, 12.5)]
    pad = 14 * ss
    w, h = int(14 * escala * ss) + 2 * pad, int(22 * escala * ss) + 2 * pad
    xy = [(pad + x * escala * ss, pad + y * escala * ss) for x, y in pts]
    sombra = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).polygon([(x + 3 * ss, y + 6 * ss) for x, y in xy], fill=(0, 0, 0, 110))
    sombra = sombra.filter(ImageFilter.GaussianBlur(5 * ss))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon(xy, fill=(20, 20, 20, 255), outline=(20, 20, 20, 255), width=int(2.6 * ss))
    d.polygon(xy, fill=(255, 255, 255, 255))
    img = Image.alpha_composite(sombra, img)
    img = img.resize((w // ss, h // ss), Image.LANCZOS)
    return img, pad // ss


def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def pegar(base, capa, cx, cy, escala=1.0, alfa=1.0):
    """Pega `capa` centrada en (cx, cy) con escala y opacidad."""
    if escala != 1.0:
        capa = capa.resize((max(1, int(capa.width * escala)), max(1, int(capa.height * escala))), Image.BILINEAR)
    if alfa < 1.0:
        capa = capa.copy()
        capa.putalpha(capa.getchannel("A").point(lambda v: int(v * alfa)))
    base.alpha_composite(capa, (int(cx - capa.width / 2), int(cy - capa.height / 2)))


def hacer_cierre(tmp):
    """Marca arriba; el cursor llega, hace clic y aparecen la fecha y el lugar."""
    n = int(CIERRE_DUR * FPS)
    marca = ["UN CAMINO", "CON CORAZÓN"]
    f_marca = ajustar_fuente(F_SANS, marca, W - 200, 84, 12)
    capa_marca = capa_texto(marca, f_marca, VERDE, 12, sombra=False)
    # píldora con la fecha
    f_fecha = ImageFont.truetype(str(F_SANS), 66)
    pw, ph = int(f_fecha.getlength(FECHA)) + 150, 170
    pil = Image.new("RGBA", (pw + 40, ph + 40), (0, 0, 0, 0))
    dp = ImageDraw.Draw(pil)
    dp.rounded_rectangle((20, 20, 20 + pw, 20 + ph), radius=ph // 2, fill=VERDE)
    asc, desc = f_fecha.getmetrics()
    dp.text((20 + (pw - f_fecha.getlength(FECHA)) / 2, 20 + (ph - asc - desc) / 2 - 2), FECHA, font=f_fecha, fill=CREMA)
    # lugar
    f_lugar = ImageFont.truetype(str(F_SANS), 60)
    lug = Image.new("RGBA", (int(f_lugar.getlength(LUGAR)) + 40, 100), (0, 0, 0, 0))
    ImageDraw.Draw(lug).text((20, 10), LUGAR, font=f_lugar, fill=TEXTO)
    cur, pad = flecha()
    PX, PY = W // 2, 1010            # centro de la píldora
    LY = 1180                        # centro del lugar
    A, C, D = (1180, 1560), (PX + 70, PY + 30), (930, 1290)   # entrada, clic, salida del cursor
    carpeta = tmp / "cierre"
    carpeta.mkdir()
    for k in range(n):
        t = k / FPS
        cuadro = Image.new("RGBA", (W, H), FONDO)
        a_marca = min(1.0, k / 10)
        m = capa_marca.copy()
        m.putalpha(m.getchannel("A").point(lambda v: int(v * a_marca)))
        cuadro.alpha_composite(m, (0, -300))
        # píldora (aparece con el clic)
        tt = t - T_CLIC
        if tt >= 0:
            pop = 0.88 + 0.12 * ease_out(tt / 0.12) + 0.05 * math.sin(min(1, tt / 0.3) * math.pi)
            pegar(cuadro, pil, PX, PY, pop, min(1.0, tt / 0.06))
            tl = tt - 0.22
            if tl >= 0:
                pegar(cuadro, lug, PX, LY + 14 * (1 - ease_out(tl / 0.3)), 1.0, min(1.0, tl / 0.25))
            # onda del clic
            if tt < 0.55:
                r = 16 + 130 * ease_out(tt / 0.55)
                onda = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
                ImageDraw.Draw(onda).ellipse((200 - r, 200 - r, 200 + r, 200 + r),
                                             outline=MALVA + f"{int(210 * (1 - tt / 0.55)):02x}", width=7)
                cuadro.alpha_composite(onda, (C[0] - 200, C[1] - 200))
        # cursor
        if t < 0.35:
            pos, al = A, 0.0
        elif t < T_CLIC - 0.1:
            u = ease_out((t - 0.35) / (T_CLIC - 0.1 - 0.35))
            pos = (A[0] + (C[0] - A[0]) * u, A[1] + (C[1] - A[1]) * u + 70 * math.sin(u * math.pi) * (1 - u))
            al = min(1.0, (t - 0.35) / 0.12)
        elif t < T_CLIC + 0.5:
            pos, al = C, 1.0
        else:
            u = ease_io((t - T_CLIC - 0.5) / 0.9)
            pos = (C[0] + (D[0] - C[0]) * u, C[1] + (D[1] - C[1]) * u)
            al = 1.0 - ease_io((t - 3.4) / 0.6)
        esc = 1.0
        if T_CLIC <= t < T_CLIC + 0.2:             # el cursor se hunde al hacer clic
            esc = 1 - 0.14 * math.sin((t - T_CLIC) / 0.2 * math.pi)
        if al > 0:
            pegar(cuadro, cur, pos[0] - pad + cur.width / 2, pos[1] - pad + cur.height / 2, esc, al)
        cuadro.convert("RGB").save(carpeta / f"{k:04d}.png")
    out = tmp / "cierre.mp4"
    run(["ffmpeg", "-y", "-framerate", str(FPS), "-i", str(carpeta / "%04d.png"), *ENC, str(out)])
    shutil.rmtree(carpeta)
    return out


def clic_audio(ruta, total, t_clic, sr=48000):
    """Clic de mouse sintetizado: botón que baja (más fuerte) y sube (más suave)."""
    rng = np.random.default_rng(3)
    y = np.zeros(int(total * sr) + sr, dtype=np.float64)

    def toque(t0, amp, f):
        L = int(0.07 * sr)
        x = np.arange(L) / sr
        ruido = np.diff(rng.standard_normal(L + 1)) * np.exp(-x / 0.0022)
        tono = np.sin(2 * np.pi * f * x) * np.exp(-x / 0.0035)
        golpe = np.sin(2 * np.pi * 240 * x) * np.exp(-x / 0.010)
        s_ = amp * (0.55 * ruido / 1.6 + 0.45 * tono + 0.35 * golpe)
        i = int(t0 * sr)
        y[i:i + L] += s_

    toque(t_clic, 0.9, 1900)
    toque(t_clic + 0.095, 0.5, 2500)
    y = np.clip(y / max(1e-9, np.abs(y).max()) * 0.85, -1, 1)
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((y * 32767).astype("<i2").tobytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--clips", type=Path, default=AQUI / "clips", help="carpeta con tus videos/fotos")
    ap.add_argument("--salida", type=Path, default=AQUI / "reel_un_camino_con_corazon.mp4")
    ap.add_argument("--flash", type=float, default=11.7, help="segundos de flashes de naturaleza")
    ap.add_argument("--corte", type=float, default=0.6, help="largo del primer corte (s); después se acelera")
    ap.add_argument("--minimo", type=float, default=0.2, help="largo del corte más rápido (s)")
    ap.add_argument("--musica", type=Path, help="audio opcional (mp3/m4a/wav)")
    ap.add_argument("--semilla", type=int, default=7, help="cambia el orden de los flashes")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory(prefix="reel_") as t:
        tmp = Path(t)
        partes, archivos = hacer_flashes(a.clips, a.flash, a.corte, a.minimo, tmp, a.semilla)
        rnd = random.Random(a.semilla + 1)
        partes += [hacer_tarjeta(i, s, tmp, archivos, rnd) for i, s in enumerate(TARJETAS)]
        t_antes = sum(duracion(p) for p in partes)
        partes.append(hacer_cierre(tmp))
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{p}'\n" for p in partes))
        crudo = tmp / "crudo.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(crudo)])
        total = duracion(crudo)
        clic = tmp / "clic.wav"
        clic_audio(clic, total, t_antes + T_CLIC)
        cmd = ["ffmpeg", "-y", "-i", str(crudo), "-i", str(clic)]
        if a.musica:   # música abajo, el clic encima
            cmd += ["-i", str(a.musica), "-filter_complex",
                    f"[2:a]volume=0.55,afade=t=in:d=0.3,afade=t=out:st={total-1.2:.2f}:d=1.2[m];"
                    "[1:a][m]amix=inputs=2:duration=first:dropout_transition=0,volume=2[a]",
                    "-map", "0:v", "-map", "[a]"]
        else:
            cmd += ["-map", "0:v", "-map", "1:a"]
        cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}"]
        cmd += ["-movflags", "+faststart", str(a.salida)]
        run(cmd)
    print(f"Listo: {a.salida}  ({total:.1f} s)")


if __name__ == "__main__":
    main()
