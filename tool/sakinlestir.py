"""Seslerin seviyesini eşitler (ortam sesleri tam seviye, -20 LUFS); uygulamadaki sürgü kısar.

Eski açıklama: Sesleri ders çalışmaya uygun bir seviyeye getirir (generate_sounds.py'den sonra çalıştır).

Her dosyanın algılanan yüksekliği (LUFS) ölçülür ve hedefe göre sabit kazançla indirilir;
dinamik sıkıştırma yapılmaz, döngüler aynı kalır. Cızırtılı seslerin tizleri ayrıca yumuşatılır.
Çalıştırmak için: python3 tool/sakinlestir.py   (ffmpeg gerekir)
"""
import os
import re
import subprocess
import sys
import tempfile

SADECE_SEVIYE = "--sadece-seviye" in sys.argv  # rahat_sesler.py çıktısı: tını zaten ayarlı
sys.argv = [a for a in sys.argv if a != "--sadece-seviye"]
DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "assets", "sounds")
# Hedef yükseklik (LUFS). Ortam sesleri arka planda fısıltı gibi kalmalı.
HEDEF = {"zil": -17, "guguk": -19, "can": -21, "alkis": -25, "sinav": -24, "tiktak": -26, "guguklu": -26}
# Tam seviye: kullanıcı uygulamadaki ses sürgüsüyle kısar.
VARSAYILAN = -20
# Tizleri fazla olan seslere yumuşak alçak geçiren süzgeç (Hz)
YUMUSAT = {"yagmur": 3500, "dolu": 3500, "firtina": 3000, "doga": 4000, "dalga": 4000,
           "orman": 5000, "ruzgar": 3000, "ates": 4500, "kulube": 4000, "kar": 3000}


def lufs(path, filt=None):
    af = (filt + "," if filt else "") + "loudnorm=print_format=summary"
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", af, "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return float(re.search(r"Input Integrated:\s+(-?[\d.]+)", out).group(1))


def main():
    for name in sorted(os.listdir(DIR)):
        if not name.endswith(".mp3"):
            continue
        key = name[:-4]
        path = os.path.join(DIR, name)
        target = HEDEF.get(key, VARSAYILAN)
        before = lufs(path)
        if abs(before - target) < 1.0:  # zaten sakinleştirilmiş: tekrar süzme
            print(f"{key:12} zaten {before:.1f} LUFS")
            continue
        lp = f"lowpass=f={YUMUSAT[key]}:p=1" if key in YUMUSAT and not SADECE_SEVIYE else None
        now = lufs(path, lp)
        gain = target - now
        af = (lp + "," if lp else "") + f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false"
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-af", af,
                            "-c:a", "libmp3lame", "-b:a", "128k", tmp.name], check=True)
            os.replace(tmp.name, path)
        print(f"{key:12} {now:6.1f} -> {lufs(path):6.1f} LUFS")


if __name__ == "__main__":
    main()
