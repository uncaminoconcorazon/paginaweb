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
    (["ESTE FIN", "DE SEMANA"], 1.0, F_SANS, 84, 14, CREMA),
    (["retiro inmersivo", "en la naturaleza"], 1.5, F_SERIF, 150, 0, CREMA),
    (["QUEDA UN", "SOLO LUGAR"], 1.2, F_SANS, 92, 16, CREMA),
    (["dejá de pensarla", "tanto y vení"], 1.8, F_SERIF, 150, 0, CREMA),
    (["UN CAMINO", "CON CORAZÓN"], 2.8, F_SERIF_N, 170, 10, VERDE),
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


ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
       "-r", str(FPS), "-an"]
# Look limpio: un poco de contraste y color, grano muy fino de película.
GRADO = ("eq=contrast=1.12:saturation=1.15:brightness=0.0:gamma=0.97,"
         "noise=alls=5:allf=t,unsharp=5:5:0.5")
CUADRO = f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W*2}:{H*2},setsar=1"


def zoom_expr(n, k):
    """Golpe de zoom: alterna entrar y salir para que cada corte empuje distinto."""
    return (f"1+0.14*on/{n}" if k % 2 == 0 else f"1.14-0.14*on/{n}")


def vf_corte(dur, k, flash):
    n = max(2, int(dur * FPS))
    vf = (f"fps={FPS},{CUADRO},"
          f"zoompan=z='{zoom_expr(n, k)}':d=1:s={W}x{H}:fps={FPS}"
          f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',{GRADO}")
    if flash:   # destello blanco de 3 cuadros al golpe
        vf += ",fade=t=in:st=0:d=0.1:color=white"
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
        d = max(minimo, d * 0.90)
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
    orden, previo = [], None
    while len(orden) < len(durs):
        lote = archivos[:]
        rnd.shuffle(lote)
        if lote[0] == previo and len(lote) > 1:
            lote[0], lote[-1] = lote[-1], lote[0]
        orden += lote
        previo = lote[-1]
    usados, segs = {}, []
    for i, (f, dur) in enumerate(zip(orden, durs)):
        out = tmp / f"flash_{i:03d}.mp4"
        flash = (i % 4 == 0) or i == len(durs) - 1   # destello cada 4 cortes y en el último
        if f.suffix.lower() in VIDS:
            d = duracion(f)
            veces = usados.get(f, 0)
            usados[f] = veces + 1
            fr = (0.10 + 0.37 * veces + rnd.uniform(0, 0.12)) % 0.85   # otro tramo cada vez
            segmento_video(f, max(0.0, d * fr) if d > dur + 0.3 else 0.0, dur, out, i, flash)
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
          f"gblur=sigma=2.5,eq=brightness=-0.18:contrast=1.06:saturation=1.05,"
          f"noise=alls=4:allf=t,fade=t=in:st=0:d=0.1:color=white")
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
        esc = 1.0 + 0.04 * t + (0.16 * (1 - k / 5) ** 2 if k < 5 else 0)   # golpe seco al entrar y empuje lento
        alfa = min(1.0, (k + 1) / 3)                # aparece en 3 cuadros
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
    ap.add_argument("--flash", type=float, default=6.5, help="segundos de flashes de naturaleza")
    ap.add_argument("--corte", type=float, default=0.55, help="largo del primer corte (s); después se acelera")
    ap.add_argument("--minimo", type=float, default=0.14, help="largo del corte más rápido (s)")
    ap.add_argument("--musica", type=Path, help="audio opcional (mp3/m4a/wav)")
    ap.add_argument("--semilla", type=int, default=7, help="cambia el orden de los flashes")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory(prefix="reel_") as t:
        tmp = Path(t)
        partes, archivos = hacer_flashes(a.clips, a.flash, a.corte, a.minimo, tmp, a.semilla)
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
