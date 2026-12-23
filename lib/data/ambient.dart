import 'package:material_ui/material_ui.dart';

/// Odak (veya mola) sırasında arka planda çalan ortam sesleri.
/// Ses dosyaları assets/sounds klasöründedir; tool/generate_sounds.py ile üretilir.
/// Gerçek kayıtlarla değiştirmek istersen aynı adla .mp3 dosyası koyman yeterli.
enum AmbientSound {
  none('Sessiz', Icons.volume_off_rounded, null),
  doga('Orman deresi', Icons.water_rounded, 'doga'),
  orman('Orman', Icons.forest_rounded, 'orman'),
  yagmur('Yağmur', Icons.water_drop_rounded, 'yagmur'),
  ates('Şömine', Icons.local_fire_department_rounded, 'ates'),
  kulube('Karlı kulübe', Icons.ac_unit_rounded, 'kulube'),
  dalga('Okyanus dalgaları', Icons.waves_rounded, 'dalga'),
  gece('Gece böcekleri', Icons.nightlight_round, 'gece'),
  ruzgar('Rüzgâr', Icons.air_rounded, 'ruzgar'),
  sualti('Su altı', Icons.bubble_chart_rounded, 'sualti'),
  gunes('Güneşli gün', Icons.wb_sunny_rounded, 'gunes'),
  dolu('Dolu', Icons.grain_rounded, 'dolu'),
  firtina('Fırtına', Icons.thunderstorm_rounded, 'firtina'),
  sinav('Sınav salonu', Icons.edit_note_rounded, 'sinav'),
  tiktak('Tik tak', Icons.watch_later_rounded, 'tiktak'),
  guguklu('Guguklu saat', Icons.access_time_filled_rounded, 'guguklu');

  const AmbientSound(this.label, this.icon, this.file);
  final String label;
  final IconData icon;
  final String? file;

  String? get assetPath => file == null ? null : 'sounds/$file.mp3';

  static AmbientSound fromName(String? name) =>
      AmbientSound.values.firstWhere((s) => s.name == name, orElse: () => AmbientSound.none);
}

/// Odak bitince (teneffüs başlarken) çalan zil.
enum BellSound {
  okul('Okul zili', Icons.notifications_active_rounded, 'zil'),
  guguk('Guguk', Icons.flutter_dash_rounded, 'guguk');

  const BellSound(this.label, this.icon, this.file);
  final String label;
  final IconData icon;
  final String file;

  static BellSound fromName(String? n) => BellSound.values.firstWhere((b) => b.name == n, orElse: () => BellSound.okul);
}
