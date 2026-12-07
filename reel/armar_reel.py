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
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 30

# Paleta y tipografías de la marca (docs/BRIEF.md, globals.css)
VERDE, CREMA, FONDO = "#5b6440", "#f6ebd8", "#f1ece6"
MALVA, NARANJA, TEXTO = "#c295b3", "#e0a358", "#353535"
F_SANS = AQUI / "fuentes/opensauce-700.ttf"
F_SERIF = AQUI / "fuentes/cormorant-italic.ttf"
F_SERIF_N = AQUI / "fuentes/cormorant.ttf"

# Cada tarjeta: (líneas, duración s, tipografía, tamaño máx, tracking px, color)
# Las 4 primeras flotan sobre clips de naturaleza oscurecidos; la última es el cierre
# de marca sobre crema. Zona segura de Instagram: texto al centro.
TARJETAS = [
    (["ESTE FIN", "DE SEMANA"], 1.3, F_SANS, 84, 14, CREMA),
    (["retiro inmersivo", "en la naturaleza"], 2.0, F_SERIF, 150, 0, CREMA),
    (["QUEDA UN", "SOLO LUGAR"], 1.7, F_SANS, 92, 16, CREMA),
    (["dejá de pensarla", "tanto y vení"], 2.2, F_SERIF, 150, 0, CREMA),
    (["UN CAMINO", "CON CORAZÓN"], 3.0, F_SERIF_N, 170, 10, VERDE),
]
FINAL = len(TARJETAS) - 1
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


ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
       "-r", str(FPS), "-an"]
# Look de "flash": un poco más de contraste y color, y un destello blanco al cortar.
GRADO = "eq=contrast=1.08:saturation=1.18:brightness=0.01"
CUADRO = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"


def segmento_video(src, inicio, dur, out):
    # zoom suave hacia adentro durante el corte
    zoom = (f"zoompan=z='1+0.06*on/{int(dur*FPS)}':d=1:s={W}x{H}:fps={FPS}"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'")
    vf = (f"fps={FPS},{CUADRO},{zoom},{GRADO},"
          f"fade=t=in:st=0:d=0.1:color=white")
    run(["ffmpeg", "-y", "-ss", f"{inicio:.2f}", "-t", f"{dur:.2f}", "-i", str(src),
         "-vf", vf, "-t", f"{dur:.2f}", *ENC, str(out)])


def segmento_foto(src, dur, out, k):
    n = int(dur * FPS)
    sentido = "1+0.10*on/%d" % n if k % 2 == 0 else "1.10-0.10*on/%d" % n
    vf = (f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
          f"zoompan=z='{sentido}':d={n}:s={W}x{H}:fps={FPS}"
          f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',{GRADO},"
          f"fade=t=in:st=0:d=0.1:color=white")
    run(["ffmpeg", "-y", "-loop", "1", "-i", str(src), "-vf", vf,
         "-t", f"{dur:.2f}", *ENC, str(out)])


def hacer_flashes(clips_dir, total, corte, tmp, semilla):
    vids = VIDS
    archivos = sorted(p for p in clips_dir.iterdir() if p.suffix.lower() in VIDS | FOTOS)
    if not archivos:
        sys.exit(f"No hay clips en {clips_dir}. Poné ahí tus videos/fotos de naturaleza.")
    rnd = random.Random(semilla)
    n = max(1, round(total / corte))
    # reparto parejo: da la vuelta por todos los archivos las veces que haga falta
    orden = []
    while len(orden) < n:
        lote = archivos[:]
        rnd.shuffle(lote)
        orden += lote
    orden = orden[:n]
    usados = {}
    segs = []
    for i, f in enumerate(orden):
        out = tmp / f"flash_{i:03d}.mp4"
        # largo del corte con un poco de variación para que se sienta ágil
        dur = round(corte * rnd.choice([0.8, 1.0, 1.0, 1.25]), 2)
        if f.suffix.lower() in vids:
            d = duracion(f)
            veces = usados.get(f, 0)
            usados[f] = veces + 1
            # cada vez que se repite el mismo video, toma otro tramo
            fr = (0.15 + 0.31 * veces + rnd.uniform(0, 0.1)) % 0.9
            segmento_video(f, max(0, d * fr - dur / 2) if d > dur * 2 else 0, dur, out)
        else:
            segmento_foto(f, dur, out, i)
        segs.append(out)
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
          f"zoompan=z='1.0+0.05*on/{int(dur*FPS)}':d=1:s={W}x{H}:fps={FPS}"
          f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',"
          f"gblur=sigma=3,eq=brightness=-0.20:contrast=1.05:saturation=1.05,"
          f"fade=t=in:st=0:d=0.1:color=white")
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
        esc = 1.0 + 0.04 * t                       # empuje lento hacia adentro
        alfa = min(1.0, k / 6)                      # aparece suave en 6 cuadros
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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--clips", type=Path, default=AQUI / "clips", help="carpeta con tus videos/fotos")
    ap.add_argument("--salida", type=Path, default=AQUI / "reel_un_camino_con_corazon.mp4")
    ap.add_argument("--flash", type=float, default=8.0, help="segundos de flashes de naturaleza")
    ap.add_argument("--corte", type=float, default=0.4, help="largo de cada flash (s)")
    ap.add_argument("--musica", type=Path, help="audio opcional (mp3/m4a/wav)")
    ap.add_argument("--semilla", type=int, default=7, help="cambia el orden de los flashes")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory(prefix="reel_") as t:
        tmp = Path(t)
        partes, archivos = hacer_flashes(a.clips, a.flash, a.corte, tmp, a.semilla)
        rnd = random.Random(a.semilla + 1)
        partes += [hacer_tarjeta(i, s, tmp, archivos, rnd) for i, s in enumerate(TARJETAS)]
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{p}'\n" for p in partes))
        crudo = tmp / "crudo.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(crudo)])
        total = duracion(crudo)
        cmd = ["ffmpeg", "-y", "-i", str(crudo)]
        if a.musica:
            cmd += ["-i", str(a.musica), "-map", "0:v", "-map", "1:a",
                    "-af", f"afade=t=in:d=0.3,afade=t=out:st={total-1.2:.2f}:d=1.2",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        else:
            cmd += ["-c", "copy"]
        cmd += ["-movflags", "+faststart", str(a.salida)]
        run(cmd)
    print(f"Listo: {a.salida}  ({total:.1f} s)")


if __name__ == "__main__":
    main()
