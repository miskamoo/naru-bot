# Naru Bot: Polling Board untuk Discord

Bot Discord berbahasa Python untuk membuat polling di server, dengan tampilan terinspirasi dari polling WhatsApp.

## Fitur
- Perintah `/polling` dengan formulir isian
- Judul polling dan 2 sampai 10 pilihan
- Durasi bebas (10 detik sampai 365 hari); polling tertutup otomatis
- Bar persentase horizontal dengan tombol pilih di sebelahnya
- Pilihan tunggal atau lebih dari satu; klik lagi untuk batal
- Pendapat/komentar peserta (bisa diaktifkan atau dimatikan, maks. 300 karakter)
- Diagram batang persentase saat polling berakhir
- Tombol **Akhiri** untuk pembuat polling atau moderator
- Data tersimpan, sehingga polling tetap ada setelah bot dimulai ulang

## Teknologi
Python, discord.py (2.7.1 atau lebih baru), SQLite, matplotlib, python-dotenv

## Struktur Proyek
| File | Fungsi |
|---|---|
| `bot.py` | Program utama: perintah, tampilan polling, tombol, penutupan |
| `database.py` | Menyimpan polling, suara, dan komentar |
| `graph.py` | Membuat diagram hasil akhir |
| `library.py` | Membaca token dan ID server dari `token.env` |
| `token.env` | Token rahasia (dibuat sendiri, jangan dibagikan) |
| `polling.db` | Database, dibuat otomatis |

## Instalasi
1. Pasang library:

       python -m pip install -U discord.py matplotlib python-dotenv

2. Di [Discord Developer Portal](https://discord.com/developers/applications), buat aplikasi, buka menu **Bot**, lalu salin token.
3. Undang bot dengan scope `bot` dan `applications.commands`, serta izin **View Channels**, **Send Messages**, dan **Attach Files**.
4. Buat file `token.env`:

       DISCORD_TOKEN=token_bot_kamu
       GUILD_ID=

   `GUILD_ID` boleh kosong. Jika diisi ID server, perintah langsung muncul di server itu.
5. Jalankan:

       python bot.py

## Cara Pakai
1. Ketik `/polling` di channel server.
2. Isi judul, pilihan (satu per baris), lama polling, izin komentar, dan mode memilih.
3. Peserta memilih lewat tombol angka, lalu bisa menekan **Tulis Pendapat**.
4. Tekan **Lihat Pendapat** untuk membaca komentar semua peserta.
5. Setelah waktu habis, hasil dan diagram muncul otomatis.

Format durasi: `d` detik, `m` menit, `j` jam, `h` hari. Contoh: `30m`, `2j`, `1h12j`.

## Keamanan
Jangan unggah `token.env` ke GitHub. Tambahkan ke `.gitignore`:

    token.env
    polling.db
    __pycache__/

Jika token bocor, segera **Reset Token** di Developer Portal.

## Batasan
- Bot harus tetap menyala agar bisa dipakai. Polling yang habis waktunya saat bot mati akan ditutup ketika bot menyala lagi.
- Persentase dihitung dari total suara, bukan jumlah pemilih.
