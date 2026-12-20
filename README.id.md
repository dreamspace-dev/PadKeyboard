# PadKeyboard

PadKeyboard mengubah keyboard laptop Windows menjadi kontroler virtual Xbox 360 untuk game di HP Android melalui `scrcpy` (USB atau Wi-Fi).

## Unduhan

Unduh rilis dari [halaman rilis GitHub](https://github.com/dreamspace-dev/PadKeyboard/releases). Installer belum ditandatangani sehingga SmartScreen dapat muncul. Versi ini baru diuji pada satu PC Windows dengan satu HP Android. Laporkan masalah melalui GitHub Issues dan sertakan log setelah memeriksa data pribadi.

## Cara kerja

PadKeyboard membaca input keyboard laptop. ViGEmBus menyediakan kontroler virtual Xbox 360 dari input tersebut. scrcpy meneruskan input kontroler ke HP Android.

## Tangkapan layar

![Beranda tema gelap](docs/screenshots/home-dark.png)

![Beranda tema terang](docs/screenshots/home-light.png)

![Overlay panduan tombol](docs/screenshots/overlay.png)

![Pengaturan pemetaan tombol](docs/screenshots/buttons.png)

## Fitur

- **Beranda**: Kartu `Lanjutkan` untuk game terakhir, status koneksi, serta daftar game dan mode.
- **Profil Bawaan & Game Custom**: Tersedia **Naruto** dan **PES 2018** (dengan kombinasi tombol & makro), mode **Keyboard + Mouse Normal** (UHID), serta game custom.
- **Kombinasi Multi-Tombol & Kolom Fungsi**: Tahan hingga 3 tombol untuk merekam (`Shift + K`), kombinasi menang atas tombol tunggal, serta label `Fungsi`.
- **Koneksi USB & Wi-Fi**: USB sebagai default berlatensi rendah, atau Wi-Fi via USB (`5 GHz` disarankan).
- **Overlay Panduan Bermain**: Selalu di atas tanpa mencuri fokus (`F11` tampil/sembunyi, `F12` berhenti).
- **Tema, Bahasa & Gaya Label**: Tema Otomatis/Gelap/Terang, English & Bahasa Indonesia, label Xbox & PlayStation.

## Cara Pemasangan (Windows)

1. Jalankan `PadKeyboard-Setup-<versi>.exe` sebagai Administrator.
2. **Catatan SmartScreen / Antivirus**: Installer dan aplikasi ini belum memiliki tanda tangan digital (*code signing*), sehingga Windows Defender SmartScreen atau antivirus mungkin menampilkan peringatan "Unknown publisher". Pilih **More info** → **Run anyway** hanya jika Anda mengunduh dari rilis resmi atau mem-build sendiri.
3. Installer otomatis memasang driver **ViGEmBus v1.22.0** jika belum terpasang di komputer Anda (restart Windows jika diminta).
   - **Catatan soal ViGEmBus**: Proyek ViGEmBus sudah dihentikan pengembangannya (*retired/archived* di `nefarius/ViGEmBus`), namun versi 1.22.0 tetap berjalan stabil di Windows 10/11.

## Cara Mengaktifkan USB Debugging di HP Android

1. Buka **Pengaturan** → **Tentang ponsel** → ketuk **Nomor bentukan / Build number** 7 kali untuk membuka Opsi Pengembang.
2. Buka **Pengaturan** → **Opsi pengembang** lalu aktifkan **USB debugging**.
3. Sambungkan HP Android ke laptop lewat kabel USB (pilih mode **Transfer File / MTP** jika diminta) dan ketuk **Izinkan** pada popup otorisasi USB debugging.

## Mulai Cepat & Cara Pakai

1. Buka **PadKeyboard**, pilih profil game (atau klik **Start** di kartu **Lanjutkan**).
2. Klik **Cek HP** untuk memastikan HP Android terdeteksi.
3. Klik **Start**. Jendela akan mengecil otomatis agar tombol `Enter` (`START` di game) tidak menekan tombol antarmuka.
4. Tekan **F11** untuk tampil/sembunyikan overlay, atau **F12** kapan saja untuk berhenti.

### Catatan Koneksi Wi-Fi

- Colok kabel USB sekali, ubah **Jenis koneksi** ke **Wi-Fi**, lalu klik **Aktifkan Wi-Fi (USB)**. Setelah aktif, kabel USB boleh dicabut.
- Input lewat Wi-Fi bisa sedikit lebih lambat dari USB; disarankan memakai jaringan Wi-Fi **5 GHz** yang sama.
- Jika HP Android restart, mode Wi-Fi perlu diaktifkan ulang sebentar lewat USB.

## Cara Membuat Game Custom

1. Klik **+ Game baru** di sidebar atau di halaman Beranda.
2. Isi nama game unik (maksimal 30 karakter), pilih **Salin dari** game yang sudah ada atau **Kosong (atur sendiri dari awal)**, lalu pilih mode koneksi (**Hanya gamepad** sebagai default).
3. Buka **Atur Tombol**, klik sel tombol keyboard, tahan hingga 3 tombol sekaligus lalu lepas untuk menyimpan (`Esc` batal; `F11`/`F12` dipakai aplikasi). Anda juga bisa mengisi kolom **Fungsi** agar tampil di overlay.
4. Pengaturan pengguna dan profil custom disimpan di `%APPDATA%\PadKeyboard\config.json`.

## Impor dan bagikan profil

Pilih **Impor profil** di Beranda atau dialog Game baru. Pilih berkas JSON
atau tempel JSON, tinjau pemetaan dan konflik, lalu impor sebagai game custom.
**Salin prompt AI** menyediakan prompt bahasa Inggris untuk membuat profil
melalui chat. Gunakan **Ekspor profil** di menu Lainnya pada game custom untuk
menyimpan JSON yang dapat dibagikan. Lihat [panduan format](docs/profile-format.md).

## Cara Build dari Sumber

1. Jalankan `pip install -r requirements.txt`.
2. Unduh biner vendor sesuai panduan di [vendor/README.md](vendor/README.md).
3. Jalankan `.\build.ps1` dari folder utama repositori untuk menghasilkan `dist\PadKeyboard\PadKeyboard.exe` (mode windowed, onedir).
4. Untuk membuat installer Windows, pasang **Inno Setup 7.1.1** (situs resmi: https://jrsoftware.org/isdl.php) lalu jalankan:
   ```powershell
   $ver = python -c "from app_info import APP_VERSION; print(APP_VERSION)"
   iscc "/DAppVersion=$ver" installer\PadKeyboard.iss
   ```

## Lisensi

Lisensi MIT — lihat [LICENSE](LICENSE) dan [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Xbox, PlayStation, dan judul game adalah merek dagang pemiliknya masing-masing. PadKeyboard tidak berafiliasi dengan atau didukung oleh pihak tersebut.
