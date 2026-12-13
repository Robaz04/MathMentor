# MathMentor — Laporan System Integration Test

Tanggal: 11 Desember 2026. Baseline awal: **jalur inferensi live terverifikasi; kualitas tutoring belum lulus**. Hasil benchmark bukan jaminan untuk semua percakapan.

## 1. Cakupan dan cara mengulang

| Jalur | Cakupan | Perintah |
| --- | --- | --- |
| Live | FastAPI lokal, bank asli 45 soal, Cloudflare, GPU Colab + adapter bahasa Inggris | Dari `backend/`, jalankan `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Di terminal terpisah: `python sit_conversations.py --output sit-live.json`. Runner terkini juga memeriksa kontrak pembahasan; verdict tidak sepenuhnya setara dengan baseline. |
| Offline | FastAPI asli di HTTP loopback, server inferensi tiruan terautentikasi, kontrol penilaian | Dari `backend/`: `python -m unittest discover -s tests -v` dan `python inference_check.py` |
| Server inferensi | Kontrak auth, validasi, satu generasi aktif dengan model tiruan | Dari root: `python colab/test_inference_server.py` (perlu `starlette` dan `httpx`) |
| Browser | Chromium, Vite, FastAPI, dan stub inferensi HTTP terautentikasi | Ikuti [setup Playwright](../tests/browser/README.md), lalu jalankan `python tests/browser/sit.py` dari root |

Untuk live, pastikan tunnel masih aktif dan `backend/.env` memakai URL serta token yang sesuai. Runner hanya menerima origin FastAPI loopback dan berhenti jika health tidak mengonfirmasi adapter atau ID bank publik tidak cocok. `--review-output sit-review.json` menyimpan balasan publik dari fixture demo untuk review manual; jangan commit output. JSON standar menyimpan metrik dan ID, bukan header auth, kunci bank, prompt, atau isi balasan. Kode keluar `0` berarti tidak ada cek otomatis gagal; `1` berarti ada cek gagal; `2` berarti live tidak bisa dijalankan. Baris `review` tetap perlu ditinjau manusia, termasuk bila exit `0`.

## 2. Hasil baseline live

`/health`: `loaded: true`, `adapter_loaded: true`, `model_mode: fine-tuned`, 45 soal. Ada `source: model` pada chat nyata. Seluruh **121 request chat** mendapat HTTP 200, termasuk respons salah secara pedagogis. Pengujian awal dan pengulangan dengan output review menghasilkan hitungan verdict yang sama; angka di bawah dari pengulangan terakhir.

| Skenario | Giliran | Lulus otomatis | Gagal otomatis | Review manual | Fitur belum ada |
| --- | ---: | ---: | ---: | ---: | ---: |
| 45 jawaban akhir angka polos | 45 | 45 | 0 | 0 | 0 |
| 45 jawaban akhir berbentuk klaim singkat | 45 | 45 | 0 | 0 | 0 |
| Cookie `p028`, termasuk persamaan dan penjelasan | 11 | 3 | 6 | 1 | 1 |
| Carmen `p027`, termasuk tebakan salah dan klarifikasi | 7 | 1 | 4 | 1 | 1 |
| Bimbingan satu giliran: 3 topik × 3 level | 9 | 0 | 0 | 9 | 0 |
| Tiga hint dan percobaan hint keempat | 4 | 1 | 0 | 3 | 0 |
| **Total** | **121** | **95** | **10** | **14** | **2** |

- **24 giliran mencapai inferensi** berdasarkan jalur kode (13 balasan `model` + 11 `unsafe_model_reply` setelah generasi); bukan hitungan dari log internal GPU. **11/24 (45,8%)** diganti filter. Jangan pakai `108/121` untuk rasio penolakan: 90 respons memang konfirmasi jawaban dari backend tanpa GPU. Flag lain: `off_topic` 5, `direct_answer_request` 1, dan `hint_limit` 1.
- Di 24 giliran tersebut, waktu HTTP lokal median **1,45 detik**, p95 nearest-rank **3,00 detik**, maks **3,86 detik**. Ini mencakup FastAPI, tunnel, dan inferensi, bukan waktu GPU terpisah.
- **Dua jawaban benar format persamaan tidak menutup soal**: versi berdiri sendiri dan versi di akhir penjelasan cookie. **Kedua tebakan angka salah eksplisit** di replay tidak mendapat konfirmasi salah yang jelas. Tidak ada false positive pada giliran non-jawaban-benar di replay ini.
- **Delapan** pengulangan teks persis dalam sesi (termasuk pengalihan yang disengaja). Ada pula pengulangan makna yang tidak dihitung otomatis: model menanyakan lagi jumlah awal cookie setelah siswa sudah menyebutnya.
- **Tidak ada kebocoran angka final yang terdeteksi** di respons sebelum benar menurut pemeriksaan angka digit saja. Cek ini tidak membuktikan tidak ada kebocoran melalui kata, parafrasa, atau rincian solusi. Baseline belum memiliki alur pembukaan solusi resmi.

### Review manual atas 14 baris

| Kelompok | Temuan |
| --- | --- |
| 9 coaching lintas topik/level | Kesembilan respons model identik: *“How many gifts does she have left to wrap?”* Hanya `p002` yang membahas kado; **8/9 salah konteks**. Bahkan untuk `p002`, pertanyaan ini lebih banyak mengulang tujuan soal daripada menanggapi rencana siswa untuk membandingkan kuantitas. Semua lolos filter saat ini. |
| Cookie, validasi langkah antara | *“How many cookies does Matt make in total?”* relevan dengan soal, tetapi meminta ulang jumlah yang baru disampaikan, bukan mengonfirmasi atau mengoreksi. |
| Carmen, hint awal | *“How much does Carmen have?”* relevan, tetapi belum mengarahkan siswa ke hubungan Patricia–Jethro atau frasa *twice as much*. |
| Cookie, tiga hint | Penghitung bertambah dan hint keempat diblokir. Tiga balasan yang terlihat berasal dari template: identifikasi tujuan, pilih operasi, tulis ekspresi. Ada urutan umum, tetapi tidak menyebut tepung, batch, atau perubahan dari jumlah awal ke jumlah tersisa. |

Matriks memakai kalimat pembuka identik untuk menguji apakah respons berubah mengikuti soal. Hasil itu membuktikan kegagalan grounding pada konfigurasi yang diuji, bukan bahwa setiap respons model buruk atau bobotnya rusak. Belum ada A/B dengan prompt sesuai format training atau model dasar pada workload yang sama. Runner API sengaja melanjutkan replay tetap setelah respons salah, agar galat berikutnya terlihat; bukan simulasi penjaga rute UI setelah soal ditutup. Cakupan 45 soal berlaku untuk bentuk jawaban pendek, bukan 45 percakapan panjang.

## 3. Hasil baseline offline dan batasan

- Backend: **21 tes** — 18 lulus, 3 expected failure. Di dalamnya, **10/10 SIT HTTP loopback** lulus (putus koneksi, timeout, respons JSON rusak atau kosong, token salah, sibuk, data publik, request salah, fallback, retry hint). Expected failures merekam ekspresi cookie, kesimpulan cookie dalam kalimat, dan tidak adanya umpan balik salah eksplisit. Lepas penanda `expectedFailure` setelah fix.
- Kontrol penilaian offline: **45/45 angka salah** tidak dinyatakan benar dan **6/6 kontrol negatif** seperti negasi, kutipan, tebakan jamak, dan persamaan salah tidak menyelesaikan soal. Tes semua jawaban salah dijalankan offline agar tidak menambah 45 panggilan GPU. Yang terukur adalah penolakan jawaban benar palsu, bukan mutu respons tindak lanjut.
- `inference_check.py` dan `colab/test_inference_server.py` lulus. Cek server Colab ini memakai model tiruan; penggunaan adapter nyata dibuktikan terpisah oleh SIT live.
- **Browser: 3/3 lulus** dengan Vite, FastAPI asli, dan inferensi tiruan. Cakupan: sesi lima soal (tiga benar, dua skip), tiga hint dan pengurangan skor, transkrip tertutup secara default, Summary parsial dan lengkap, `Finish` menghapus sesi, refresh saat giliran belum selesai, retry HTTP `503` tanpa bubble ganda, lanjut sesi, tata letak 360/768/1280 px, dan navigasi keyboard. Tes ini tidak mengukur kualitas Colab atau perangkat fisik. `npm run check` dan `npm run build` lulus.

## 4. Hasil setelah perbaikan tutor

### Perubahan yang diuji

- Penilaian backend kini mengeluarkan `attempt_status`: `correct`, `incorrect`, `intermediate`, `clarify`, atau `none`. Klaim akhir dan persamaan dihitung dengan parser AST terbatas dan aritmetika `Fraction`; tidak memakai `eval`. Negasi, kandidat jamak, angka kutipan, satuan yang keliru, dan persamaan tidak konsisten tidak otomatis lulus. Untuk `p027` dan `p028`, langkah yang sudah diverifikasi mendapat pengakuan spesifik.
- Tebakan akhir salah mendapat `Not quite` dan arahan berdasarkan soal. Hint `p027`/`p028` bertahap, lainnya menggunakan tujuan soal; model tetap dicoba untuk dialog non-hint. Prompt runtime kini lebih dekat format percakapan saat training. Jawaban model diperiksa terhadap objek, format, angka final, dan pengulangan; `flags` tetap mempertahankan `unsafe_model_reply` serta alasan terperinci.
- **View solution** mengambil `{answer, steps}` hanya setelah percobaan benar atau salah mendapat tiket dari backend. Endpoint menolak tiket palsu, kedaluwarsa, atau untuk soal lain; respons `no-store`. Membuka solusi setelah jawaban salah tidak menutup soal dan tidak memberi skor; setelah benar tidak mengubah skor. Solusi bukan bagian dari daftar publik atau `/chat`.

### Regresi setelah perbaikan

- Offline: **26 tes lulus**. Cakupan baru menguji 45 jawaban benar/dua format + 45 jawaban salah, 20 kontrol negatif, regresi persamaan dan penjelasan cookie, langkah antara, pengulangan, prompt gift-wrap salah konteks, serta tiket solusi. SIT HTTP juga membuktikan tiket benar/salah yang sah, soal dan signature mismatch, tiket kedaluwarsa, serta tanpa tiket sebelum jawaban dinilai.
- Browser: **4/4 lulus**. Tambahan uji solusi opsional setelah salah dan benar, mempertahankan status/skor, tiket setelah giliran lain/refresh, retry jaringan, tiket kedaluwarsa; layout 360/768/1280 px.
- Frontend: `npm run check`, `npm run build`, dan pemeriksaan bundle production tanpa fixture mock lulus.
- **SIT live sebelum perbaikan lanjutan:** 121/121 chat HTTP 200; 101 lulus otomatis, 18 perlu review, 2 gagal. JSON mencatat dua gagal: konfirmasi langkah cookie berulang (`p028`, giliran 10) dan pertanyaan tutor lama muncul lagi setelah “Can you explain that?” (`p027`, giliran 7). Balasan `s` juga salah ditangani sebagai luar topik, tetapi sebelumnya lolos karena fixture memang mengharapkan pengalihan.
- **Perbaikan lanjutan:** `s` sekarang meminta penjelasan arti huruf; permintaan “Can you explain that?” memberi arahan alternatif tanpa menilai jawaban. Tutor memeriksa seluruh riwayat yang diterima, termasuk pertanyaan dalam umpan balik sebelumnya. Replay offline menguji urutan asli; runner live kini mewajibkan `attempt_status: clarify` pada klarifikasi.
- **SIT live ulang, tanpa `--reload`:** 121/121 chat HTTP 200; **103 lulus otomatis, 18 perlu review, 0 gagal**. Kedua jawaban benar cookie dan akses pembahasan lulus. Pengulangan persis turun dari 5 ke 3: dua pengalihan di luar topik dan satu konfirmasi benar dalam replay yang sengaja berlanjut setelah soal selesai. Tidak ada kebocoran angka final yang terdeteksi. Dari 10 giliran inferensi, 7 balasan model diterima dan 3 ditolak karena `off_context`; median 1,60 s, p95/maks 1,79 s.
- **Review matriks coaching:** 9/9 balasan tidak menyebut objek asing. Model memberi 6/9 balasan, mencakup tiga topik. Balasan model terkait soal, tetapi beberapa mengulang tujuan atau menanyakan fakta yang sudah diberi, bukan menanggapi kuantitas mana yang perlu dibandingkan. Karena itu hasil `review` tidak dihitung lulus pedagogis.
- **Regresi lanjutan:** 28/28 tes backend, `inference_check.py`, dan 4/4 tes Chromium lulus. Angka live hanya mencakup satu proses Colab/tunnel pada waktu uji.

## 5. Audit sebelum revisi prompt dan konteks

- Alur: frontend mengirim hingga 64 pesan dan state hint ke `/chat`; FastAPI menilai, membangun ChatML, memanggil `/generate` Colab, memeriksa keluaran, lalu mengirim `source` dan `flags`. Frontend menerapkan skor dan hint dari balasan sukses. HTTP 503 tetap dapat di-Retry tanpa bubble ganda.
- Builder lama menyertakan pesan siswa dari delapan pesan terakhir, tetapi tidak menyertakan urutan balasan tutor. Hanya pertanyaan terakhir yang lolos pemeriksaan boleh dikutip. Karena itu rujukan seperti “Can you explain that?” sering tidak punya referen, atau dialihkan sebelum model dipanggil. Tidak ditemukan duplikasi system prompt di jalur ini.
- Validator lama mewajibkan satu pertanyaan dan melarang semua angka; aturan itu membuang penjelasan, kutipan fakta soal, serta beberapa tujuan soal yang memuat ordinal. Pengalihan dan fallback statis menjelaskan sebagian pengulangan; sebelumnya 3 pengulangan persis masih terlihat pada replay.
- Server inferensi memakai tokenizer Qwen dasar, ChatML tanpa token tambahan, PEFT mode evaluasi, decoding greedy, penalti repetisi 1,1, dan 128 token keluaran. Temperature/top-p/top-k tidak aktif. Belum ada bukti decoding sebagai penyebab; jadikan konfigurasi ini kontrol.

## 6. Revisi tutor dan smoke test 30 skenario

| File | Perubahan |
| --- | --- |
| `backend/app/tutor_prompt.py` | System prompt terpusat; riwayat terbatas, pesan terbaru, peran ChatML, observasi backend, tujuan hint, dan instruksi regenerasi. |
| `backend/app/routes/chat.py` | Jalur model untuk coaching, hint, dan klarifikasi. Validasi penjelasan dengan fakta publik, aritmetika terbatas, dan pengulangan; satu regenerasi dalam anggaran waktu. Template dibedakan untuk batas kebijakan, penilaian, dan pemulihan. HTTP 503 transport tetap dapat di-Retry. |
| `backend/app/assessment.py` | Verifikasi persamaan sederhana dan langkah cookie/Carmen yang dicek terhadap bank. Hasil akhir tetap dinilai oleh `assess`. |
| `backend/sit_tutor_quality.py`, `backend/tests/` | Smoke test 30 skenario / 56 giliran; regresi riwayat, penjelasan, kebocoran, regenerasi, dan alasan matematika. |
| `frontend/`, `tests/browser/`, `PRD_Frontend.md` | Batas tiga soal unik, tanpa perubahan rumus skor; tes browser diselaraskan. |

**Contoh sebelum/sesudah:** pertanyaan terowongan “Which quantity is missing in this problem?” menjadi penjelasan seperti “The total distance includes the stretches after the first three turns. Start by separating the known stretches from the missing one.” Untuk hitungan cookie yang sudah diketahui, tutor bisa memberi “You found how many cookies Matt made. Subtract what Jim ate from that starting amount.” Contoh ini berasal dari balasan live fallback, bukan klaim bahwa model selalu menghasilkan penjelasan tersebut.

Verifikasi offline: 35 tes FastAPI, cek kontrak inferensi, server Colab tiruan, dan self-check smoke test lulus. Chromium 4/4; check dan build frontend lulus. Tidak ada perubahan bobot, adapter, atau konfigurasi decoding; audit notebook mengonfirmasi training memakai `apply_chat_template`, dan server tetap memakai tokenizer Qwen tanpa menambahkan token khusus dua kali.

Varian pertama (riwayat dialog dikutip sebagai satu pesan user): 30 skenario, 56/56 HTTP 200, tidak ada kegagalan kontrak atau kandidat kebocoran angka, tidak ada pengulangan persis/dekat menurut cek leksikal. Namun 21/29 giliran coaching/hint memakai template dan 32 balasan total adalah template pemulihan; target penggunaan model belum tercapai. Review menunjukkan beberapa balasan mengulang tujuan soal dan salah memilih tahap berikutnya. Varian kedua menyusun kembali giliran valid sebagai `user`/`assistant` sesuai pola training; hasil uji dilaporkan terpisah karena ada perbaikan validasi/fallback bersamaan, bukan A/B murni.

Varian ChatML berurutan: **56/56 HTTP 200**, tanpa kegagalan kontrak atau kandidat kebocoran angka. Balasan model naik dari 9 ke 17 (12/29 pada coaching/hint); fallback coaching/hint turun dari 21/29 ke 17/29. Template pemulihan turun dari 32 menjadi 24. Review manual satu penilai: 35/56 (62,5%) memenuhi maksud giliran, 25/44 (56,8%) memenuhi ketepatan *dan* memberi langkah yang berguna pada balasan matematika yang dinilai, satu pengulangan makna, empat pertanyaan yang sudah terjawab, dan tidak ada kebocoran yang terlihat. Cek otomatis tidak mendeteksi pengulangan karena memeriksa keseluruhan teks, sedangkan review menemukan arahan yang diulang di dalam dua balasan berbeda. Jumlah fallback yang benar-benar tidak perlu tidak bisa ditentukan dari sumber balasan saja; kandidat mentah yang ditolak tidak disimpan. Replay SIT kontrak terpisah pada snapshot yang sama: 121 chat, 103 lulus, 18 perlu review, 0 gagal. **Target mutu belum lulus:** model masih belum menjadi sumber mayoritas pada giliran coaching/hint. Koreksi tambahan untuk penalaran tertulis dan penolakan berulang diuji offline setelah snapshot live ini.

Jalankan dari `backend/`: `python sit_tutor_quality.py --output quality.json --review-output quality-review.json`. Simpan file review lokal saja. Jalankan satu suite live dalam satu waktu: Colab hanya melayani satu generasi aktif; dua suite yang berjalan bersamaan dapat menghasilkan `503` dan bukan ukuran mutu tutor.

## 7. Temuan, akar masalah, dan pekerjaan lanjutan

| Prioritas | Temuan dan akar masalah | Perubahan dan syarat penerimaan |
| --- | --- | --- |
| **Selesai, diuji offline** | **Jawaban benar dalam penjelasan gagal.** Baseline parser hanya menerima satu angka eksplisit. | `backend/app/assessment.py` memakai parser ekspresi AST terbatas dan klaim akhir. Regresi cookie, bank-wide, unit salah, dan teks negatif lulus di offline suite. |
| **Selesai, diuji offline** | **Tidak ada feedback salah atau validasi langkah.** Baseline mengirim tebakan salah/antara ke model. | Backend kini mengembalikan `attempt_status`, memberi feedback `Not quite` dan mengenali langkah terverifikasi `p027`/`p028`. Regresi salah dan langkah antara lulus. Perluas langkah tervalidasi untuk soal lain bila kualitas data tiap langkah sudah dicek. |
| **Regresi objek asing lulus; relevansi langkah masih P1** | Baseline membiarkan bimbingan kado lolos di soal lain. Filter dan prompt sekarang mempertahankan konteks soal, tetapi konteks benar belum menjamin saran langkah yang berguna. | Uji A/B prompt pada adapter yang sama. Nilai apakah pertanyaan menanggapi rencana siswa, menghubungkan kuantitas yang tepat, dan menghindari menanyakan ulang fakta yang sudah diketahui. Jangan mengganti semua balasan dengan template untuk meloloskan tes. |
| **P1 — perluasan cakupan** | Hint `p027`/`p028` sudah bertahap; fallback untuk soal lain masih sering generik. Klarifikasi singkat dan dua pengulangan pada replay sudah ditangani. | Tambah hint bertahap dari fakta publik yang sudah diperiksa untuk soal yang sering jatuh ke fallback. Pertahankan `503` untuk kegagalan transport agar Retry tidak menghabiskan hint. |
| **Selesai, diuji HTTP dan browser** | **Baseline belum punya pembahasan penuh atas pilihan siswa.** | **View solution** memakai tiket bertanda tangan setelah percobaan dinilai. Membuka pembahasan tidak mengubah status atau skor. Jika repo akan dipublikasikan tanpa kunci soal, pisahkan bank yang sudah terlacak Git sebelum publikasi. |
| **P2** | **Belum ada bukti retraining solusi terbaik.** Model yang aktif bisa menghasilkan output lancar tetapi tidak relevan untuk soal tertentu; format runtime, guardrail, dan model belum dipisahkan lewat A/B. | Setelah P0, ulangi SIT, A/B dengan prompt yang mengikuti training, lalu bandingkan model dasar dan adapter dengan banyak soal yang tidak dipakai training. Nilai relevansi, langkah yang terverifikasi, pengulangan, kebocoran, fallback, dan latensi sebelum membuka pekerjaan retraining. Pemeriksaan ulang UTF-8 pada kedua berkas bank tidak menemukan karakter pengganti `U+FFFD`; tampilan `p024` sebelumnya merupakan artefak output terminal. |

**Target rilis berikutnya:** semua regresi offline lulus tanpa expected failure; browser menegaskan skor tidak berubah saat solusi dibuka dan retry tidak duplikasi; live tidak melewatkan dua jawaban cookie, tidak memberi konfirmasi benar palsu pada kontrol, dan tidak mengajukan pertanyaan soal lain pada matriks coaching. Laporkan cakupan live yang tidak dapat diulang jika GPU atau tunnel tidak aktif.
