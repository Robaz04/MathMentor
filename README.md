# MathMentor

Tutor matematika berbahasa Inggris untuk siswa SMP. Siswa memilih topik, memecahkan soal cerita lewat chat, lalu melihat skor. Tutor memberi pertanyaan dan petunjuk; setelah percobaan dinilai, siswa bisa membuka pembahasan lewat **View solution** tanpa mengubah skor. Model masih bisa salah; gunakan data dan nama contoh saat demo.

## Status proyek

| Bagian | Sudah ada | Perlu diverifikasi atau disiapkan |
| --- | --- | --- |
| Data | Bank berisi 45 soal: 15 Easy, 15 Medium, 15 Hard. Topik: Everyday Math, Fractions & Percents, Money & Shopping. Pipeline persiapan dan evaluasi ada di `ml/`. | Jangan jadikan bank privat aset frontend. Kunci jawaban **sudah tercatat dalam riwayat Git**; bukan rahasia jika repo dibagikan. |
| Model | Artefak lokal QLoRA: `Finetune-process/models/qlora_main_en_v1/epoch1_keep/`. Model dasar `Qwen/Qwen2.5-Math-1.5B`, fine-tune berbahasa Inggris. | Unggah adapter ke Drive sendiri, muat dengan GPU Colab, lalu uji hasil generasi. Artefak bukan model dasar penuh; model dasar diunduh dari Hugging Face. |
| API lokal | FastAPI mengelola bank soal, chat, validasi, petunjuk, dan pemeriksaan jawaban. Tidak perlu memasang PyTorch di laptop. | Isi URL dan token Colab di `backend/.env`. Uji health dan chat lewat tunnel. |
| Frontend lokal | React/Vite dengan mode mock dan API nyata; sesi aktif dan skor disimpan di browser. | Uji satu sesi nyata hingga Summary serta cek keyboard dan tampilan HP. |
| Deployment | Panduan/server inferensi Colab melalui Cloudflare Quick Tunnel. | GPU, akun Drive, kebijakan runtime, dan koneksi tunnel harus dicek dengan akun pengguna. Tidak ada deployment Vercel. |

## Peta repo

- `PRD.md`, `TASKS.md`, `PRD_Frontend.md`: dokumen kebutuhan dan rencana awal. Gunakan panduan setup ini untuk topologi terkini.
- `frontend/`: aplikasi browser. Mode mock tidak membutuhkan FastAPI, Colab, atau akun Google.
- `backend/`: API lokal. Menyusun prompt, menjaga skor benar/salah, dan menyaring keluaran model sebelum mengirimnya ke UI. Skor akhir dihitung frontend sesuai PRD.
- `colab/`: server inferensi terpisah dan panduan Colab.
- `data/problem_bank/`: data soal. `problem_bank.json` khusus backend; `problem_bank_public.json` adalah ekspor soal publik.
- `ml/`: notebook training, evaluasi, metrik, serta skrip persiapan data.
- `Finetune-process/`: artefak hasil unduhan dari notebook/Drive, sengaja diabaikan Git. Tidak dibutuhkan untuk mode mock.

Browser mengirim riwayat chat ke FastAPI lokal. FastAPI membaca bank soal, memeriksa jawaban, lalu jika perlu mengirim prompt ke server inferensi Colab via HTTPS dan Bearer token. Teks dari Colab diperiksa lagi oleh FastAPI sebelum kembali ke browser. **Prompt inferensi memuat teks soal dan beberapa pesan siswa terakhir yang lolos filter**, tanpa kunci jawaban atau langkah solusi dari bank. Gunakan data demo saja. Nama panggilan tidak dikirim sebagai field profil, tetapi siswa bisa menuliskannya sendiri di chat.

## Jalankan

### 1. Coba frontend tanpa model

Pakai Node.js sesuai syarat `frontend/README.md`. Gunakan Python 3.11+ nanti untuk FastAPI. Dari root repo, PowerShell:

```powershell
cd frontend
Copy-Item .env.example .env.local
npm ci
```

Set `VITE_USE_MOCK=true` di `frontend/.env.local`, lalu jalankan `npm run dev`. Buka `http://localhost:5173`.

### 2. Siapkan GPU dan tunnel

Ikuti [panduan Colab](colab/README.md) dan unggah [notebook siap pakai](colab/MathMentor_Inference.ipynb): salin adapter ke Drive, muat checkpoint, jalankan smoke test inferensi, lalu mulai Cloudflare Quick Tunnel. Gunakan runtime yang mengizinkan workflow ini; [kebijakan Colab](https://research.google.com/colaboratory/faq.html#disallowed-activities) membatasi penggunaan web UI terhadap runtime gratis. Jangan mencoba mengakali batasan. Mode mock tetap bisa dipakai tanpa akun atau GPU.

### 3. Nyalakan FastAPI lokal

Dari root repo, PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Isi `backend/.env`:

```dotenv
INFERENCE_URL=https://GANTI-DENGAN-URL.trycloudflare.com
INFERENCE_TOKEN=GANTI_DENGAN_TOKEN_YANG_SAMA_DENGAN_COLAB
INFERENCE_TIMEOUT_SECONDS=45
```

Jalankan dari `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Di terminal terpisah, jalankan `Invoke-RestMethod http://localhost:8000/health`. Cek `loaded: true`, `adapter_loaded: true`, `model_mode: fine-tuned`, dan `problems: 45`. Jika `loaded: false`, baca `error`; API hidup belum berarti model siap.

### 4. Sambungkan frontend lokal ke FastAPI

Ubah `frontend/.env.local`, bukan `backend/.env`:

```dotenv
VITE_API_URL=http://localhost:8000
VITE_USE_MOCK=false
```

Restart Vite dan buka `http://localhost:5173`. Jalankan `Start`, pilih topik, kirim langkah awal yang relevan, minta hint, refresh, lalu selesaikan atau lewati soal hingga Summary. Gunakan `?debug=1` di `/learn` untuk melihat apakah balasan berasal dari model atau template. Uji satu giliran biasa dengan `source: model`; health saja tidak membuktikan generasi berhasil.

Bila URL tunnel berubah, ubah **hanya** `INFERENCE_URL` di `backend/.env`, lalu restart FastAPI. Ubah token juga jika dibuat ulang. URL FastAPI dan frontend tetap sama. Jangan menaruh token di variabel `VITE_*`, log, screenshot, atau Git.

## Batasan

- Cloudflare Quick Tunnel punya URL publik sementara, bukan layanan produksi. Server inferensi memerlukan token. Matikan tunnel setelah demo.
- Penilaian angka dan penyaringan teks tidak menjamin tutor bebas salah atau tidak pernah membocorkan jawaban. UI menyimpan sesi di perangkat, tetapi riwayat chat yang diperlukan untuk inferensi keluar melalui tunnel.
- Cek API: [Backend](backend/README.md). UI, build, dan mock: [Frontend](frontend/README.md).
- Baseline, perbaikan, dan hasil regresi integrasi: [Laporan SIT](docs/SIT_Report.md).
