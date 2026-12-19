"""Daha rahatlatıcı, stereo ortam sesleri (yağmur, dere, dalga, şömine, orman, rüzgâr, kulübe, kahverengi).

generate_sounds.py'deki sürümlerin yerini alır. İlkeler:
  - Stereo: iki kanalda ayrı gürültü + ortak kısım -> geniş, sarmalayan ses.
  - Sıcak tını: tizler kısık (pembe ile kahverengi gürültü arası eğim), keskin tıkırtı yok.
  - Nefes alan seviye: çok yavaş (15-40 sn) yoğunluk değişimleri.
  - Hafif oda yankısı; her şey döngüsel üretilir, başa sararken kesinti olmaz.
Çalıştırmak için: python3 tool/rahat_sesler.py [hedef_klasör] && python3 tool/sakinlestir.py
"""
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 44100
L = 30 * SR
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets", "sounds")
rng = np.random.default_rng(2026)
FREQ = np.fft.rfftfreq(L, 1 / SR)
FREQ[0] = 1e-3


def noise(shape, n=L):
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = 1e-3
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape(f), n)
    return x / (np.abs(x).max() + 1e-9)


def filt(x, shape):
    f = np.fft.rfftfreq(len(x), 1 / SR)
    f[0] = 1e-3
    return np.fft.irfft(np.fft.rfft(x) * shape(f), len(x))


def bp(lo, hi, slope=1.5):
    return lambda f: 1 / np.sqrt(1 + (lo / f) ** (2 * slope)) / np.sqrt(1 + (f / hi) ** (2 * slope))


def lp(fc, slope=1.5):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * slope))


def tilt(power):
    return lambda f: np.maximum(f, 30) ** -power


def breath(cycles_min=1, cycles_max=2, lo=.6, hi=1.0):
    """Döngü boyunca 1-2 kez yavaşça kabarıp sönen yoğunluk (periyodik)."""
    t = np.arange(L) / L
    a = sum(np.sin(2 * np.pi * c * t + rng.uniform(0, 6.28)) * w
            for c, w in ((cycles_min, 1), (cycles_max, .5), (cycles_max + 1, .25)))
    a = (a - a.min()) / (a.max() - a.min())
    return lo + (hi - lo) * a


def stereo_bed(shape, width=.7):
    """Ortak (mid) + kanal başına bağımsız gürültü."""
    mid = noise(shape)
    return np.stack([(1 - width) * mid + width * noise(shape), (1 - width) * mid + width * noise(shape)])


def add(buf, ev, pos, pan=0.0):
    """Olayı [pan] (-1 sol .. 1 sağ) konumuna, döngüyü sararak ekle."""
    idx = (pos + np.arange(len(ev))) % buf.shape[1]
    g = np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * np.sqrt(2)
    for ch in range(2):
        np.add.at(buf[ch], idx, ev * g[ch])


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.clip(t / max(attack, 1e-4), 0, 1) * np.exp(-t / decay)


def room(x, secs=1.2, amount=.25, damp=2500):
    """Döngüsel (dairesel) evrişimle yumuşak oda yankısı; başa sarmada kesinti yok."""
    n = int(SR * secs)
    out = np.empty_like(x)
    for ch in range(2):
        ir = np.zeros(x.shape[1])
        tail = rng.standard_normal(n) * np.exp(-np.arange(n) / SR / (secs / 5))
        ir[:n] = filt(tail, lp(damp, 1))
        ir /= np.sqrt((ir ** 2).sum()) + 1e-9
        wet = np.fft.irfft(np.fft.rfft(x[ch]) * np.fft.rfft(ir), x.shape[1])
        out[ch] = x[ch] + amount * wet
    return out


# Her sesin son, dik "sıcaklık" süzgeci (Hz): üstündeki tizler keskin biçimde kısılır.
SICAK = {"yagmur": 4000, "doga": 3000, "dalga": 2400, "ates": 2200, "orman": 3800,
         "ruzgar": 1800, "kulube": 1600, "kahverengi": 800}


def write(name, x, peak=.5):
    if name in SICAK:
        x = np.stack([filt(ch, lp(SICAK[name], 4)) for ch in x])
    x = x / (np.abs(x).max() + 1e-9) * peak
    pcm = (np.clip(x.T, -1, 1) * 32767).astype(np.int16)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        with wave.open(tmp.name, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        dst = os.path.join(OUT, name + ".mp3")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name,
                        "-c:a", "libmp3lame", "-b:a", "160k", dst], check=True)
    os.unlink(tmp.name)
    print("yazıldı", dst)


def soft_drop(fc_lo, fc_hi, dur=(0.004, 0.012)):
    """Yumuşak, boğuk bir damla: kısa, alçak geçirilmiş gürültü patlaması (tıkırtısız)."""
    n = int(SR * rng.uniform(*dur))
    ev = filt(rng.standard_normal(n * 3), bp(fc_lo, rng.uniform(fc_lo * 1.5, fc_hi), 1))[:n]
    return ev * env(n, 0.0015, n / SR / 3)


def yagmur():
    # Pencereye ve yapraklara düşen, gürültüsüz, yumuşak ve düzenli yağmur
    x = stereo_bed(lambda f: bp(120, 2600)(f) * tilt(.45)(f)) * breath(1, 2, .7, 1)
    x += stereo_bed(lp(160, 1), .5) * .35  # uzaktan, derin yağmur uğultusu
    for _ in range(9000):  # yapraklarda binlerce minik damla
        add(x, soft_drop(500, 2200) * rng.uniform(.03, .12), rng.integers(L), rng.uniform(-1, 1))
    for _ in range(90):  # pencere pervazına düşen seyrek, tok damlalar
        n = int(SR * .06)
        t = np.arange(n) / SR
        ev = np.sin(2 * np.pi * rng.uniform(380, 700) * t) * env(n, .003, .018) * rng.uniform(.04, .09)
        add(x, ev, rng.integers(L), rng.uniform(-.8, .8))
    write("yagmur", room(x, 1.4, .3))


def doga():
    # Taşların arasından şırıldayan sakin dere
    x = stereo_bed(lambda f: bp(180, 1600)(f) * tilt(.3)(f), .8) * .6
    mod = np.stack([np.abs(noise(bp(.8, 6))) for _ in range(2)])
    x *= .55 + .45 * mod / mod.max()
    for _ in range(2600):  # küçük, yuvarlak su kabarcıkları
        n = int(SR * rng.uniform(.015, .04))
        t = np.arange(n) / SR
        f0 = rng.uniform(250, 750)
        ev = np.sin(2 * np.pi * f0 * (1 + .9 * t / t[-1]) * t) * np.sin(np.pi * t / t[-1]) ** 2
        add(x, ev * rng.uniform(.01, .035), rng.integers(L), rng.uniform(-.9, .9))
    write("doga", room(x * breath(1, 2, .8, 1), 1.0, .2))


def dalga():
    # Kıyıya yavaşça vuran dalgalar; sol ve sağdan farklı zamanlarda gelir
    t = np.arange(L) / L
    x = np.zeros((2, L))
    for ch in range(2):
        swell = np.zeros(L)
        for cycles, w, ph in ((3, 1.0, 0.0 + ch * 1.1), (4, .55, 2.0 + ch * .7)):
            ph_t = (cycles * t + ph / (2 * np.pi)) % 1
            # yavaş yükselen, daha uzun çekilen dalga
            s = np.where(ph_t < .35, (ph_t / .35) ** 2, np.exp(-(ph_t - .35) * 5))
            swell += w * s
        swell /= swell.max()
        wash = noise(lambda f: bp(90, 1800, 1)(f) * tilt(.35)(f))
        foam = noise(bp(600, 2600, 1)) * .25
        x[ch] = wash * (.08 + .92 * swell) + foam * swell ** 3
    x += stereo_bed(lp(110, 1), .3) * .3  # derin okyanus uğultusu
    write("dalga", room(x, 1.6, .2, 1800))


def ates():
    # Sıcak şömine: derin hışırtı, seyrek ve boğuk çıtırtılar
    x = stereo_bed(lambda f: lp(280, 1)(f), .5) * breath(2, 3, .75, 1)
    x += stereo_bed(bp(300, 1500), .8) * .12 * breath(3, 4, .4, 1)  # alevin yumuşak hışırtısı
    for _ in range(260):
        n = int(SR * rng.uniform(.004, .014))
        ev = filt(rng.standard_normal(n * 3), bp(400, 1800, 1))[:n] * env(n, .001, n / SR / 4)
        add(x, ev * rng.uniform(.08, .35) ** 2, rng.integers(L), rng.uniform(-.5, .5))
    for _ in range(14):  # ara sıra odunun tok çatlaması
        n = int(SR * .05)
        ev = filt(rng.standard_normal(n * 2), bp(150, 900, 1))[:n] * env(n, .002, .012)
        add(x, ev * rng.uniform(.15, .3), rng.integers(L), rng.uniform(-.4, .4))
    write("ates", room(x, .9, .2, 2000))


def orman():
    # Yapraklarda hafif esinti ve uzaktan, seyrek kuş sesleri
    x = stereo_bed(lambda f: bp(250, 1800)(f) * tilt(.3)(f), .85) * breath(1, 2, .35, 1)
    x += stereo_bed(lp(140, 1), .4) * .2
    for _ in range(8):
        base = rng.uniform(1900, 2900)
        start = rng.integers(L)
        pan = rng.uniform(-.9, .9)
        for c in range(rng.integers(2, 4)):
            n = int(SR * rng.uniform(.14, .24))
            t = np.arange(n) / SR
            sweep = base * (1 + rng.uniform(-.12, .15) * t / t[-1])
            ev = np.sin(2 * np.pi * np.cumsum(sweep) / SR) * np.sin(np.pi * t / t[-1]) ** 3
            add(x, ev * rng.uniform(.025, .05), start + int(c * SR * rng.uniform(.3, .45)), pan)
    write("orman", room(x, 1.8, .35, 3000))


def ruzgar():
    # Uzaktan, yumuşak esen rüzgâr
    x = np.zeros((2, L))
    for ch in range(2):
        g = breath(1, 3, .25, 1)
        x[ch] = noise(lambda f: bp(90, 900, 1)(f) * tilt(.4)(f)) * g
        x[ch] += noise(bp(300, 700, 2)) * g ** 2 * .2  # hafif ıslık tınısı
    write("ruzgar", room(x, 1.5, .25, 1500))


def kulube():
    # Karlı kulübe: dışarıda boğuk rüzgâr, içeride çok hafif şömine
    x = stereo_bed(lambda f: bp(80, 500, 1)(f), .8) * breath(1, 2, .3, 1) * .8
    x += stereo_bed(lp(200, 1), .5) * .3
    for _ in range(160):
        n = int(SR * rng.uniform(.004, .012))
        ev = filt(rng.standard_normal(n * 3), bp(300, 1400, 1))[:n] * env(n, .001, n / SR / 4)
        add(x, ev * rng.uniform(.05, .25) ** 2, rng.integers(L), rng.uniform(-.3, .3))
    write("kulube", room(x, 1.0, .2, 1500))


def kahverengi():
    # Derin, düz, sarmalayan kahverengi gürültü (stereo)
    x = stereo_bed(lambda f: 1 / np.maximum(f, 25) * lp(700, 1)(f), .9)
    write("kahverengi", x)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (yagmur, doga, dalga, ates, orman, ruzgar, kulube, kahverengi):
        fn()
