# Odaklanma Zamanı — Mac'te derleyip iPhone'a kurma

Bu rehber, uygulamayı bir MacBook'ta Xcode ile derleyip iPhone'a (veya iPad'e) kurmak içindir.
Uygulama **Flutter** ile yazıldı; iOS projesi `ios/` klasöründe hazır. Node.js veya Capacitor **gerekmez**.

| Bilgi | Değer |
|---|---|
| Uygulama adı | Odaklanma Zamanı |
| Bundle Identifier | `com.odaklanmazamani.app` |
| En düşük iOS sürümü | iOS 15 |
| Flutter sürümü | 3.50.1 (stable) |

---

## 1. Gerekenler

1. **macOS** ve **Xcode** (App Store'dan, en güncel sürüm). Kurduktan sonra Xcode'u bir kez açıp ek bileşenleri yüklemesine izin ver.
2. Terminal'de Xcode araçlarını etkinleştir:
   ```bash
   sudo xcode-select --switch /Applications/Xcode.app/Contents/Developer
   ```
   ```bash
   sudo xcodebuild -runFirstLaunch
   ```
3. **CocoaPods** (iOS eklentileri için):
   ```bash
   brew install cocoapods
   ```
   Homebrew yoksa: https://brew.sh adresindeki tek satırlık komutla kur.
4. **Flutter 3.50.1**: https://docs.flutter.dev/get-started/install/macos adresindeki adımları izle, sonra kontrol et:
   ```bash
   flutter --version
   ```
   ```bash
   flutter doctor
   ```
   `flutter doctor` çıktısında **Xcode** satırı yeşil tikli olmalı.
5. Bir **Apple ID** (ücretsiz hesap yeter, bkz. 4. bölüm) ve iPhone'u Mac'e bağlamak için **kablo**.

## 2. Projeyi indir

```bash
git clone https://github.com/AhmetSina27/ODAKLANMA-ZAMANI-UYGULAMASI.git
```
```bash
cd ODAKLANMA-ZAMANI-UYGULAMASI
```

## 3. Bağımlılıkları kur ve kontrol et

```bash
flutter pub get
```
```bash
flutter test
```
```bash
flutter build ios --release --no-codesign
```

Son komut imzasız bir derleme yapar ve iOS eklentilerini (`ios/Podfile`, `Pods`) otomatik hazırlar.
Hata vermeden bitiyorsa proje derlenmeye hazırdır.

## 4. Xcode'da imza (Signing)

1. Xcode'da **`ios/Runner.xcworkspace`** dosyasını aç (`.xcodeproj` değil!):
   ```bash
   open ios/Runner.xcworkspace
   ```
2. Sol menüde **Runner** → ortada **TARGETS › Runner** → **Signing & Capabilities** sekmesi.
3. **Automatically manage signing** işaretli olsun.
4. **Team** kısmında Apple ID'ni seç. Listede yoksa **Add an Account…** ile giriş yap.
5. "Bundle identifier is not available" hatası çıkarsa `com.odaklanmazamani.app` sonuna kendine özgü bir ek koy, örneğin `com.odaklanmazamani.app.ahmet`.

> **Ücretsiz Apple hesabı:** Kurulan uygulama **7 gün** çalışır. Sonra yeniden açılmaz; Mac'e bağlayıp
> 5. bölümü tekrarlamak (yeniden kurmak) gerekir. Ücretsiz hesapla aynı anda en fazla 3 uygulama kurulabilir.
> **Ücretli Apple Developer hesabı** (yıllık 99 $) ile imza 1 yıl geçerlidir.

## 5. iPhone'a kablo ile kurma

1. iPhone'u kabloyla Mac'e bağla, telefonda **"Bu bilgisayara güven"** de.
2. iPhone'da **Geliştirici Modu**'nu aç: **Ayarlar → Gizlilik ve Güvenlik → Geliştirici Modu → Aç**, telefon yeniden başlar.
   (Bu seçenek, telefon Xcode'a bir kez bağlandıktan sonra görünür.)
3. Xcode'un üst çubuğunda cihaz olarak **kendi iPhone'unu** seç.
4. Yapılandırmayı **Release** yap: **Product → Scheme → Edit Scheme… → Run → Build Configuration: Release**.
   (Debug sürümü, kablo çıkarılınca açılmaz.)
5. **▶ (Run)** düğmesine bas. İlk derleme birkaç dakika sürer.
6. İlk açılışta "Güvenilmeyen Geliştirici" uyarısı çıkarsa iPhone'da:
   **Ayarlar → Genel → VPN ve Cihaz Yönetimi →** Apple ID'ne dokun → **Güven**.

Alternatif (Xcode açmadan, Terminal'den):
```bash
flutter run --release
```

## 6. Archive ile .ipa alma

> `.ipa` dosyasını **başka iPhone'lara dağıtmak** (Ad Hoc) veya **TestFlight / App Store**'a göndermek için
> **ücretli Apple Developer hesabı** gerekir. Ücretsiz hesapla yalnızca 5. bölümdeki gibi kablo ile kurulabilir.

1. Xcode'da cihaz olarak **Any iOS Device (arm64)** seç.
2. **Product → Archive**. Bitince **Organizer** penceresi açılır.
3. Arşivi seç → **Distribute App**:
   - **TestFlight & App Store** → App Store Connect'e yükler (TestFlight ile arkadaşlara dağıtım).
   - **Release Testing / Ad Hoc** → `.ipa` dosyası üretir. Yalnızca Apple Developer hesabına
     kaydedilmiş cihazlarda (UDID) çalışır.
4. Kaydedilen klasördeki **`Runner.ipa`** / **`Odaklanma Zamanı.ipa`** dosyası kurulum dosyasıdır.

Terminal'den aynı işlem:
```bash
flutter build ipa --release
```
Çıktı: `build/ios/ipa/`

## 7. Hazır imzasız .ipa (Mac'siz)

Her `main` güncellemesinde GitHub Actions bir Mac üzerinde **imzasız** `.ipa` üretir:
GitHub → **Actions** → son **Derle** çalışması → **Artifacts** → `ios-ipad-iphone`.
Bu dosya, Windows'ta **Sideloadly** gibi bir araçla Apple ID ile imzalanıp kurulabilir (ücretsiz hesapta yine 7 gün).

## Sık karşılaşılan sorunlar

| Sorun | Çözüm |
|---|---|
| `CocoaPods not installed` | `brew install cocoapods`, sonra `flutter build ios --no-codesign` tekrar |
| `No profiles for 'com.odaklanmazamani.app'` | 4. bölümde Team seç; gerekirse bundle identifier'a ek koy |
| `Untrusted Developer` | iPhone: Ayarlar → Genel → VPN ve Cihaz Yönetimi → Güven |
| Uygulama 7 gün sonra açılmıyor | Ücretsiz hesap sınırı; 5. bölümü tekrarla |
| Pod / derleme hataları | `flutter clean`, `flutter pub get`, tekrar `flutter build ios --no-codesign` |

## Uygulamanın kullandığı izinler

- **Bildirimler:** oturum bitti uyarısı ve günlük hatırlatma (ilk açılışta izin istenir).
- **Fotoğraflar:** yalnızca kullanıcı kendi arka plan görselini seçerse.
- **Arka planda ses:** ortam sesinin ekran kilitliyken de çalması için (`UIBackgroundModes: audio`).
