# MathMentor — PRD

Draf v0.2 · 3 Desember 2026 · Mini project deep learning

## 1. Latar Belakang dan Tujuan

MathMentor adalah Intelligent Tutoring System (ITS) berbasis web yang membimbing siswa mengerjakan soal cerita aritmetika dengan pendekatan Socratic. Tutor memberi pertanyaan pancingan dan hint bertahap, bukan jawaban akhir.

Tujuan proyek:
1. Menguji apakah Qwen2.5-Math-1.5B yang di-fine-tune dengan QLoRA pada dialog tutoring berbahasa Indonesia menunjukkan perilaku tutoring yang lebih baik daripada model dasar.
2. Membuat aplikasi lokal yang mendemonstrasikan alur tutoring lengkap.
3. Menyediakan bukti proses deep learning berupa adapter, kurva loss, dan evaluasi base vs fine-tuned.

Klaim utama adalah perilaku tutoring model, bukan peningkatan hasil belajar siswa. Klaim hasil belajar memerlukan uji pengguna yang tidak termasuk scope MVP.

## 2. Pengguna dan Use Case

- Pengguna utama: siswa SMP.
- Materi: satu jenis materi, soal cerita aritmetika, dengan tingkat mudah, sedang, dan sulit.
- Alur: pengguna memilih nama, bahasa sesi, tingkat kesulitan, lalu mengerjakan tiga soal bersama tutor dan melihat ringkasan sesi.
- Penilai: reviewer yang menilai aplikasi, pipeline ML, dan evaluasi.

## 3. Scope

### In scope
- Fine-tuning Qwen2.5-Math-1.5B dengan QLoRA di Google Colab T4, menggunakan MathDial yang diterjemahkan ke bahasa Indonesia.
- Aplikasi lokal: FastAPI, React, dan Tailwind.
- UI dan sesi tutor berbahasa Indonesia atau Inggris. Bahasa Indonesia adalah prioritas dan satu-satunya bahasa evaluasi utama. Sesi Inggris memakai model prompt-only; kualitasnya bukan klaim proyek.
- Satu sesi terdiri dari tiga soal dari tingkat kesulitan terpilih.
- Bank soal terkurasi, hint bertahap, ringkasan, evaluasi model.

### Out of scope
- Deployment publik, login, dan database server.
- Materi selain soal cerita aritmetika.
- Klaim peningkatan hasil belajar tanpa evaluasi pengguna.

### Future work
- Eksperimen Qwen2.5-Math-7B.
- Evaluasi pengguna dan pemahaman jangka panjang.

## 4. Keputusan dan Asumsi

| Keputusan | Status |
|---|---|
| Model utama Qwen2.5-Math-1.5B dengan QLoRA 4-bit; training di Colab T4 | Terkunci |
| Dataset MathDial diterjemahkan ke Indonesia; lakukan pilot dan validasi sebelum pipeline penuh | Terkunci |
| Fokus pengalaman dan evaluasi utama adalah bahasa Indonesia; Inggris tersedia sebagai fitur pendamping prompt-only | Terkunci |
| Aplikasi berjalan lokal tanpa login; nama dan state sesi disimpan di localStorage, backend stateless | Terkunci |
| Target perangkat inference: RTX 3050, i5 gen 12, RAM 16 GB; uji adapter quantized lebih awal | Terkunci |
| Jika adapter quantized tidak layak dijalankan, gunakan tutor template sebagai fallback yang diberi label jelas | Terkunci |
| Satu materi soal cerita aritmetika dengan tingkat mudah, sedang, sulit | Terkunci |
| Sesi terdiri dari tiga soal | Terkunci |
| Difficulty ditentukan secara heuristik dari jumlah langkah: mudah ≤3, sedang 4–5, sulit ≥6; validasi setelah eksplorasi data | Asumsi untuk MVP |
| Bank soal awal 30–50 soal, sekitar 10–15 per tingkat, diverifikasi manual | Asumsi |
| Progress berbasis kecocokan nilai antara dan jumlah langkah; hanya indikator kasar, bukan ukuran pemahaman tervalidasi | Asumsi |
| Skor per soal = max(0, 100 − 15 × hint terpakai − 5 × jawaban salah) | Asumsi |

## 5. Kebutuhan Fungsional

### 5.1 Beranda
- Input nama dan pilihan bahasa UI/sesi (Indonesia atau Inggris).
- Simpan nama dan preferensi bahasa di localStorage.
- Tolak nama kosong dengan pesan jelas.

### 5.2 Pilih sesi
- Pilih satu tingkat kesulitan: mudah, sedang, atau sulit.
- Tampilkan hanya tingkat yang memiliki soal.
- Buat sesi berisi tiga soal dari tingkat terpilih.

### 5.3 Ruang tutor
- Layout desktop split-screen dan mobile atas-bawah: soal, progress, dan chat.
- Maksimum tiga hint per soal dengan urutan umum ke lebih spesifik; hint terakhir tetap tidak mengungkap jawaban akhir.
- Tutor konsisten memakai bahasa sesi. Jika pesan siswa terdeteksi memakai bahasa lain, tutor meminta siswa kembali ke bahasa sesi.
- Jika siswa meminta jawaban akhir atau mencoba mengubah instruksi, tutor menolak dengan sopan dan mengarahkan kembali ke langkah pengerjaan.
- Deteksi jawaban benar dan progress dilakukan secara rule-based sebagai heuristik MVP.
- Skor per soal memakai aturan pada bagian 4.
- Loading, error ramah, dan tombol coba lagi.
- Setelah soal selesai, sediakan soal berikutnya atau ringkasan jika tiga soal tuntas.

### 5.4 Ringkasan sesi
- Tampilkan skor rata-rata, hint terpakai, jumlah soal selesai, dan durasi.
- Interpretasi rule-based: Paham (≥80), Cukup (50–79), Perlu latihan (<50), disertai saran.
- Label sebagai ringkasan performa sesi, bukan diagnosis pemahaman.

### 5.5 Tentang dan panduan
- Panduan penggunaan dan penjelasan pendekatan Socratic.
- Status server melalui `GET /health`, termasuk nama model aktif dan mode (fine-tuned, base, atau template).

## 6. Data dan Model

### 6.1 Pipeline data
1. Muat MathDial; verifikasi struktur, lisensi, format dialog, dan unit soal.
2. Pilot terjemahan sekitar 100 sampel dengan MT dan/atau LLM; pilih metode berdasarkan kualitas.
3. Cache terjemahan dan simpan checkpoint berkala.
4. Lindungi angka dan ekspresi matematika; validasi otomatis dan periksa sekitar 100 turn secara manual.
5. Pisahkan train/val/test per soal untuk mencegah kebocoran.
6. Format dialog sebagai chat. Loss hanya dihitung pada giliran tutor.
7. Kurasi bank soal Indonesia 30–50 soal dengan jawaban dan langkah solusi yang hanya disimpan di backend.

Bahasa Inggris tidak menjadi bagian dari fine-tuning atau evaluasi utama. Uji fungsional Inggris boleh dilakukan sebagai smoke test.

### 6.2 Training dan inference
- Base model: Qwen2.5-Math-1.5B.
- QLoRA 4-bit NF4; titik awal r=16, alpha=32, dropout=0.05, target seluruh linear layer.
- Learning rate awal sekitar 2e-4, 2–3 epoch, sequence length sekitar 1024; sesuaikan berdasarkan memori dan validasi.
- Simpan checkpoint dan adapter ke Google Drive.
- Uji adapter quantized pada RTX 3050 (VRAM perlu dikonfirmasi); ukur waktu respons dan penggunaan memori.
- Fallback template hanya digunakan jika model tidak layak berjalan, dan status mode ditampilkan dengan jelas.

## 7. Evaluasi

- Set uji Indonesia: 50–100 soal held-out jika ukuran data memungkinkan; semua perbandingan memakai prompt dan kondisi yang sama.
- Bandingkan base prompt-only dengan fine-tuned.
- Metrik utama:
  - Kebocoran jawaban akhir: target awal <10% pada set uji, termasuk prompt adversarial yang meminta jawaban atau mencoba mengubah instruksi.
  - Gaya Socratic: target awal >80% respons berupa pertanyaan atau hint, bukan solusi langsung.
- Metrik pendukung:
  - Relevansi hint: rubrik 1–5 pada sekitar 30 sampel, target rata-rata ≥3,5.
  - Kefasihan Indonesia: rubrik 1–5 pada sekitar 30 sampel, target rata-rata ≥4.
  - Validation loss menurun stabil; laporkan kurva loss.
- Catat metode, hasil, sampel kegagalan, dan keterbatasan. Filter otomatis tidak menjamin kebocoran nol.

## 8. Arsitektur dan API

`React (localhost:5173) --HTTP/JSON--> FastAPI (localhost:8000) --> model + adapter lokal`

Backend stateless; jawaban benar dan langkah solusi tidak pernah dikirim ke frontend.

- `GET /health` → status, nama model, dan mode inference.
- `GET /problems?difficulty=` → daftar soal tanpa jawaban.
- `GET /problems/{id}` → detail soal tanpa jawaban atau solusi.
- `POST /chat` menerima `problem_id`, `messages`, `session_language`, `hints_used`, dan `hint_requested`.
- Respons chat berisi `reply`, `is_correct`, `progress`, dan `hints_used`.
- Backend menyusun prompt dari solusi tersembunyi, bahasa sesi, dan tahap hint.
- Perlindungan kebocoran: instruksi system, pemeriksaan jawaban akhir, regenerasi maksimal dua kali, lalu fallback hint template.
- Deteksi bahasa pesan merupakan heuristik. Untuk sesi yang bahasanya tidak sesuai, balas dengan pesan pengarah yang sesuai bahasa sesi.

## 9. Risiko dan Mitigasi

| Risiko | Mitigasi |
|---|---|
| Terjemahan mengubah angka atau makna matematika | Pilot, proteksi ekspresi, validasi otomatis, pemeriksaan manual |
| Model kurang fasih atau kurang patuh dalam bahasa Indonesia | Evaluasi baseline, fine-tuning, rubrik manual, fallback terkontrol |
| Jawaban akhir bocor atau hint salah | Prompt, filter backend, regenerasi terbatas, fallback template, evaluasi adversarial |
| VRAM RTX 3050 tidak cukup | Uji quantization dan memori lebih awal; fallback template berlabel jelas |
| Progress heuristik menyesatkan | Tampilkan sebagai indikator, bukan ukuran pemahaman |
| Scope membesar | Pertahankan satu materi dan tiga tingkat kesulitan; fitur lain masuk future work |

## 10. Definition of Done

- Pipeline data dan training dapat dijalankan ulang dan menghasilkan adapter serta kurva loss.
- Evaluasi base vs fine-tuned bahasa Indonesia terdokumentasi dengan metrik utama dan analisis kegagalan.
- Aplikasi lokal menyelesaikan satu sesi tiga soal dari awal sampai ringkasan.
- Bahasa sesi dipatuhi dan permintaan jawaban akhir diuji dengan prompt adversarial.
- Model berjalan dengan adapter quantized di perangkat target atau aplikasi memakai fallback template dengan status yang jelas.
- README, PRD final, task list, dan materi demo tersedia.
