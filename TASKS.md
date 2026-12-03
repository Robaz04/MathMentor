# MathMentor — Task List

## Fase 0 — Persiapan
- [x] **T0.1** Finalisasi `PRD.md` dan kunci kriteria penerimaan.
- [ ] **T0.1a** Jalankan notebook eksplorasi awal dan catat hasilnya; file notebook sudah disiapkan.
- [ ] **T0.2** Buat struktur proyek `ml/`, `backend/`, `frontend/`, `docs/`.
- [ ] **T0.3** Siapkan Colab T4, Google Drive, dan folder data/checkpoint/adapter.
- [ ] **T0.4** Catat spesifikasi RTX 3050 (termasuk VRAM) dan rencana uji inference quantized.

## Fase 1 — Eksplorasi dan Data
- [ ] **T1.1** Jalankan `ml/01_mathdial_exploration.ipynb` untuk mengeksplorasi MathDial; lisensi/sitasi sudah dikonfirmasi pemilik proyek. Verifikasi skema, dialog, unit soal, panjang turn, distribusi langkah, dan overlap `qid`.
- [ ] **T1.2** Jalankan pilot terjemahan sekitar 100 sampel dari `translation_pilot_source.jsonl`; bandingkan metode MT/LLM dan pilih berdasarkan kualitas.
- [ ] **T1.3** Buat pipeline terjemahan dengan cache, checkpoint, dan proteksi angka/ekspresi.
- [ ] **T1.4** Validasi otomatis angka, panjang, dan peran dialog; periksa sekitar 100 turn secara manual.
- [ ] **T1.5** Bagi train/val/test per soal untuk mencegah kebocoran.
- [ ] **T1.6** Format chat dan pastikan loss hanya dihitung pada giliran tutor.
- [ ] **T1.7** Kurasi bank soal 30–50 soal cerita aritmetika Indonesia, 10–15 per tingkat mudah/sedang/sulit; verifikasi solusi manual.
- [ ] **T1.8** Definisikan set uji Indonesia 50–100 soal jika data memungkinkan, termasuk prompt adversarial dan rubrik penilaian.

**Output:** dataset Indonesia yang tervalidasi dan terpisah, bank soal JSON, serta set evaluasi held-out.

## Fase 2 — Baseline dan Training Model
- [ ] **T2.1** Uji baseline prompt-only pada soal Indonesia; simpan prompt dan keluaran.
- [ ] **T2.2** Implementasikan notebook QLoRA: tokenisasi, masking tutor-only, konfigurasi, trainer, logging, dan checkpoint Google Drive.
- [ ] **T2.3** Jalankan training pilot; cek konsumsi VRAM, loss, kualitas keluaran, dan konfigurasi.
- [ ] **T2.4** Jalankan training utama dan simpan adapter serta kurva train/validation loss.
- [ ] **T2.5** Uji manual pada soal held-out dan iterasikan hanya berdasarkan temuan terukur.
- [ ] **T2.6** Quantize/uji adapter di RTX 3050; ukur VRAM, RAM, dan latensi.
- [ ] **T2.7** Siapkan fallback tutor template jika inference model tidak layak; tampilkan mode aktif dengan jelas.

**Output:** adapter, kurva loss, skrip inference, dan hasil uji perangkat lokal.

## Fase 3 — Evaluasi Model
- [ ] **T3.1** Buat evaluator kebocoran jawaban akhir dan gaya Socratic.
- [ ] **T3.2** Uji prompt adversarial Indonesia, termasuk permintaan langsung dan upaya mengubah instruksi.
- [ ] **T3.3** Nilai relevansi hint dan kefasihan Indonesia dengan rubrik manual pada sampel.
- [ ] **T3.4** Bandingkan base vs fine-tuned pada set uji dan kondisi prompt yang sama.
- [ ] **T3.5** Dokumentasikan metrik, kurva loss, analisis kegagalan, dan keterbatasan.
- [ ] **T3.6** Lakukan smoke test Inggris sebagai uji fungsional saja; jangan klaim performa bilingual.

**Output:** tabel evaluasi dan analisis hasil.

## Fase 4 — Backend (FastAPI)
- [ ] **T4.1** Buat skeleton FastAPI, CORS localhost, dan `GET /health` yang melaporkan model serta mode inference.
- [ ] **T4.2** Implementasikan loader model saat startup dan inference adapter.
- [ ] **T4.3** Implementasikan `GET /problems` dan `GET /problems/{id}` tanpa mengekspos jawaban/solusi.
- [ ] **T4.4** Implementasikan `POST /chat` dengan konteks solusi tersembunyi, bahasa sesi, dan hint bertahap.
- [ ] **T4.5** Terapkan penolakan sopan atas permintaan jawaban akhir dan pengalihan kembali ke soal.
- [ ] **T4.6** Terapkan pemeriksaan bahasa sesi; jika bahasa pesan berbeda, minta siswa kembali ke bahasa sesi.
- [ ] **T4.7** Implementasikan deteksi jawaban, progress heuristik, skor, filter kebocoran, regenerasi maksimal dua kali, dan fallback hint.
- [ ] **T4.8** Tangani timeout/error, logging tanpa membocorkan solusi, dan tes endpoint.

## Fase 5 — Frontend (React + Tailwind)
- [ ] **T5.1** Siapkan routing, layout mobile-first, state sesi, localStorage, dan pilihan bahasa Indonesia/Inggris.
- [ ] **T5.2** Bangun Beranda dan pemilihan tingkat kesulitan.
- [ ] **T5.3** Bangun ruang tutor: soal, chat, hint (maksimum tiga), progress, loading/error, serta alur tiga soal.
- [ ] **T5.4** Bangun ringkasan sesi: skor, hint, waktu, jumlah selesai, dan interpretasi yang diberi label heuristik.
- [ ] **T5.5** Bangun halaman Tentang/Panduan dan status model/server.
- [ ] **T5.6** Uji bahasa UI dan konsistensi bahasa tutor pada kedua mode.
- [ ] **T5.7** Uji responsif pada 360px, tablet, dan desktop.

## Fase 6 — Integrasi dan Penutup
- [ ] **T6.1** Uji end-to-end sesi tiga soal untuk tiap tingkat kesulitan.
- [ ] **T6.2** Uji kebocoran jawaban, permintaan adversarial, bahasa campuran, error server, dan fallback template.
- [ ] **T6.3** Perbaiki bug dan tulis README berisi setup, cara menjalankan, kebutuhan perangkat, serta batasan.
- [ ] **T6.4** Susun demo/laporan: tujuan, data, training, evaluasi, aplikasi, keterbatasan, dan future work.
- [ ] **T6.5** (Opsional) Eksperimen model yang lebih besar sebagai future work.

## Definition of Done
- Pipeline menghasilkan adapter dan kurva loss yang dapat ditinjau.
- Evaluasi base vs fine-tuned bahasa Indonesia terdokumentasi.
- Satu sesi lokal tiga soal berjalan hingga ringkasan.
- Tutor mengikuti bahasa sesi dan diuji menolak permintaan jawaban akhir.
- Mode model atau fallback template terlihat jelas.
- README dan materi demo tersedia.
