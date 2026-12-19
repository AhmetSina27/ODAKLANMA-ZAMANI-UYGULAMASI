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
SICAK = {"yagmur": 9000, "doga": 7000, "dalga": 2400, "ates": 8000, "orman": 8000,
         "ruzgar": 1800, "kulube": 7000, "kahverengi": 800}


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
    # Sabit, yoğun yağmur: yapraklara ve zemine düşen binlerce damlanın pıtırtısı (kabarma yok)
    x = stereo_bed(lambda f: bp(500, 7000, 1.2)(f) * tilt(.25)(f), .8) * .45
    x += stereo_bed(lp(200, 1.5), .5) * .25  # yere vuran yağmurun derin uğultusu
    for _ in range(26000):  # pıtırtı: kısa, net ama yumuşak damlalar
        n = int(SR * rng.uniform(.0015, .005))
        ev = filt(rng.standard_normal(n * 4), bp(rng.uniform(900, 2500), 7000, 1))[:n] * env(n, .0004, n / SR / 3)
        add(x, ev * rng.uniform(.02, .16) ** 1.3, rng.integers(L), rng.uniform(-1, 1))
    for _ in range(140):  # pervaza ve yaprağa düşen iri, tok damlalar
        n = int(SR * .05)
        t = np.arange(n) / SR
        f0 = rng.uniform(1200, 2600)
        ev = np.sin(2 * np.pi * f0 * (1 - .25 * t / t[-1]) * t) * env(n, .0008, .008) * rng.uniform(.04, .1)
        add(x, ev, rng.integers(L), rng.uniform(-.9, .9))
    write("yagmur", room(x, .8, .15, 5000))


def doga():
    # Dere: taşların üstünden akan suyun hızlı fokurtusu ve şırıltısı
    x = np.zeros((2, L))
    for ch in range(2):
        flutter = np.abs(noise(bp(4, 18, 2)))  # hızlı, düzensiz akış titreşimi
        x[ch] = noise(lambda f: bp(350, 4000, 1.2)(f) * tilt(.2)(f)) * (.35 + .65 * flutter / flutter.max()) * .5
    for _ in range(9000):  # fokurdayan kabarcıklar: yükselen kısa tonlar
        n = int(SR * rng.uniform(.006, .022))
        t = np.arange(n) / SR
        f0 = rng.uniform(400, 1500)
        ev = np.sin(2 * np.pi * f0 * (1 + rng.uniform(.6, 1.6) * t / t[-1]) * t) * np.sin(np.pi * t / t[-1])
        add(x, ev * rng.uniform(.01, .06), rng.integers(L), rng.uniform(-1, 1))
    write("doga", room(x, .7, .15, 4000))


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
    # Şömine: alçak alev uğultusu ve belirgin, düzensiz odun çıtırtıları
    x = stereo_bed(lp(220, 1.5), .4) * .55
    x += stereo_bed(bp(1500, 5000, 1.5), .9) * .04  # alevin ince hışırtısı
    t0 = 0
    while t0 < L:  # çıtırtı kümeleri: bazen tek, bazen art arda 3-8 patlama
        t0 += int(SR * rng.exponential(.35))
        pan = rng.uniform(-.6, .6)
        for k in range(rng.choice([1, 1, 2, 3, 5, 8])):
            n = int(SR * rng.uniform(.001, .004))
            ev = filt(rng.standard_normal(n * 4), bp(rng.uniform(800, 2500), 7000, 1))[:n] * env(n, .0002, n / SR / 3)
            add(x, ev * rng.uniform(.1, .6) ** 1.6, t0 + int(SR * k * rng.uniform(.006, .03)), pan)
    for _ in range(10):  # odunun tok çatlaması
        n = int(SR * .08)
        ev = filt(rng.standard_normal(n * 2), bp(120, 1200, 1))[:n] * env(n, .001, .02)
        add(x, ev * rng.uniform(.3, .5), rng.integers(L), rng.uniform(-.4, .4))
    write("ates", room(x, .6, .12, 4000))


def orman():
    # Orman: yaprakların hışırtısı (hızlı titreşim) ve sık sık, çeşitli kuş ötüşleri
    x = np.zeros((2, L))
    for ch in range(2):
        rustle = np.abs(noise(bp(2, 9, 2)))
        x[ch] = noise(lambda f: bp(600, 5000, 1.2)(f) * tilt(.2)(f)) * (.2 + .8 * rustle / rustle.max()) * .35
    x += stereo_bed(lp(150, 1.5), .4) * .15
    for _ in range(26):
        kind = rng.integers(3)
        start, pan = rng.integers(L), rng.uniform(-1, 1)
        base = rng.uniform(2200, 4200)
        for c in range(rng.integers(2, 6)):
            n = int(SR * (rng.uniform(.05, .1) if kind == 0 else rng.uniform(.15, .3)))
            t = np.arange(n) / SR
            if kind == 0:  # kısa cik-cik
                sweep = base * (1 + .3 * t / t[-1])
            elif kind == 1:  # inen ıslık
                sweep = base * (1.25 - .4 * t / t[-1])
            else:  # titrek ötüş
                sweep = base * (1 + .06 * np.sin(2 * np.pi * 28 * t))
            ev = np.sin(2 * np.pi * np.cumsum(sweep) / SR) * np.sin(np.pi * t / t[-1]) ** 2
            add(x, ev * rng.uniform(.04, .09), start + int(c * SR * rng.uniform(.12, .3)), pan)
    write("orman", room(x, 1.6, .3, 5000))


def ruzgar():
    # Uzaktan, yumuşak esen rüzgâr
    x = np.zeros((2, L))
    for ch in range(2):
        g = breath(1, 3, .25, 1)
        x[ch] = noise(lambda f: bp(90, 900, 1)(f) * tilt(.4)(f)) * g
        x[ch] += noise(bp(300, 700, 2)) * g ** 2 * .2  # hafif ıslık tınısı
    write("ruzgar", room(x, 1.5, .25, 1500))


def kulube():
    # Karlı kulübe: dışarıda uğuldayan rüzgâr, içeride çıtırdayan küçük şömine
    x = stereo_bed(lambda f: bp(120, 700, 1.5)(f), .8) * breath(1, 2, .3, 1) * .6
    t0 = 0
    while t0 < L:
        t0 += int(SR * rng.exponential(.6))
        for k in range(rng.choice([1, 1, 2, 3])):
            n = int(SR * rng.uniform(.001, .004))
            ev = filt(rng.standard_normal(n * 4), bp(rng.uniform(800, 2000), 6000, 1))[:n] * env(n, .0002, n / SR / 3)
            add(x, ev * rng.uniform(.08, .4) ** 1.6, t0 + int(SR * k * rng.uniform(.008, .03)), rng.uniform(-.3, .3))
    x += stereo_bed(lp(200, 1.5), .4) * .25
    write("kulube", room(x, .8, .15, 3500))


def kahverengi():
    # Derin, düz, sarmalayan kahverengi gürültü (stereo)
    x = stereo_bed(lambda f: 1 / np.maximum(f, 25) * lp(700, 1)(f), .9)
    write("kahverengi", x)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (yagmur, doga, dalga, ates, orman, ruzgar, kulube, kahverengi):
        fn()
