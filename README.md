# Game Duel Tournament

Project ini adalah aplikasi web multiplayer berbasis Flask dengan fitur room game real-time, integrasi Supabase, dan dukungan webcam untuk deteksi gerakan.

## Fitur
- Room game real-time menggunakan Flask-SocketIO
- Pendaftaran dan manajemen pemain
- Leaderboard dan sesi permainan
- Integrasi dengan Supabase untuk data room, pemain, dan skor
- Antarmuka web sederhana pada folder templates

## Teknologi yang Digunakan
- Python
- Flask
- Flask-SocketIO
- OpenCV
- PyTorch
- Ultralytics
- Supabase

## Struktur Proyek
- app.py: aplikasi utama Flask
- routes/: endpoint untuk room, leaderboard, dan komputer
- templates/: file HTML antarmuka
- static/: aset frontend seperti JavaScript dan gambar
- database/: konfigurasi dan client Supabase
- model/: model deteksi dan file cascade

## Cara Menjalankan
1. Buat virtual environment
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependency
   ```powershell
   pip install -r requirements.txt
   ```

3. Siapkan file environment
   ```powershell
   Copy-Item .env\ .example .env
   ```
   Lalu isi nilai untuk variabel Supabase pada file .env.

4. Jalankan aplikasi
   ```powershell
   python app.py
   ```

Aplikasi biasanya akan berjalan pada port yang ditentukan melalui variabel environment atau default 3000.
