import asyncio, json, math, os, subprocess, sys, textwrap, datetime
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
VOZ = "es-CL-CatalinaNeural"
DEMO = "--demo" in sys.argv
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BIG, SUB = ImageFont.truetype(F, 80), ImageFont.truetype(F, 58)

def run(*a): subprocess.run(a, check=True)

def duracion(p):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",p]))

async def voz(texto, salida):
    if DEMO:
        run("ffmpeg","-y","-v","error","-f","lavfi","-i","anullsrc=r=24000:cl=mono","-t",str(len(texto.split())*0.4),salida)
    else:
        import edge_tts
        await edge_tts.Communicate(texto, VOZ).save(salida)

def centrado(d, texto, y, fuente, ancho, color):
    for linea in textwrap.wrap(texto, ancho):
        d.text((W/2, y), linea, font=fuente, fill=color, anchor="mm")
        y += fuente.size*1.35

def cuadro(i, escena, p, t):
    im = Image.new("RGB", (W,H), (14,18,32))
    d = ImageDraw.Draw(im)
    centrado(d, escena["titulo"], 300, BIG, 18, (255,214,10))
    # fibras musculares animadas
    for k in range(7):
        y = 700 + k*95
        pts = [(x, y + 16*math.sin(x/110 + t*3 + k)) for x in range(90, 1000, 10)]
        d.line(pts, fill=(200,60+k*8,80), width=54, joint="curve")
        d.line([(x, yy-12) for x,yy in pts], fill=(240,130,140), width=8)
        if escena.get("puntos") and k % 2 == 0:  # microdaños que laten
            x = 250 + (k*137) % 600
            r = 24 + 10*math.sin(t*8)
            d.ellipse((x-r, y-r, x+r, y+r), fill=(255,214,10))
    palabras = escena["voz"].split()
    n = min(int(p*len(palabras)), len(palabras)-1) // 4 * 4
    centrado(d, " ".join(palabras[n:n+4]), 1480, SUB, 24, (255,255,255))
    d.rectangle((0, H-14, W*p, H), fill=(255,214,10))
    return im

async def main():
    datos = json.load(open("guiones.json", encoding="utf-8"))
    hoy = datetime.datetime.now(ZoneInfo("America/Santiago")).date().isoformat()
    # sin guion para la fecha: repite la lista en orden, así nunca se detiene
    dias = (datetime.date.fromisoformat(hoy) - datetime.date.fromisoformat(datos[0]["fecha"])).days
    g = next((x for x in datos if x["fecha"] == hoy), datos[dias % len(datos)])
    partes = []
    for i, e in enumerate(g["escenas"]):
        a, v = f"a{i}.mp3", f"v{i}.mp4"
        await voz(e["voz"], a)
        dur = duracion(a)
        n = int(dur*FPS)
        ff = subprocess.Popen(["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
                               "-i",a,"-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-ar","44100","-shortest",v], stdin=subprocess.PIPE)
        for f in range(n):
            ff.stdin.write(cuadro(i, e, f/n, f/FPS).tobytes())
        ff.stdin.close()
        if ff.wait(): raise SystemExit("Error de ffmpeg")
        partes.append(v)
    open("lista.txt","w").write("".join(f"file '{p}'\n" for p in partes))
    run("ffmpeg","-y","-v","error","-f","concat","-safe","0","-i","lista.txt","-c","copy","reel.mp4")
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat and not DEMO:
        import requests
        with open("reel.mp4","rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendVideo",
                              data={"chat_id":chat,"caption":g["texto"]}, files={"video":f}, timeout=120)
        if not r.ok: raise SystemExit(f"Telegram respondió {r.status_code}: {r.json().get('description')}")

asyncio.run(main())
