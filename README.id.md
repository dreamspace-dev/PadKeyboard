<div align="center">

[![English](https://img.shields.io/badge/ENGLISH-555555?style=for-the-badge)](README.md)
[![Indonesia](https://img.shields.io/badge/INDONESIA-228047?style=for-the-badge)](README.id.md)

<h1>PadKeyboard</h1>

<p>Ubah keyboard laptop menjadi gamepad virtual Xbox 360 untuk game Android.</p>

[![Lisensi](https://img.shields.io/badge/License-MIT-228047)](https://github.com/dreamspace-dev/PadKeyboard)
[![Rilis terbaru](https://img.shields.io/github/v/release/dreamspace-dev/PadKeyboard?label=Rilis%20terbaru)](https://github.com/dreamspace-dev/PadKeyboard)
[![Platform](https://img.shields.io/badge/Platform-Windows-555555)](https://github.com/dreamspace-dev/PadKeyboard)
[![Python](https://img.shields.io/badge/Python-3-3776AB)](https://github.com/dreamspace-dev/PadKeyboard)
[![Unduh](https://img.shields.io/badge/Download-Releases-228047)](https://github.com/dreamspace-dev/PadKeyboard)
[![Issues](https://img.shields.io/github/issues/dreamspace-dev/PadKeyboard)](https://github.com/dreamspace-dev/PadKeyboard)

</div>

## Yang bisa kamu unduh

Unduh installer Windows dari [GitHub Releases](https://github.com/dreamspace-dev/PadKeyboard/releases).
Installer belum ditandatangani, sehingga Windows SmartScreen dapat menampilkan
peringatan penerbit tidak dikenal. Versi ini baru diuji pada satu PC Windows
dengan satu HP Android.

Laporkan masalah melalui [GitHub Issues](https://github.com/dreamspace-dev/PadKeyboard/issues).
Sertakan `%APPDATA%\PadKeyboard\logs\padkeyboard.log` setelah memeriksa data pribadi di dalamnya.

## Mengapa Aplikasi Ini Dibuat

Banyak game yang dimainkan di Android melalui port, emulasi, atau lingkungan
game PC dirancang untuk kontroler konsol. PES, seri Naruto: Ultimate Ninja
Storm, GTA V, dan Minecraft Dungeons adalah contoh game yang dapat terbantu
oleh input kontroler.

Saya punya HP Android untuk menjalankan game, tanpa stik PlayStation atau Xbox
fisik. Laptop yang tersedia berasal dari era 2010-an dan tidak kuat menjalankan
game Windows berat. PadKeyboard memakai keyboard laptop itu sebagai gamepad
virtual Xbox 360 melalui ViGEmBus dan scrcpy saat game berjalan di HP.

Saya sudah memakainya dengan baik untuk game di GameHub, termasuk Assassin's
Creed dan Call of Duty. Kompatibilitas dapat berbeda menurut game dan pengaturan.

## Mode

| | Virtual Gamepad Mode | Keyboard + Mouse Normal Mode |
| --- | --- | --- |
| Kegunaan | Game dengan dukungan kontroler | Aplikasi dan game dengan input keyboard dan mouse |
| Input | Keyboard dipetakan ke tombol dan stik Xbox 360 | Keyboard dan mouse diteruskan langsung |
| Mirroring HP | Opsional melalui scrcpy | Opsional melalui scrcpy |
| Pintasan | F11 membuka atau menutup panduan tombol, F12 berhenti | F12 menghentikan sesi |

## Fitur

- Pemetaan tombol kustom, kombinasi beberapa tombol, label fungsi, dan makro berwaktu pada profil yang mendukungnya.
- Impor dan ekspor profil JSON. **Copy AI prompt** membantu membuat profil melalui chat.
- Koneksi USB dan Wi-Fi melalui USB dengan mirroring layar opsional.
- Overlay panduan tombol tanpa mencuri fokus melalui **F11** dan berhenti darurat melalui **F12**.
- Bahasa Inggris dan Indonesia, label Xbox dan PlayStation, serta tema Auto, Dark, dan Light.

## Cara kerja

1. PadKeyboard membaca keyboard laptop dan memetakan tombol ke gamepad virtual Xbox 360 melalui ViGEmBus.
2. scrcpy meneruskan input kontroler ke HP Android melalui USB atau Wi-Fi.
3. Game berjalan di HP. Pada mode Normal, scrcpy meneruskan input keyboard dan mouse secara langsung.

## Mulai cepat

1. Pasang PadKeyboard dari Releases. Installer dapat memasang ViGEmBus bila diperlukan.
2. Di Android, buka **Pengaturan → Tentang ponsel** dan ketuk **Nomor bentukan** tujuh kali. Aktifkan **USB debugging** di Opsi pengembang.
3. Sambungkan HP lewat USB dan izinkan debugging. Buka PadKeyboard lalu pilih **Cek HP**.
4. Pilih profil dan tekan **Start**. Gunakan **F11** untuk panduan tombol dan **F12** untuk berhenti.

Untuk Wi-Fi, sambungkan USB terlebih dahulu, pilih **Wi-Fi**, lalu pilih
**Aktifkan Wi-Fi (USB)**. Jaringan 5 GHz yang sama disarankan. Setelah HP
dimulai ulang, aktifkan kembali debugging Wi-Fi melalui USB bila diperlukan.

## Impor dan bagikan profil

Pilih **Impor profil** di Beranda atau dialog Game baru. Pilih berkas JSON atau
tempel JSON, tinjau pemetaan dan konflik, lalu impor. Gunakan **Salin prompt AI**
untuk membuat profil melalui chat dan **Ekspor profil** di menu Lainnya pada game
custom untuk membagikannya. Lihat [panduan format](docs/profile-format.md) dan
[contoh profil](examples/example-profile.json).

## Tangkapan layar

<table>
  <tr>
    <td><img src="docs/screenshots/home-dark.png" alt="Beranda dengan tema gelap" width="420"><br>Beranda · Gelap</td>
    <td><img src="docs/screenshots/home-light.png" alt="Beranda dengan tema terang" width="420"><br>Beranda · Terang</td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/overlay.png" alt="Overlay panduan tombol keyboard saat bermain" width="420"><br>Overlay panduan tombol</td>
    <td><img src="docs/screenshots/buttons.png" alt="Pengaturan pemetaan tombol" width="420"><br>Pemetaan tombol</td>
  </tr>
</table>

## Build dari sumber

1. Pasang dependensi Python dengan `pip install -r requirements.txt`.
2. Ikuti [vendor/README.md](vendor/README.md) untuk menyiapkan berkas biner yang diperlukan.
3. Jalankan `python main.py` dari folder utama repositori.
4. Untuk membangun aplikasi Windows, jalankan `.\build.ps1` dari folder utama
   repositori. Hasilnya berada di `dist\PadKeyboard\`.

## Lisensi

PadKeyboard tersedia dengan [Lisensi MIT](LICENSE). Lihat
[lisensi pihak ketiga](THIRD_PARTY_LICENSES.md) untuk dependensi.
Xbox, PlayStation, dan nama game adalah merek dagang milik masing-masing pemiliknya.
