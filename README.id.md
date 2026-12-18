# PadKeyboard

PadKeyboard mengubah keyboard laptop Windows menjadi kontroler virtual Xbox 360 untuk game di HP Android melalui `scrcpy` (USB atau Wi-Fi).

## Fitur

- **Beranda**: Kartu `Lanjutkan` untuk game terakhir, status koneksi, serta daftar game dan mode.
- **Profil Bawaan & Game Custom**: Tersedia **Naruto** dan **PES 2018** (dengan kombinasi tombol & makro), mode **Keyboard + Mouse Normal** (UHID), serta game custom.
- **Kombinasi Multi-Tombol & Kolom Fungsi**: Tahan hingga 3 tombol untuk merekam (`Shift + K`), kombinasi menang atas tombol tunggal, serta label `Fungsi`.
- **Koneksi USB & Wi-Fi**: USB sebagai default berlatensi rendah, atau Wi-Fi via USB (`5 GHz` disarankan).
- **Overlay Panduan Bermain**: Selalu di atas tanpa mencuri fokus (`F11` tampil/sembunyi, `F12` berhenti).
- **Tema, Bahasa & Gaya Label**: Tema Otomatis/Gelap/Terang, English & Bahasa Indonesia, label Xbox & PlayStation.

## Mulai Cepat

1. Aktifkan **USB debugging** di Opsi Pengembang HP Android lalu sambungkan kabel USB.
2. Buka PadKeyboard, pilih game, lalu klik **Start**.
3. Tekan **F11** untuk tampil/sembunyikan overlay, atau **F12** kapan saja untuk berhenti.

## Catatan Koneksi Wi-Fi

- Colok kabel USB sekali, ubah **Jenis koneksi** ke **Wi-Fi**, lalu klik **Aktifkan Wi-Fi (USB)**.
- Input lewat Wi-Fi bisa sedikit lebih lambat dari USB; disarankan memakai jaringan Wi-Fi **5 GHz** yang sama.
- Jika HP Android restart, mode Wi-Fi perlu diaktifkan ulang sebentar lewat USB.

## Build & Lisensi

- Dibangun dan dikemas untuk Windows menggunakan **PyInstaller** (lihat `app_info.py` untuk metadata versi).
- Lisensi MIT — lihat [LICENSE](LICENSE) dan [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Xbox, PlayStation, dan judul game adalah merek dagang pemiliknya masing-masing. PadKeyboard tidak berafiliasi dengan atau didukung oleh pihak tersebut.
