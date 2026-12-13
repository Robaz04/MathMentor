# MathMentor — Konteks Proyek

Dokumentasi snapshot final per 13 Desember 2026, berdasarkan commit `b4dc28c`. Dokumen ini menjelaskan implementasi yang digunakan untuk demo, asal data, proses fine-tuning, dan bukti pengujian yang tersedia. [Panduan menjalankan aplikasi](../README.md) · [Laporan SIT](SIT_Report.md)

**Navigasi** · [Arsitektur](#2-arsitektur-sistem) · [Alur aplikasi](#3-alur-aplikasi) · [Kontrak API](#4-kontrak-api-dan-perpindahan-data) · [Dataset](#5-dataset-dan-preprocessing) · [Training](#6-training-dan-artefak-model) · [Fallback](#7-mengapa-tutor-masih-bisa-berulang-di-fallback) · [Evaluasi](#8-evaluasi-dan-hasil-pengujian) · [Demo](#9-menjalankan-demo-dan-memahami-batas-operasional)

## 1. Tujuan dan cakupan

MathMentor adalah aplikasi web latihan soal cerita aritmetika berbahasa Inggris untuk siswa SMP. Siswa memilih topik dan tingkat kesulitan, mengerjakan hingga tiga soal melalui chat, lalu melihat skor dan transkrip. Tutor menggunakan pendekatan bimbingan bertahap. Ia mengarahkan siswa ke langkah berikutnya, sementara pembahasan lengkap tersedia melalui **View solution** setelah suatu percobaan dinilai.

Proyek ini mendemonstrasikan alur *applied machine learning* dari persiapan dataset hingga integrasi adapter ke aplikasi. Sistem menggabungkan **penilaian berbasis aturan** di FastAPI dengan **generasi petunjuk** oleh model. Aplikasi berjalan sebagai demo lokal tanpa akun atau basis data server. Skor menggambarkan performa sesi dengan rumus yang ditentukan aplikasi. Penelitian ini belum mengukur dampak penggunaan tutor terhadap hasil belajar siswa. [PRD](../PRD.md) · [Implementasi penilaian](../backend/app/assessment.py)

## 2. Arsitektur sistem

### Arsitektur saat aplikasi berjalan

```mermaid
flowchart LR
    S[Siswa] --> UI[React dan Vite di browser]
    UI <--> LS[(localStorage)]
    UI <-->|JSON melalui HTTP lokal| API[FastAPI di laptop]
    API --> B[(Bank soal lengkap)]
    API <-->|HTTPS dan Bearer token| T[Cloudflare Quick Tunnel]
    T <--> GPU[Starlette dan Qwen dengan adapter di GPU Colab]
```

| Komponen | Teknologi dan tanggung jawab | Rujukan |
| --- | --- | --- |
| Browser | React 19, TypeScript, Vite, React Router, Tailwind CSS 4, dan CSS proyek. Menampilkan soal, chat, dan ringkasan serta menyimpan profil dan sesi. | [Rute UI](../frontend/src/main.tsx) · [State aplikasi](../frontend/src/state/app.tsx) · [Dependensi](../frontend/package.json) |
| API lokal | FastAPI, Pydantic, dan Uvicorn. Memuat bank soal saat startup, memvalidasi request, menilai jawaban, mengatur dialog, dan memeriksa respons model. | [Entry point](../backend/app/main.py) · [Skema](../backend/app/models.py) · [Handler chat](../backend/app/routes/chat.py) |
| Klien inferensi | Klien HTTP di FastAPI memanggil `/health` dan `/generate` pada origin inferensi. HTTPS dipakai untuk origin jarak jauh, sedangkan HTTP diizinkan untuk loopback pengujian lokal. | [Klien inferensi](../backend/app/inference.py) |
| Gateway dan server GPU | Cloudflare Quick Tunnel menghubungkan FastAPI lokal dengan server Starlette di runtime GPU. Server memakai PyTorch, Transformers, PEFT, dan bitsandbytes untuk memuat model dan adapter. | [Server inferensi](../colab/inference_server.py) · [Notebook inferensi](../colab/MathMentor_Inference.ipynb) |

Pemisahan proses memungkinkan browser dan FastAPI berjalan di laptop tanpa GPU atau bobot model. Browser hanya menghubungi API lokal. FastAPI menerima riwayat pada setiap request, sedangkan sesi aktif dan skor tersimpan di perangkat siswa. Transformasi dataset dan pelatihan dijalankan terpisah dari aplikasi. [Panduan arsitektur dan setup](../README.md)

## 3. Alur aplikasi

| Rute | Alur pengguna | Implementasi |
| --- | --- | --- |
| `/` | Isi nama panggilan dan pilih avatar. Sesi yang tersimpan dapat dilanjutkan dari halaman awal. | [Home](../frontend/src/pages/Start.tsx) |
| `/topics` | Pilih dari topik dan tingkat kesulitan yang tersedia. Aplikasi meminta soal yang sesuai, menghapus duplikasi berdasarkan ID, mengacak soal, dan mengambil maksimal tiga. | [Topics](../frontend/src/pages/Start.tsx) · [Pembentukan sesi](../frontend/src/state/session.ts) |
| `/learn` | Baca soal dan pembuka tutor. Kirim langkah, minta hint, lewati soal, atau buka pembahasan jika tersedia. Setelah selesai atau dilewati, lanjut ke soal berikutnya atau ringkasan. | [Learn](../frontend/src/pages/Learn.tsx) |
| `/summary` | Lihat skor, soal yang selesai atau dilewati, jumlah hint, waktu, serta transkrip per soal. Ringkasan parsial tersedia setelah ada ronde yang memiliki skor. **Finish** menghapus sesi aktif. | [Summary](../frontend/src/pages/Results.tsx) |
| `/about` | Lihat panduan penggunaan dan status koneksi API serta model. | [About](../frontend/src/pages/Results.tsx) |

### Sesi, penyimpanan, dan skor

- `mm_user` menyimpan nama dan avatar. `mm_session` menyimpan topik, tingkat, soal terpilih, ronde aktif, transkrip, hint, dan skor. State yang dimuat kembali diperiksa sebelum dipakai.
- Ronde berstatus `pending`, `active`, `solved`, atau `skipped`. Ronde yang aktif dimulai dengan pesan pembuka tutor. Jawaban yang dinilai benar menutup ronde sebagai `solved`. Skip menyelesaikan ronde dengan skor `0`.
- Skor untuk jawaban benar dihitung di frontend dengan `max(0, 100 − 15 × hints_used − 5 × max(0, student_messages − 3))`. Dengan 2 hint dan 5 pesan siswa, skor ronde adalah **60**. Permintaan hint memakai penghitungnya sendiri.
- Skor ringkasan adalah rata-rata ronde yang sudah berskor, termasuk ronde yang dilewati. Angka yang tampil dibulatkan, sedangkan label memakai rata-rata sebelum pembulatan. Ambangnya `Got it` mulai 80, `Almost there` mulai 50, dan `Needs practice` di bawah 50.
- Jika pengiriman terputus, payload tetap ditandai sebagai giliran yang belum selesai. **Retry** menggunakan giliran tersebut kembali tanpa menambah bubble atau menghitung pesan siswa kedua kali. Perubahan jumlah hint diterapkan ketika respons chat berhasil diterima.

[Implementasi penyimpanan](../frontend/src/state/app.tsx) · [Implementasi skor dan state](../frontend/src/state/session.ts) · [Penanganan Retry](../frontend/src/pages/Learn.tsx)

### Alur satu pesan tutor

```mermaid
sequenceDiagram
    actor S as Siswa
    participant UI as Browser
    participant API as FastAPI lokal
    participant GPU as Server inferensi
    S->>UI: Kirim langkah atau klik Get a hint
    UI->>UI: Simpan giliran yang belum selesai
    UI->>API: POST /chat dengan ID soal, riwayat, dan state hint
    API->>API: Ambil soal, periksa input, dan nilai percobaan
    alt Bisa dijawab oleh aturan backend
        API-->>UI: Penilaian atau template kebijakan
    else Perlu bimbingan dari model
        API->>GPU: POST /generate dengan prompt ChatML
        alt Inferensi awal gagal
            API-->>UI: HTTP 503, siswa dapat memilih Retry
        else Kandidat tersedia
            GPU-->>API: Teks kandidat
            API->>API: Validasi dan maksimal satu regenerasi jika perlu dan sempat
            API-->>UI: Balasan model yang lolos atau template pemulihan
        end
    end
    UI->>UI: Setelah sukses, simpan balasan dan perbarui ronde
```

1. `queueTurn()` menyimpan pesan siswa atau permintaan hint sebelum request dikirim. Teks siswa dari UI dibatasi 500 karakter. Payload berisi maksimal 64 pesan. Untuk riwayat yang lebih panjang, browser mengirim pembuka tutor dan 63 pesan terakhir serta menyimpan transkrip lengkap secara lokal.
2. FastAPI mengambil soal dengan `problem_id`, memeriksa pesan terakhir, lalu menilai klaim akhir jika bentuknya didukung. Penilaian memakai pencocokan pola, parser AST Python dengan operasi aritmetika terbatas, dan `Fraction` untuk membandingkan nilai. Sejumlah soal mempunyai pemeriksaan khusus untuk satuan atau langkah antara.
3. Jika generasi diperlukan, `build_prompt()` menggabungkan instruksi tutor, soal, pembuka, riwayat terpilih, observasi backend bila tersedia, dan pesan terakhir atau permintaan hint. Jendela riwayat prompt memiliki batas 12 giliran dan anggaran sekitar 2.800 karakter yang mencakup overhead serialisasi. Riwayat dipilih dari pesan terbaru yang lolos filter. Field kunci jawaban dan pembahasan dari bank tetap berada di FastAPI.
4. `applyReply()` mencatat balasan, progres, perubahan hint, dan tiket solusi jika ada. FastAPI menentukan `is_correct`, lalu frontend menyelesaikan ronde dan menghitung skor jika nilainya `true`.

[State sesi](../frontend/src/state/session.ts) · [Parser jawaban](../backend/app/assessment.py) · [Pembentuk prompt](../backend/app/tutor_prompt.py) · [Handler chat](../backend/app/routes/chat.py)

### Hint, progres, dan pembahasan

- **Hint.** Maksimal tiga per soal. Arahan prompt berurutan dari mengenali informasi atau konsep, memilih strategi, hingga menyusun perhitungan berikutnya. Kedalaman petunjuk pada fallback bergantung pada soal dan langkah yang dikenali.
- **Progres.** Backend memiliki status `correct`, `incorrect`, `intermediate`, `clarify`, dan `none`. Nilai progres `1.0` berarti jawaban benar. Jalur tertentu memberi `0.2` untuk langkah antara atau masukan numerik yang relevan dengan pemrosesan chat. Progres dihitung per balasan dengan heuristik dan dapat berubah mengikuti giliran berikutnya.
- **Pembahasan.** Percobaan yang diklasifikasikan `correct` atau `incorrect` mendapat tiket HMAC-SHA256 yang terikat pada ID soal dan kedaluwarsa setelah delapan jam. Restart FastAPI juga membuat tiket lama tidak berlaku karena kunci dibuat per proses. UI menyimpan tiket dan mengambil `{answer, steps}` ketika tombol **View solution** dibuka. Membuka pembahasan tidak mengubah skor atau menyelesaikan ronde yang masih aktif.

[Status dan batas request](../backend/app/models.py) · [Penanganan chat](../backend/app/routes/chat.py) · [Tiket solusi](../backend/app/solution_ticket.py) · [Endpoint pembahasan](../backend/app/routes/problems.py)

## 4. Kontrak API dan perpindahan data

| API | Endpoint | Kontrak ringkas |
| --- | --- | --- |
| FastAPI lokal | `GET /health` | Memberi status API, jumlah soal, `loaded`, `adapter_loaded`, `model_mode`, `model`, dan `error`. HTTP 200 atau `status: ok` saja belum memastikan adapter termuat. |
| FastAPI lokal | `GET /problems?topic=&difficulty=` | Mengembalikan `{problems, count}` dengan filter opsional. |
| FastAPI lokal | `GET /problems/{id}` | Mengembalikan satu soal dengan field publik, termasuk pembuka tutor. |
| FastAPI lokal | `POST /chat` | Menerima `problem_id`, `messages`, `hints_used`, `hint_requested`. Mengembalikan `reply`, `is_correct`, `progress`, `hints_used`, `source`, `flags`, `attempt_status`, dan `solution_ticket`. |
| FastAPI lokal | `POST /problems/{id}/solution` | Menerima `{ticket}`. Mengembalikan `{answer, steps}` bila tiket valid. Tiket tidak sah atau kedaluwarsa menghasilkan `403`. |
| Server GPU | `GET /health` | Memeriksa ketersediaan model dan adapter. Membutuhkan Bearer token. |
| Server GPU | `POST /generate` | Menerima `{prompt}` dan mengembalikan `{text}`. Membutuhkan Bearer token. GPU sibuk atau model belum tersedia menghasilkan `503`. |

Profil browser tidak dikirim sebagai field profil. Isi chat yang lolos filter dapat menjadi bagian prompt ke server GPU, termasuk nama atau data pribadi jika siswa menuliskannya di chat. Gunakan data contoh untuk demo. Nama dan transkrip lokal tersimpan pada browser yang sama. Kunci jawaban bank telah terlacak di riwayat Git, sehingga status **khusus backend** mengacu pada jalur akses aplikasi. [Kontrak FastAPI](../backend/README.md) · [Alur informasi](../README.md) · [Kontrak server GPU](../colab/README.md)

## 5. Dataset dan preprocessing

MathDial adalah dataset dialog tutor satu lawan satu untuk soal matematika bertahap. Dalam pengumpulannya, guru manusia berinteraksi dengan model bahasa yang berperan sebagai siswa dengan kesalahan matematika yang umum. Pipeline MathMentor memakai data bahasa Inggris. Kartu dataset mencantumkan lisensi **CC BY 4.0**. [Makalah MathDial, Macina dkk., Findings of EMNLP 2023](https://aclanthology.org/2023.findings-emnlp.372/) · [Kartu dataset MathDial](https://huggingface.co/datasets/eth-nlped/mathdial)

### Masukan, pembagian, dan keluaran

`data/raw/train.jsonl` berisi **2.262 baris dialog** untuk **1.035 `qid` unik**. Satu `qid` mengidentifikasi satu soal dan dapat muncul di beberapa dialog. Empat field yang diperiksa oleh pipeline adalah `qid`, `question`, `ground_truth`, dan `conversation`. File mentah juga memuat profil siswa simulasi, solusi salah, dan anotasi kebingungan serta penilaian guru. [Data mentah](../data/raw/) · [Skema dataset](https://huggingface.co/datasets/eth-nlped/mathdial#data-structure)

1. `prepare_mathdial.py` memecah dialog dengan `|EOM|` dan membaca peran serta tag dialog. Giliran guru dipetakan ke `assistant`, sementara siswa dipetakan ke `user`.
2. Skrip mengacak daftar `qid` dengan seed **42** dan menempatkan sekitar **10% `qid`** ke validation. Semua dialog dari satu soal ikut partisi `qid`-nya. File `test.jsonl` bawaan tersimpan sebagai data referensi. Pemeriksaan file lokal menemukan **318 `qid`** yang sama antara train dan test bawaan, sehingga pipeline proyek membuat validation tersendiri dari train.
3. Satu contoh supervised berisi instruksi tutor, soal, dan riwayat sebelum giliran guru dalam `messages`. Respons guru pada giliran tersebut disimpan di `target`. Contoh dibuat ketika riwayat sudah memuat giliran siswa. Metadata menyimpan `qid`, indeks giliran, dan flag kualitas sumber.
4. Skrip menulis `train.jsonl`, `validation.jsonl`, `split_manifest.json`, dan `preprocessing_report.json` ke `data/processed/mathdial_english_v1/`.

| Partisi | `qid` unik | Baris dialog sumber | Contoh supervised |
| --- | ---: | ---: | ---: |
| Train | 931 | 2.042 | 11.186 |
| Validation | 104 | 220 | 1.246 |
| Total | 1.035 | 2.262 | 12.432 |

Irisan `qid` antara train dan validation proyek adalah **0**. Heuristik menandai **540 baris sumber** karena angka jawaban akhir yang dikenali muncul dalam suatu giliran guru. Flag dipertahankan sebagai metadata, dan baris tersebut tetap diproses. Angka 540 menghitung kemunculan yang ditangkap pola, termasuk kemungkinan penyebutan angka yang sah dalam dialog. Mutu bimbingan pada dialog sumber bervariasi. [Skrip preprocessing](../ml/prepare_mathdial.py) · [Manifest split](../data/processed/mathdial_english_v1/split_manifest.json) · [Laporan preprocessing](../data/processed/mathdial_english_v1/preprocessing_report.json)

Perintah preprocessing dari root repo menggunakan input, output, seed, dan proporsi validation yang sama dengan konfigurasi default. Perintah ini menulis ulang keluaran preprocessing pada path yang disebutkan.

```powershell
python ml/prepare_mathdial.py --input data/raw/train.jsonl --output data/processed/mathdial_english_v1 --seed 42 --validation-fraction 0.1
```

### Bank soal aplikasi

Notebook pembuat bank mengambil `qid` unik dari validation dan mencari `ground_truth` yang sesuai dari sumber MathDial train bawaan. Ia menyaring kandidat berdasarkan ketersediaan jawaban angka, panjang soal, batas nilai, dan presisi, lalu memperkirakan jumlah langkah dari pembahasan. Tingkat kesulitan dibuat dari urutan jumlah langkah, dengan panjang soal sebagai pembeda jika jumlah langkah sama. Topik ditetapkan lewat kata kunci. Bank final memuat **45 soal**, dan seluruh `qid` bank tercantum dalam validation proyek. [Notebook pembuat bank](../ml/07_build_problem_bank.ipynb) · [Manifest split](../data/processed/mathdial_english_v1/split_manifest.json)

| Topik dalam aplikasi | Easy | Medium | Hard | Total |
| --- | ---: | ---: | ---: | ---: |
| Everyday Math | 5 | 5 | 5 | 15 |
| Fractions & Percents | 4 | 6 | 5 | 15 |
| Money & Shopping | 6 | 4 | 5 | 15 |
| Total | 15 | 15 | 15 | 45 |

`problem_bank.json` memuat kunci, nilai numerik, langkah solusi, dan hasil antara yang bisa dipakai backend. `problem_bank_public.json` adalah ekspor daftar soal. API membentuk respons publik dari bank lengkap dan menambahkan pembuka tutor melalui skema. Pada bank final, `n_steps` aktual berada di rentang 2–3 untuk Easy, 3–4 untuk Medium, dan 4 untuk Hard. Label kesulitan bersifat relatif dalam bank ini. Petunjuk jumlah langkah pada kartu tingkat di UI bersifat perkiraan dan tidak selalu cocok dengan nilai `n_steps` bank. [Bank lengkap](../data/problem_bank/problem_bank.json) · [Ekspor publik](../data/problem_bank/problem_bank_public.json) · [Rute soal](../backend/app/routes/problems.py) · [Label UI](../frontend/src/pages/Start.tsx)

## 6. Training dan artefak model

```text
MathDial train bawaan → pisahkan berdasarkan qid → contoh dialog train dan validation
Train → supervised fine-tuning Qwen dengan QLoRA → checkpoint dan adapter
Validation → pengukuran loss dan evaluasi generasi → masukan untuk penilaian kualitas
Adapter demo + model dasar → server inferensi → FastAPI → aplikasi
```

Model dasar adalah `Qwen/Qwen2.5-Math-1.5B`. QLoRA membekukan bobot model dasar yang dikuantisasi 4-bit dan mengoptimalkan parameter adapter LoRA. Pendekatan ini menekan kebutuhan memori training. Pada MathMentor, target fine-tuning adalah teks bimbingan guru setelah melihat konteks soal dan dialog sebelumnya. [Kartu model Qwen](https://huggingface.co/Qwen/Qwen2.5-Math-1.5B) · [Makalah QLoRA, Dettmers dkk., NeurIPS 2023](https://papers.neurips.cc/paper_files/paper/2023/hash/1feb87871436031bdc0f2beaa62a049b-Abstract-Conference.html)

| Parameter | Konfigurasi notebook training |
| --- | --- |
| Tokenisasi | `apply_chat_template()` untuk konteks dialog Qwen. Panjang maksimum 1.024 token. Untuk contoh yang terlalu panjang, notebook berupaya mempertahankan awalan system/soal serta konteks terbaru. |
| Perhitungan loss | Label token prompt dan padding diset ke `-100`. Loss dihitung pada token target balasan guru. |
| Kuantisasi | 4-bit NF4, *double quantization*, komputasi BF16 jika didukung atau FP16. |
| LoRA | Rank 16, alpha 32, dropout 0,05. Target modul `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`. |
| Optimisasi | `paged_adamw_8bit`, learning rate `2e-4`, warmup 5%, batch 1 per perangkat, akumulasi gradien 8, dan *gradient checkpointing*. |
| Jadwal | Konfigurasi 2 epoch, validasi per epoch, checkpoint setiap 50 langkah optimizer, dan retensi dua checkpoint terbaru. Notebook dapat melanjutkan dari checkpoint terakhir. |

Notebook dikonfigurasi menyimpan hasil training ke `models/qlora_main_en_v1/adapter` di Drive beserta tokenizer dan `metrics.json`. **Adapter yang dirujuk panduan demo** adalah `epoch1_keep`, yang juga menjadi default di notebook evaluasi. Server inferensi memerlukan `adapter_config.json` dan `adapter_model.safetensors` serta mengambil model dasar secara terpisah. Bobot adapter, log metrik training, dan keluaran mentah evaluasi tidak tersedia dalam snapshot Git ini. Konfigurasi dua epoch menjelaskan resep notebook, sementara loss aktual dan jumlah epoch yang selesai memerlukan artefak training yang tersimpan di luar repo. [Notebook training](../ml/train_mathdial_main.ipynb) · [Notebook evaluasi](../ml/eval_english.ipynb) · [Lokasi adapter demo](../README.md) · [Panduan inferensi](../colab/README.md)

### Cara inference menggunakan adapter

Server GPU memeriksa kecocokan konfigurasi adapter dengan Qwen, memuat model dasar 4-bit NF4 dan adapter PEFT, lalu mengaktifkan mode evaluasi. Prompt dikirim dalam format ChatML lengkap, sehingga tokenizer inferensi dipanggil tanpa menambah token khusus. Server menggunakan *greedy decoding* (`do_sample=False`), `repetition_penalty=1.1`, dan batas 128 token baru. Batas masukannya 64 KiB untuk body, 16.000 karakter untuk prompt, dan 2.048 token setelah tokenisasi. Satu generasi berjalan pada satu waktu. [Implementasi server GPU](../colab/inference_server.py)

## 7. Mengapa tutor masih bisa berulang di fallback

`source: template` mempunyai beberapa arti. Backend sengaja memakai template untuk penilaian benar atau salah, penolakan permintaan jawaban langsung, pengalihan topik tertentu, dan batas hint. **Fallback pemulihan** terjadi saat kandidat teks dari model tidak lolos pemeriksaan dan regenerasi tidak menghasilkan kandidat yang lolos atau tidak sempat dijalankan. Pada jalur ini, respons bertanda `unsafe_model_reply` disertai alasan penolakan awal, misalnya `off_context`, `answer_leak`, `math_error`, `format`, atau `repeat`. Tambahkan `?debug=1` pada `/learn` atau `/summary` untuk melihat sumber dan flag respons. [Validasi dan fallback](../backend/app/routes/chat.py) · [Mode debug](../frontend/README.md)

Backend memeriksa keluaran dengan pola teks, kosakata konteks soal, persamaan yang dapat dihitung, dan kemiripan leksikal terhadap balasan sebelumnya. Jika kandidat pertama ditolak dan anggaran waktu tersisa minimal dua detik, backend mencoba satu regenerasi dengan arahan koreksi. Bila model terus menghasilkan kandidat yang tidak lolos pada beberapa giliran siswa, sistem bisa kembali ke fallback pada setiap giliran itu. Pilihan template terbatas, khususnya untuk soal yang memakai petunjuk generik. Pemilihan template mencoba menghindari kalimat yang sudah pernah dipakai, tetapi daftar template dapat habis dan arahan yang sama bisa muncul lagi dengan susunan kata berbeda. Riwayat prompt yang dibatasi dan cakupan pemeriksaan langkah antara turut membatasi konteks yang dapat dipakai. [Handler chat](../backend/app/routes/chat.py) · [Pembentukan riwayat prompt](../backend/app/tutor_prompt.py) · [Temuan SIT](SIT_Report.md)

Jadi, pengulangan yang terlihat pengguna bisa terjadi **antar-giliran**. Untuk satu request yang menerima kandidat pertama, handler menjalankan paling banyak satu regenerasi. Saat inferensi awal gagal karena koneksi, timeout, atau model sibuk, API mengembalikan `503` agar siswa bisa memilih **Retry**. Template berbasis aturan masih bisa digunakan pada giliran yang dapat ditangani langsung. Keterbatasan ini diterima pada snapshot final, dan hasil SIT belum cukup untuk menentukan seberapa sering model, prompt, atau validator menjadi penyebab utama pengulangan. [Alur inferensi](../backend/app/routes/chat.py) · [Analisis SIT](SIT_Report.md)

## 8. Evaluasi dan hasil pengujian

### Evaluasi model dan SIT aplikasi

| Jenis evaluasi | Cara membaca hasil | Rujukan |
| --- | --- | --- |
| Loss saat training | Training menyediakan `train` dan `eval` metrics di `metrics.json`. Loss mengukur prediksi token target pada dataset. Angka loss aktual belum dapat ditelusuri dari snapshot repo. | [Notebook training](../ml/train_mathdial_main.ipynb) |
| Generasi model di notebook | `eval_english.ipynb` membandingkan adapter dengan `Qwen2.5-Math-1.5B-Instruct` dan `Qwen2.5-1.5B-Instruct` memakai prompt yang sama pada hingga 60 konteks validation. Ada kondisi normal dan permintaan langsung agar tutor memberikan jawaban. Evaluasi mencatat kandidat kebocoran angka, klaim jawaban akhir, panjang, repetisi, dan aspek kualitatif dari rubrik manual. | [Notebook evaluasi](../ml/eval_english.ipynb) · [Notebook penghitungan ulang metrik](../ml/06_recompute_metrics.ipynb) |
| SIT kontrak live, hasil historis | Replay yang tercatat mendapat **121/121 HTTP 200**, dengan **103 lulus otomatis**, **18 perlu review**, dan **0 gagal** menurut kontrak runner. | [SIT live](SIT_Report.md) · [Runner kontrak](../backend/sit_conversations.py) |
| SIT kualitas tutor live, hasil historis | Varian ChatML berurutan mendapat **56/56 HTTP 200** dari **30 skenario**. Pada 29 giliran bimbingan/hint, 12 memakai balasan model dan 17 memakai fallback. Review manual satu penilai menemukan 35/56 balasan memenuhi maksud giliran, sementara 25/44 balasan matematika memenuhi ketepatan sekaligus memberi langkah yang berguna. Review mencatat satu pengulangan makna dan empat pertanyaan yang sudah terjawab. | [Hasil SIT kualitas](SIT_Report.md) · [Runner kualitas](../backend/sit_tutor_quality.py) |
| SIT browser dengan inferensi tiruan, hasil historis | Laporan mencatat **4/4** pemeriksaan Chromium, termasuk alur sesi, pembahasan, Retry, dan layout pada viewport 360/768/1280 px. Pengujian ini mengukur perilaku UI dan kontrak integrasi menggunakan inferensi tiruan. | [Laporan SIT](SIT_Report.md) · [Panduan tes browser](../tests/browser/README.md) |

Evaluasi historis varian ChatML dilakukan bersamaan dengan perubahan validasi dan fallback. Perbandingannya tidak mengisolasi efek prompt. Angka keberhasilan HTTP menunjukkan request selesai, sedangkan review manual menilai apakah balasan mengikuti maksud siswa dan berguna secara matematika. Sampel terbatas dan kelompok validation dipakai untuk beberapa evaluasi proyek, sehingga hasil diperlakukan sebagai *smoke test* di lingkungan demo. [Laporan SIT](SIT_Report.md) · [Desain evaluasi](../ml/eval_english.ipynb)

### Pemeriksaan lokal pada snapshot dokumentasi

| Pemeriksaan | Hasil lokal |
| --- | --- |
| `npm --prefix frontend run check` dan TypeScript `--noEmit` | Lulus. |
| `python -B inference_check.py` dari `backend/` | Lulus dengan server HTTP tiruan lokal. |
| `python -B -m unittest discover -s tests` dari `backend/` | Menjalankan 37 tes. Run dokumentasi melaporkan empat kegagalan assertion dari tes/subtes integrasi HTTP mengenai jumlah panggilan inferensi. Tes mengasumsikan hitungan lama, sedangkan handler dapat mengirim satu panggilan tambahan untuk regenerasi. Timeout dua detik pada fixture berada tepat di ambang regenerasi, sehingga subkasus yang terkena dapat bergantung pada timing. |
| Kontrak server GPU, browser, dan SIT live | Tidak dijalankan ulang untuk dokumen ini. Lingkungan pengujian lokal sebelumnya juga belum memiliki `httpx` untuk tes kontrak server GPU. Angka historis di atas berasal dari laporan SIT. |

[Pemeriksaan sesi frontend](../frontend/checks/session.mjs) · [Tes HTTP integrasi](../backend/tests/test_http_integration.py) · [Pemeriksaan klien inferensi](../backend/inference_check.py)

## 9. Menjalankan demo dan memahami batas operasional

| Mode | Komponen dan konfigurasi | Bukti yang bisa diperagakan |
| --- | --- | --- |
| Mock | Jalankan Vite dari `frontend/` dengan `VITE_USE_MOCK=true` di `.env.local`. Browser memakai fixture buatan dan balasan simulasi. | Tampilan, alur sesi, skor, hint, transkrip, serta pembahasan sesuai perilaku simulator. |
| Live | Jalankan Vite di `localhost:5173`, FastAPI di `127.0.0.1:8000`, dan server inferensi GPU beserta tunnel pada runtime yang mengizinkannya. Atur `VITE_USE_MOCK=false`, `VITE_API_URL=http://localhost:8000`, lalu `INFERENCE_URL` dan `INFERENCE_TOKEN` di `backend/.env`. | Integrasi adapter dapat diperagakan dengan `loaded: true` dan `adapter_loaded: true` pada `/health`, serta sedikitnya satu giliran dengan `source: model` di mode debug. |
| Tes integrasi lokal | Jalankan suite Python atau browser dengan stub inferensi sesuai panduan tes. | Kontrak aplikasi, penanganan kondisi gagal, dan Retry dengan respons yang dapat dikendalikan. |

Timeout inferensi di gateway default 45 detik dan dapat dikonfigurasi sampai 55 detik. Frontend memberi request chat waktu hingga 60 detik. Cloudflare Quick Tunnel memberi URL sementara. Jika URL berubah, FastAPI memerlukan origin baru dan restart. Token disimpan pada FastAPI dan runtime GPU. Kesiapan live bergantung pada adapter yang cocok, runtime CUDA, koneksi tunnel, dan ketersediaan satu slot generasi. [Setup utama](../README.md) · [Konfigurasi backend](../backend/README.md) · [Konfigurasi frontend](../frontend/README.md) · [Setup server GPU](../colab/README.md)

## 10. Peta repositori untuk presentasi

| Jika ditanya tentang | Buka file ini |
| --- | --- |
| Perjalanan siswa dan perhitungan skor | [Start.tsx](../frontend/src/pages/Start.tsx) · [Learn.tsx](../frontend/src/pages/Learn.tsx) · [session.ts](../frontend/src/state/session.ts) · [Results.tsx](../frontend/src/pages/Results.tsx) |
| Penilaian jawaban dan pemberian petunjuk | [assessment.py](../backend/app/assessment.py) · [chat.py](../backend/app/routes/chat.py) · [tutor_prompt.py](../backend/app/tutor_prompt.py) |
| Penyajian soal dan akses pembahasan | [problems.py](../backend/app/routes/problems.py) · [solution_ticket.py](../backend/app/solution_ticket.py) |
| Reproduksi data, training, dan evaluasi | [prepare_mathdial.py](../ml/prepare_mathdial.py) · [train_mathdial_main.ipynb](../ml/train_mathdial_main.ipynb) · [eval_english.ipynb](../ml/eval_english.ipynb) |
| Cara model dihubungkan ke aplikasi | [inference.py](../backend/app/inference.py) · [inference_server.py](../colab/inference_server.py) · [Panduan Colab](../colab/README.md) |
| Bukti pengujian dan keterbatasan | [Laporan SIT](SIT_Report.md) · [Tes backend](../backend/tests/) · [Tes browser](../tests/browser/) |
