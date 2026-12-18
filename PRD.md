# PRD: PadKeyboard

## 1. Masalah
Laptop tidak kuat untuk game, sedangkan HP Samsung S23 kuat tapi belum ada joystick kedua. Keyboard laptop perlu menjadi kontroler gamepad untuk game Android (Naruto Ultimate Ninja Storm 3, Super Mario World, PES 2017, PES 2018). Solusi sekarang berupa skrip Python dan file .bat terpisah per game, yang merepotkan.

## 2. Tujuan
Satu aplikasi Windows yang diinstal sekali. Alurnya: pilih game, klik Start, main.

## 3. Ruang lingkup MVP
Wajib:
- Satu gamepad virtual (Xbox) dari keyboard laptop.
- Profil per game: Naruto, Mario, PES 2017, PES 2018. Pemetaan tiap profil diambil dari skrip .py lama yang sesuai.
- Mode tambahan "Keyboard + Mouse Normal" (fungsi pastinya ditentukan setelah file .bat lama dibaca dan disetujui pengguna).
- Pilih game, tombol Start/Stop, indikator status (HP terdeteksi, kontroler aktif).
- Tombol sambungkan HP: jalankan scrcpy dengan opsi dari .bat lama; jika tidak ada, pakai --gamepad=uhid.
- Koneksi wireless (Wi-Fi): pilih USB atau Wi-Fi, aktifkan Wi-Fi via USB (tcpip), sambungkan/putuskan lewat IP.
- Pemetaan tombol tiap game bisa diubah dan tersimpan di file JSON.
- Installer yang memasang aplikasi, scrcpy, dan ViGEmBus.

Ditunda:
- Kontroler virtual kedua.
- Menambah game baru lewat antarmuka (struktur data disiapkan agar mudah ditambah nanti).

## 4. Arah desain (WAJIB diikuti)
Tujuannya tampilan modern yang tidak terlihat seperti buatan AI. Rujukan rasa: peluncur game (Steam, Playnite) dan aplikasi alat yang rapi (Linear, pengaturan Discord).

Layout:
- Jendela tetap sekitar 900x560, tidak perlu responsif.
- Sidebar kiri berisi daftar game dan mode. Panel kanan berisi status, tombol besar Start/Stop, dan akses ke pengaturan game yang dipilih.
- Halaman pengaturan pemetaan: dua kolom "Tombol gamepad" dan "Tombol keyboard". Klik baris, tekan tombol keyboard, tersimpan. Tampilkan konflik jika satu tombol dipakai dua kali.

Gaya:
- Tema gelap dengan abu-abu netral yang sedikit hangat (bukan hitam pekat, bukan biru gelap).
- SATU warna aksen saja (misalnya hijau atau oranye), dipakai hemat: tombol utama dan status aktif.
- Satu keluarga font (Segoe UI Variable atau Segoe UI), dengan hierarki jelas lewat ukuran dan berat, bukan lewat warna-warni.
- Jarak konsisten berbasis kelipatan 8 px. Satu nilai radius sudut untuk seluruh aplikasi.
- Seluruh warna, font, dan jarak didefinisikan di SATU file tema (theme.py), tidak ditulis tersebar.

Dilarang:
- Gradasi ungu/biru, efek neon atau glow, glassmorphism, bayangan berlebihan.
- Emoji sebagai ikon atau hiasan.
- Deretan kartu seragam, semua elemen rata tengah, ornamen tanpa fungsi.
- Teks pengisi dan sapaan ("Selamat datang!", "Mulai petualanganmu!").
- Tema bawaan CustomTkinter (biru default) tanpa disesuaikan.

Ikon: gunakan ikon garis monokrom sederhana (misalnya set Lucide/Phosphor dalam bentuk PNG yang dibundel), atau tanpa ikon sama sekali jika tidak perlu.

Bahasa antarmuka: Indonesia, pendek dan lugas. Pesan error menjelaskan masalah dan langkah perbaikan.

## 5. Kriteria sukses
- Setelah instalasi bersih, pengguna bisa main tanpa membuka terminal atau Python.
- Semua tombol utama terbaca benar di keempat game.
- Delay terasa nyaman untuk game aksi.
- Aplikasi stabil minimal 30 menit tanpa terputus.
- Tampilan terlihat dirancang manusia: konsisten, tenang, tidak ramai.

## 6. Jalur teknis
Python, CustomTkinter (disesuaikan penuh lewat theme.py), vgamepad (ViGEmBus), keyboard, scrcpy, PyInstaller (.exe), Inno Setup (installer).

## 7. Pengujian
- Inti tanpa tampilan: tombol terbaca di tester gamepad Windows.
- Game sungguhan: Naruto, Mario, PES 2017, PES 2018, termasuk kombinasi tombol dan tahan tombol.
- Pasang dari kondisi bersih (tanpa Python, scrcpy, ViGEmBus).
- Kasus tepi: HP dicabut saat jalan, scrcpy gagal, driver belum terpasang, dua tombol bersamaan, ganti game tanpa menutup aplikasi.

## 8. Risiko
- SmartScreen/antivirus bisa menandai .exe PyInstaller. Catat di README.
- ViGEmBus tidak dikembangkan aktif; cek kompatibilitas di Windows 11 laptop ini dan catat versinya.
- Versi scrcpy bisa mengubah opsi; kunci satu versi di folder vendor.
- Pemasangan driver butuh hak admin; installer harus meminta izin dengan jelas.