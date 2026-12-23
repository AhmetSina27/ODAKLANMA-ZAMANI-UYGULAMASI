"""Daha rahatlatıcı, stereo ortam sesleri (yağmur, dere, dalga, şömine, orman, rüzgâr, kulübe, sınav salonu).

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
         "ruzgar": 1800, "kulube": 7000, "sinav": 9000}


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


def kuslar(x, adet, vol=(.04, .09)):
    """Çeşitli kuş ötüşleri: kısa cik-cik, inen ıslık, titrek ötüş; farklı yönlerden."""
    for _ in range(adet):
        kind = rng.integers(3)
        start, pan = rng.integers(L), rng.uniform(-1, 1)
        base = rng.uniform(2200, 4200)
        for c in range(rng.integers(2, 6)):
            n = int(SR * (rng.uniform(.05, .1) if kind == 0 else rng.uniform(.15, .3)))
            t = np.arange(n) / SR
            if kind == 0:
                sweep = base * (1 + .3 * t / t[-1])
            elif kind == 1:
                sweep = base * (1.25 - .4 * t / t[-1])
            else:
                sweep = base * (1 + .06 * np.sin(2 * np.pi * 28 * t))
            ev = np.sin(2 * np.pi * np.cumsum(sweep) / SR) * np.sin(np.pi * t / t[-1]) ** 2
            add(x, ev * rng.uniform(*vol), start + int(c * SR * rng.uniform(.12, .3)), pan)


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
    # Doğa: ormanın içinden akan dere; yapraklarda esinti ve sık sık kuş cıvıltısı
    x = np.zeros((2, L))
    for ch in range(2):
        flutter = np.abs(noise(bp(4, 18, 2)))
        x[ch] = noise(lambda f: bp(350, 4000, 1.2)(f) * tilt(.2)(f)) * (.35 + .65 * flutter / flutter.max()) * .4
        rustle = np.abs(noise(bp(1, 5, 2)))
        x[ch] += noise(bp(700, 5000, 1.2)) * (.2 + .8 * rustle / rustle.max()) * .12
    for _ in range(7000):
        n = int(SR * rng.uniform(.006, .022))
        t = np.arange(n) / SR
        f0 = rng.uniform(400, 1500)
        ev = np.sin(2 * np.pi * f0 * (1 + rng.uniform(.6, 1.6) * t / t[-1]) * t) * np.sin(np.pi * t / t[-1])
        add(x, ev * rng.uniform(.01, .05), rng.integers(L), rng.uniform(-1, 1))
    kuslar(x, 30, (.05, .11))
    write("doga", room(x, 1.4, .25, 5000))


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
    # Orman: yaprakların hışırtısı ve çeşitli kuş ötüşleri
    x = np.zeros((2, L))
    for ch in range(2):
        rustle = np.abs(noise(bp(2, 9, 2)))
        x[ch] = noise(lambda f: bp(600, 5000, 1.2)(f) * tilt(.2)(f)) * (.2 + .8 * rustle / rustle.max()) * .35
    x += stereo_bed(lp(150, 1.5), .4) * .15
    kuslar(x, 26)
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


def sinav():
    """Sınav salonu (40 sn): öksürük, 5 sn sonra burun çekme, 5 sn sonra silgi,
    5 sn sonra kalem hışırtısı; sonra baştan (her turda biraz farklı). Sınıf yankılı."""
    n_all = 40 * SR
    x = np.zeros((2, n_all))
    for ch in range(2):  # sessiz sınıfın hafif oda uğultusu
        x[ch] = noise(lp(250, 1.5), n_all) * .02

    def oksuruk():
        out = np.zeros(int(SR * .9))
        for k in range(rng.integers(1, 3)):
            n = int(SR * rng.uniform(.18, .26))
            t = np.arange(n) / SR
            buzz = np.sign(np.sin(2 * np.pi * rng.uniform(150, 210) * t)) * .3
            ev = filt(rng.standard_normal(n) + buzz, bp(350, 1800, 2)) * np.clip(t / .01, 0, 1) * np.exp(-t / .07)
            st = int(SR * k * .32)
            out[st:st + n] += ev
        return out / (np.abs(out).max() + 1e-9) * .5

    def burun():
        out = np.zeros(int(SR * .9))
        for k in range(rng.integers(1, 3)):
            n = int(SR * rng.uniform(.22, .35))
            t = np.arange(n) / SR
            e = np.sin(np.pi * (t / t[-1]) ** .6) ** 2  # hızlı başlayan, sönen nefes
            ev = filt(rng.standard_normal(n), bp(rng.uniform(900, 1400), 4500, 2)) * e
            ev *= 1 + .5 * np.sin(2 * np.pi * rng.uniform(25, 40) * t)  # burnun hırıltısı
            st = int(SR * k * .4)
            out[st:st + n] += ev
        return out / (np.abs(out).max() + 1e-9) * .3

    def silgi():
        n = int(SR * rng.uniform(1.4, 2.0))
        t = np.arange(n) / SR
        rub = (.3 + .7 * np.abs(np.sin(2 * np.pi * rng.uniform(5, 7) * t))) ** 2
        ev = filt(rng.standard_normal(n), bp(500, 2500, 2)) * rub * np.sin(np.pi * t / t[-1]) ** .5
        return ev / (np.abs(ev).max() + 1e-9) * .32

    def kalem():
        n = int(SR * 4.6)
        t = np.arange(n) / SR
        rate = rng.uniform(5, 8)
        strokes = np.clip(np.sin(2 * np.pi * rate * t + rng.uniform(0, 6)), 0, 1) ** 2
        strokes *= .5 + .5 * np.abs(np.sin(2 * np.pi * rate * .37 * t))
        strokes *= np.where(np.sin(2 * np.pi * .7 * t) > -.6, 1, .1)  # kelime arası duraklar
        ev = filt(rng.standard_normal(n), bp(1600, 6000, 2)) * strokes
        ev *= np.clip(t / .15, 0, 1) * np.clip((t[-1] - t) / .3, 0, 1)
        return ev / (np.abs(ev).max() + 1e-9) * .3

    for tur in range(2):
        b = tur * 20
        for at, fn in ((0.3, oksuruk), (5.3, burun), (10.3, silgi), (15.2, kalem)):
            add(x, fn(), int((b + at + rng.uniform(-.15, .15)) * SR), rng.uniform(-.6, .6))
    out = np.empty_like(x)
    for ch in range(2):  # sınıf yankısı (döngüsel)
        m = int(SR * .5)
        ir = np.zeros(n_all)
        ir[:m] = filt(rng.standard_normal(m) * np.exp(-np.arange(m) / SR / .1), lp(3000, 1))
        ir /= np.sqrt((ir ** 2).sum())
        out[ch] = x[ch] + .25 * np.fft.irfft(np.fft.rfft(x[ch]) * np.fft.rfft(ir), n_all)
    write("sinav", out, peak=.8)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (yagmur, doga, dalga, ates, orman, ruzgar, kulube, sinav):
        fn()
