# MathMentor — PRD Frontend

Draf v0.1 · 11 Desember 2026 · untuk tim frontend

> Catatan integrasi: browser hanya memanggil FastAPI lokal. FastAPI memanggil inferensi Colab via tunnel; lihat [setup repo](README.md#jalankan). `GET /problems` mengembalikan `{ problems, count }`, tidak ada `/topics`, dan health juga melaporkan `adapter_loaded`. Profil dan sesi disimpan di browser, tetapi teks soal dan beberapa pesan siswa yang lolos filter dikirim ke Colab.

## 1. Ringkasan

MathMentor adalah tutor matematika berbasis AI untuk siswa SMP. Siswa mengerjakan soal cerita lewat chat. Tutor membimbing lewat pertanyaan dan hint bertahap. Setelah jawaban dinilai benar atau salah, siswa dapat memilih **View solution** untuk membuka pembahasan. Dokumen ini menjelaskan apa yang harus dibangun tim frontend, bagaimana frontend berbicara dengan backend, dan bagaimana tampilannya.

**Tujuan frontend**

1. Aplikasi web responsif (mobile-first) yang nyaman di HP dan laptop.
2. Alur lengkap: isi nama → pilih topik → belajar bersama tutor → lihat ringkasan.
3. Frontend tipis: model AI, pengaman, dan deteksi jawaban ada di backend. Frontend menyimpan state sesi di browser dan menghitung skor.

**Di luar scope:** login/akun sungguhan, database server, deployment publik, multi-bahasa, tema terang.

## 2. Keputusan teknis

| Area | Keputusan | Catatan |
| --- | --- | --- |
| Framework | React + Vite + TypeScript (disarankan) | Tidak perlu SSR, jadi Next.js tidak wajib (lihat Open Questions) |
| Styling | Tailwind CSS | Warna lewat CSS variables (bagian 3) |
| Routing | React Router | Rute di bagian 8 |
| State | Context atau Zustand + localStorage | Skema di bagian 7 |
| Font | Geist (variable) | Asumsi dari 'font Next'; fallback system-ui |
| Tema | Gelap kebiruan saja | Tanpa toggle terang/gelap |
| Bahasa UI | Inggris | Konsisten dengan bahasa tutor |
| API | REST JSON ke backend lokal | `VITE_API_URL`, default `http://localhost:8000` |
| Browser | Chrome, Edge, Firefox, Safari iOS terbaru |  |

## 3. Design system

### 3.1 Palet (gelap kebiruan)

| Token | Hex | Pemakaian |
| --- | --- | --- |
| bg-base | #0B1220 | Latar halaman |
| bg-surface | #111A2E | Kartu, panel, header |
| bg-elevated | #172238 | Modal, bubble tutor, input |
| border | #24324D | Garis pemisah dan tepi kartu |
| text | #E6EDF7 | Teks utama |
| text-2 | #9FB0CC | Teks pendukung |
| text-muted | #6B7C99 | Placeholder, label kecil (bukan untuk teks penting) |
| primary | #4F8CFF | Tombol utama, link, fokus |
| primary-hover / pressed | #6AA0FF / #3A74E6 | State tombol |
| on-primary | #0B1220 | Teks di atas tombol primary |
| accent | #38D0F0 | Progress bar, ikon hint |
| bubble-student | #1E3A6E | Bubble siswa (teks `text`) |
| success / warning / danger | #3DDC97 / #FFB547 / #FF6B6B | Status |

```css
:root{
  --bg-base:#0B1220; --bg-surface:#111A2E; --bg-elevated:#172238; --border:#24324D;
  --text:#E6EDF7; --text-2:#9FB0CC; --text-muted:#6B7C99;
  --primary:#4F8CFF; --primary-hover:#6AA0FF; --primary-pressed:#3A74E6; --on-primary:#0B1220;
  --accent:#38D0F0; --bubble-student:#1E3A6E;
  --success:#3DDC97; --warning:#FFB547; --danger:#FF6B6B;
  color-scheme: dark;
}
```

Warna adalah usulan awal. Desainer boleh menyesuaikan nilainya selama semua komponen memakai token, dan kontras teks tetap memenuhi WCAG AA (minimal 4,5:1).

### 3.2 Tipografi

- Font: **Geist** (variable) dari Fontsource atau paket resmi; fallback `ui-sans-serif, system-ui, sans-serif`. Geist Mono boleh dipakai untuk angka di soal.
- Skala: H1 28/36, H2 22/30, H3 18/26, body 16/24, small 14/20. Teks chat 16. Tidak ada teks di bawah 14px.

### 3.3 Bentuk dan gerak

- Radius: 12 (kartu, input), 16 (modal), penuh (chip). Border 1px `border`. Bayangan hanya untuk modal.
- Tap target minimal 44×44px. Transisi 150–200ms. Hormati `prefers-reduced-motion`.
- Ring fokus 2px `primary-hover` dengan offset 2px pada semua elemen interaktif.

### 3.4 Nada bahasa

Ramah, singkat, tidak kekanak-kanakan, memakai 'you'. Contoh: tombol 'Get a hint', bukan 'Request assistance'.

## 4. Struktur proyek (saran)

```
frontend/
  src/
    api/        client.ts, types.ts, mock.ts
    state/      session.ts (store + localStorage)
    lib/        score.ts, storage.ts, format.ts
    components/ Header, StatusDot, ChatBubble, ChatInput, ProblemCard, ...
    pages/      Home, Topics, Learn, Summary, About, NotFound
    styles/     tokens.css, index.css
  .env.example  VITE_API_URL, VITE_USE_MOCK
```

## 5. Memahami alur backend

Tim frontend perlu paham hal berikut sebelum membangun halaman.

1. **Backend stateless.** Setiap `POST /chat` membawa seluruh riwayat percakapan. Frontend yang menyimpan riwayat.
2. **Backend menilai jawaban.** Frontend memakai `is_correct` untuk skor. Pembahasan bank soal hanya diambil saat siswa memilih **View solution**, dengan `solution_ticket` dari percobaan yang sudah dinilai.
3. **Satu giliran chat di backend:** backend memeriksa input, menangani penilaian jawaban dan klarifikasi yang bisa diputuskan langsung, lalu memanggil model sekali bila perlu. Pengaman mengganti keluaran model yang ditolak dengan template.
4. **`source`** bernilai `model` atau `template`. UI tidak perlu membedakan keduanya. Nilai ini dan `flags` hanya untuk debugging (tampilkan bila URL memuat `?debug=1`).
5. **Hint:** tombol hint mengirim `hint_requested: true`. Backend menyisipkan permintaan hint ke model dan menaikkan `hints_used` (maksimal 3). **Jangan menambahkan permintaan hint ke riwayat chat** dan jangan menampilkannya sebagai bubble siswa.
6. **`progress`** (0–1) adalah estimasi kasar dari langkah siswa. Bisa tidak naik, dan baru 1.0 saat jawaban benar. Tampilkan sebagai bar tanpa angka persen.
7. **Model lambat** (beberapa detik per balasan, kadang lebih). UI wajib punya indikator menunggu dan penanganan timeout.
8. **Tutor adalah AI dan bisa salah.** Tampilkan catatan ini di `/about` dan kecil di `/learn`.

## 6. Kontrak API

Base URL dari `VITE_API_URL`. Semua respons JSON. Backend mengaktifkan CORS untuk `http://localhost:5173`.

| Endpoint | Fungsi | Wajib? |
| --- | --- | --- |
| `GET /health` | Status server dan model | Ya |
| `GET /problems?topic=&difficulty=` | Daftar soal publik (tanpa jawaban) | Ya |
| `GET /problems/{id}` | Detail satu soal | Ya |
| `POST /chat` | Satu giliran percakapan; `attempt_status` dan tiket setelah dinilai | Ya |
| `POST /problems/{id}/solution` | Pembahasan `{answer, steps}` dengan `{ticket}` | Ya |
| `GET /topics` | Topik dengan jumlah soal per level | Opsional |

Bila `/topics` tidak ada, frontend menurunkan topik dan jumlah soal dari `GET /problems` (kelompokkan menurut `topic` dan `difficulty`). Frontend harus mengabaikan field tambahan yang tidak dikenal.

**GET /health**

```json
{ "status": "ok", "model_mode": "hf", "model": "Qwen2.5-Math-1.5B + epoch1_keep", "loaded": true, "error": null, "problems": 45 }
```

**GET /problems** dan **GET /problems/{id}** (item soal; `opener` adalah pesan pembuka tutor)

```json
{ "id": "p003", "topic": "money", "topic_name": "Money & Shopping", "difficulty": "Medium",
  "n_steps": 3, "problem": "Leo earns $9 per hour. ...", "opener": "Hi! Read the problem carefully, then tell me how you would start solving it." }
```

Nilai `difficulty`: `Easy`, `Medium`, `Hard`. `topic` adalah id snake\_case; tampilkan `topic_name`.

**POST /chat**

```json
{ "problem_id": "p003",
  "messages": [ { "role": "tutor", "content": "Hi! Read the problem..." }, { "role": "student", "content": "I multiplied 9 and 4" } ],
  "hints_used": 0, "hint_requested": false }
```

Respons:

```json
{ "reply": "Good start. What does the problem say about Sunday?", "is_correct": false,
  "progress": 0.3, "hints_used": 0, "source": "model", "flags": [],
  "attempt_status": "none", "solution_ticket": null }
```

- `role` hanya `tutor` atau `student`. `hints_used` 0–3. Panjang pesan siswa: batasi 500 karakter di UI.
- **Sumber kebenaran** untuk `hints_used` adalah respons backend.
- Riwayat yang dikirim berisi pesan pembuka tutor lalu semua giliran, **tanpa** permintaan hint.

**Error**

| Status | Arti | Perilaku UI |
| --- | --- | --- |
| 404 | Soal tidak ditemukan | Kembali ke `/topics` dengan toast |
| 422 | Format request salah | Bug frontend: log ke konsol dan tampilkan error umum |
| 503 | Model belum dimuat | Banner 'The tutor is not ready yet' dengan tombol Retry |
| Jaringan/timeout | Server mati atau lambat | Bubble error dengan Retry |

### 6.1 Mode mock (agar frontend tidak menunggu backend)

Dengan `VITE_USE_MOCK=true`, `api/client.ts` memakai `api/mock.ts` yang meniru kontrak di atas:

- `/health` selalu terhubung; `/problems` memakai 5–7 soal contoh.
- `/chat`: jeda 0,8–1,5 detik; balasan tutor bergilir dari beberapa kalimat Socratic; bila pesan siswa memuat angka jawaban soal (disimpan hanya di file mock) maka `is_correct: true`; bila `hint_requested`, balas hint dan tambah `hints_used`.
- Mode chaos opsional (`?chaos=1`): 20% request gagal, untuk menguji state error.

## 7. State, penyimpanan lokal, dan skor

Prefix kunci localStorage: `mm_`. Semua data hanya di perangkat.

```json
{ "mm_user": { "name": "Rina", "avatar": "fox" },
  "mm_session": {
    "id": "uuid", "topic": "money", "topicName": "Money & Shopping", "difficulty": "Medium",
    "startedAt": "ISO-8601", "currentIndex": 0,
    "problems": [ { "id": "p003", "status": "active", "hintsUsed": 0, "progress": 0.3,
                    "studentMessages": 2, "messages": [ { "role": "tutor", "content": "...", "ts": "ISO" } ],
                    "score": null, "startedAt": "ISO", "finishedAt": null } ] } }
```

`status`: `pending`, `active`, `solved`, `skipped`.

**Pembuatan sesi:** saat 'Start Learning', acak soal unik yang cocok dengan topik dan level, lalu ambil maksimal 3. Jika hanya tersedia 1–2 soal, gunakan semua soal yang tersedia.

**Skor per soal:** `solved` → `max(0, 100 − 15 × hintsUsed − 5 × max(0, studentMessages − 3))`; `skipped` → 0.

**Skor sesi:** rata-rata skor semua soal pada sesi (soal yang belum dikerjakan tidak dihitung).

**Label pemahaman:** ≥ 80 'Got it'; 50–79 'Almost there'; < 50 'Needs practice', masing-masing dengan satu kalimat saran.

**Pemulihan:** refresh halaman tidak boleh menghilangkan sesi yang valid. Sesi aktif dipulihkan dari `mm_session`; sesi lama dengan lebih dari 3 soal tidak dimuat.

## 8. Peta halaman dan penjaga rute

| Rute | Halaman | Syarat masuk | Jika tidak terpenuhi |
| --- | --- | --- | --- |
| `/` | Landing + nama | — | — |
| `/topics` | Pilih topik dan level | Ada `mm_user` | Redirect ke `/` |
| `/learn` | Ruang tutor | Ada sesi aktif | Redirect ke `/topics` |
| `/summary` | Ringkasan sesi | Ada sesi dengan minimal satu hasil | Redirect ke `/topics` |
| `/about` | Tentang dan panduan | — | — |
| `*` | 404 | — | — |

Alur: `/` → `/topics` → `/learn` (berulang per soal) → `/summary` → 'Practice again' ke `/learn`, atau 'Choose new topic' ke `/topics`. `/about` bisa dibuka dari header kapan saja.

## 9. Spesifikasi halaman

### 9.1 Header (semua halaman)

Logo 'MathMentor' (ke `/`), chip nama dengan menu 'Change name', link 'How it works' (ke `/about`), dan titik status server (hijau terhubung, merah gagal) dari `GET /health`. Cek status saat aplikasi dibuka, lalu tiap 60 detik selama tab terlihat.

### 9.2 Landing + nama (`/`)

- Judul dan tagline, misalnya 'Your math coach that helps you think, not just gives answers'.
- Tiga kartu 'How it works': 1. Pick a topic, 2. Chat with your tutor, 3. See your progress.
- Form: kolom 'What should we call you?' (1–20 karakter, spasi di ujung dipangkas), pemilih avatar (6 pilihan ikon/emoji), tombol utama **Start**.
- Pengguna kembali: sapaan 'Welcome back, Rina!', tombol **Continue** (ke sesi aktif bila ada, kalau tidak ke `/topics`), dan link 'Not you? Change name'.
- Catatan kecil: 'Your name stays on this device.' Jangan meminta data pribadi lain (tanpa email, nama belakang, atau sekolah).
- Banner bila `/health` gagal: 'The tutor is offline. Start the server and try again.'

**Acceptance criteria:** nama kosong atau hanya spasi ditolak dengan pesan jelas; nama tetap ada setelah refresh; nyaman di lebar 360px.

### 9.3 Pilih topik (`/topics`)

- Sapaan 'Hi, Rina! What do you want to practice?'
- Kartu topik (1 kolom di HP, 2–3 di desktop): ikon, `topic_name`, deskripsi singkat, jumlah soal. Topik tanpa soal tampil nonaktif dengan label 'Coming soon'.
- Pemilih level (segmented control): Easy / Medium / Hard, dengan teks bantu ('1–3 steps', '4–5 steps', '6+ steps') dan jumlah soal tersedia untuk topik terpilih.
- Ringkasan pilihan ('Money · Medium · 3 problems').
- Tombol **Start Learning** (nonaktif sampai topik dan level valid dipilih) dan **Back**.

**Acceptance criteria:** hanya kombinasi yang punya soal yang bisa dipilih; pilihan membuat sesi baru dan membuka `/learn`; skeleton loading saat data diambil; pesan jelas bila server mati.

### 9.4 Ruang tutor (`/learn`) — halaman inti

**Tata letak.** Desktop (≥ 1024px): dua kolom, panel soal kiri (sekitar 40%, sticky) dan chat kanan. HP/tablet: bertumpuk; panel soal di atas dan bisa dilipat ('Hide/Show problem'); chat mengisi sisa layar; bar input menempel di bawah dengan padding safe-area.

**Bar atas:** tombol **Exit** (buka modal konfirmasi), penanda 'Problem 2 of 3' dengan titik-titik, chip level.

**Panel soal:** teks soal, bar **Progress** (accent, tanpa angka), tombol **Get a hint** dengan penghitung 'Hints left: 3', dan tombol teks **Skip problem** (modal konfirmasi, skor 0).

**Area chat:**

- Bubble tutor (kiri, avatar tutor) dan siswa (kanan). Bubble hint memakai gaya tutor dengan lencana 'Hint 1/3' dan ikon bola lampu.
- Pesan pertama selalu `opener` dari data soal, ditambahkan di sisi klien (bukan dari `/chat`).
- Indikator 'Tutor is thinking…'; setelah 8 detik berubah menjadi 'This is taking a bit longer…'. Timeout 60 detik.
- Bubble error dengan tombol **Retry** (mengirim ulang request yang sama).
- Auto-scroll ke pesan terbaru, kecuali pengguna sedang menggulir ke atas (tampilkan chip 'Jump to latest').

**Bar input:** textarea yang tumbuh sampai 4 baris; Enter kirim, Shift+Enter baris baru; penghitung karakter muncul mulai 400 dari maksimum 500; tombol **Send** nonaktif saat kosong atau menunggu. Chip pengisi cepat (hanya mengisi teks): 'I think the answer is…', 'Can you explain that?', 'I'm not sure how to start'.

**Alur kirim:** tambahkan bubble siswa secara optimistis → `POST /chat` dengan riwayat lengkap → tampilkan balasan, perbarui `progress` dan `hints_used` dari respons → bila `is_correct` true, tandai soal `solved`, hitung skor, tampilkan **banner sukses**.

**Banner sukses:** 'Nice work!' dengan skor soal, hint terpakai, dan tombol **Next problem** (atau **See summary** di soal terakhir). Input dinonaktifkan setelah soal selesai.

**Alur hint:** klik **Get a hint** → `POST /chat` dengan `hint_requested: true` → tambahkan balasan sebagai bubble hint → `hints_used` dari respons. Bila 0 tersisa, tombol nonaktif dengan teks 'No hints left. Keep trying or skip.'

**Acceptance criteria:**

- Refresh di tengah soal memulihkan seluruh percakapan, hint, dan progress.
- Tidak bisa mengirim dobel saat menunggu respons.
- Riwayat yang dikirim tidak pernah memuat permintaan hint.
- **View solution** tersedia setelah percobaan dinilai benar atau salah. Membuka pembahasan tidak mengubah status soal atau skor.
- Seluruh alur bisa dijalankan dengan keyboard saja.

### 9.5 Ringkasan sesi (`/summary`)

- Judul 'Session complete!' dengan nama pengguna (atau 'Session so far' bila keluar sebelum selesai).
- **ScoreRing** besar (skor sesi), lencana pemahaman, dan satu kalimat saran.
- Kartu statistik: soal selesai (X/Y), total hint, soal dilewati, total waktu.
- Daftar per soal (akordeon): judul, skor, hint, status. Isi akordeon: teks soal dan transkrip chat (tertutup secara default).
- Tombol **Practice again** (topik dan level sama, soal diacak ulang), **Choose new topic**, dan **Finish** (hapus sesi, kembali ke `/`).

**Acceptance criteria:** angka konsisten dengan data sesi; tampil benar untuk sesi parsial; tidak crash bila belum ada soal selesai.

### 9.6 Tentang dan panduan (`/about`)

- Cara pakai dalam 3–4 langkah dan tips ('Write your steps, not just the answer').
- Penjelasan skor dan tiga tingkat hint dalam bahasa sederhana.
- FAQ, terutama 'Why doesn't the tutor just give me the answer?'
- **Panel status server:** 'Connected' (`loaded: true`, tampilkan nama model), 'Server is up but the model is not loaded' (tampilkan `error` dalam bentuk ringkas), atau 'Not connected'; tombol **Check again**.
- Catatan: 'The tutor is an AI and can make mistakes. If something looks wrong, ask your teacher.'
- Tombol **Reset my name & progress** (modal konfirmasi; hapus semua kunci `mm_`).

### 9.7 Lainnya

- **404:** pesan ramah dan tombol 'Go home'.
- **Modal:** keluar sesi, lewati soal, ganti nama, reset data. Esc menutup, fokus terkunci di dalam modal, fokus kembali ke pemicu.
- **Toast:** konfirmasi singkat ('Name saved'), hilang otomatis setelah 3 detik.

## 10. Komponen bersama

Header, StatusDot, NicknameForm, AvatarPicker, TopicCard, LevelSelector, ProblemCard, ProgressBar, HintButton, ChatBubble (varian tutor, student, hint, error), TypingIndicator, ChatInput, QuickChips, ScoreRing, StatCard, Accordion, ConfirmModal, Toast, ErrorBanner, Skeleton, Button (primary, secondary, ghost, danger), Chip.

Setiap komponen memakai token dari bagian 3 dan menyediakan state: default, hover, fokus, aktif, nonaktif, dan loading bila relevan.

## 11. Loading, error, dan edge case

| Situasi | Perilaku |
| --- | --- |
| Server mati saat membuka aplikasi | Banner di landing; tombol Start tetap bisa dipakai tetapi `/topics` menampilkan error dengan Retry |
| Daftar soal kosong | Pesan 'No problems yet' pada `/topics` |
| Balasan lambat | Indikator menunggu, lalu teks 'taking a bit longer', timeout 60 detik dengan Retry |
| Siswa mengirim pesan di luar topik atau meminta jawaban | Balasan template dari backend; tampilkan seperti bubble tutor biasa |
| Respons `/chat` 503 | Banner 'The tutor is not ready yet' dengan Retry |
| localStorage rusak atau versi lama | Abaikan data, mulai dari awal tanpa crash |
| Pengguna menekan Back di tengah sesi | Tetap di sesi; tombol Exit adalah jalur keluar resmi |
| Dua tab terbuka | Sesi terakhir yang menulis yang dipakai; tidak perlu sinkronisasi |

## 12. Responsif, aksesibilitas, performa

- Breakpoint: HP ≤ 640px, tablet 641–1023px, desktop ≥ 1024px. Uji minimal di lebar 360, 768, dan 1280.
- Daftar chat memakai `role="log"` dan `aria-live="polite"`. Semua tombol ikon punya label aksesibel. Status tidak hanya dibedakan lewat warna.
- Seluruh alur dapat dioperasikan lewat keyboard. Ring fokus selalu terlihat.
- Kontras teks memenuhi WCAG AA. Hormati `prefers-reduced-motion`.
- Bundle ringan: tanpa pustaka UI besar; font dimuat dengan `font-display: swap`.

## 13. Rencana kerja (tiket)

Tiket F0 dikerjakan lebih dulu. Setelah itu halaman bisa dikerjakan paralel karena semua memakai mock API.

| ID | Tiket | Bergantung pada |
| --- | --- | --- |
| F0.1 | Setup Vite + React + TS + Tailwind + Router, `.env.example` | — |
| F0.2 | Token warna, font Geist, komponen dasar (Button, Chip, Card, Modal, Toast) | F0.1 |
| F0.3 | API client bertipe, tipe kontrak, mode mock (6.1) | F0.1 |
| F0.4 | Store sesi + localStorage, fungsi skor dan label, penjaga rute | F0.1 |
| F1.1 | Header + StatusDot + menu ganti nama | F0.2, F0.3 |
| F1.2 | Halaman Landing + NicknameForm + AvatarPicker | F0.2, F0.4 |
| F1.3 | Halaman Topics (kartu, level, pembuatan sesi) | F0.3, F0.4 |
| F2.1 | Kerangka Learn: layout dua kolom/bertumpuk, panel soal, bar atas | F0.2 |
| F2.2 | Chat: bubble, indikator, input, auto-scroll, alur kirim | F2.1, F0.3 |
| F2.3 | Hint, progress, banner sukses, lewati soal, navigasi antar soal | F2.2, F0.4 |
| F2.4 | Error, timeout, Retry, pemulihan setelah refresh | F2.2 |
| F3.1 | Halaman Summary (ScoreRing, statistik, akordeon) | F0.4 |
| F3.2 | Halaman About + panel status + reset data | F0.3 |
| F3.3 | 404, modal konfirmasi, toast | F0.2 |
| F4.1 | QA responsif (360/768/1280) dan aksesibilitas keyboard | semua halaman |
| F4.2 | Integrasi dengan backend sungguhan dan perbaikan bug kontrak | semua halaman |

## 14. Definition of Done

- Semua halaman di bagian 9 berfungsi dengan mock maupun backend sungguhan.
- Satu sesi lengkap (maksimal 3 soal) bisa diselesaikan di HP dan laptop tanpa error di konsol.
- Jawaban dan langkah solusi tidak dikirim lewat katalog atau chat. Pembahasan muncul hanya setelah siswa membuka **View solution** seusai percobaan yang dinilai.
- Refresh di setiap halaman memulihkan state dengan benar.
- Seluruh state loading dan error di bagian 11 teruji.
- Token desain dipakai konsisten, kontras memenuhi AA, alur dapat dioperasikan dengan keyboard.
- README frontend: cara menjalankan, variabel env, dan cara berpindah antara mock dan backend.

## 15. Open Questions

1. **Font:** 'font Next' diasumsikan Geist (font bawaan Next.js). Konfirmasi atau sebutkan font lain.
2. **Framework:** React + Vite (rencana awal). Apakah tim ingin Next.js? Fitur aplikasi ini tidak membutuhkannya.
3. **Bahasa UI:** Inggris (asumsi). Ganti ke Indonesia bila diperlukan; tutor tetap berbahasa Inggris.
4. **Avatar:** apakah pemilih avatar dipakai, atau cukup nama?
5. **Transkrip chat di ringkasan:** tampil (default) atau hanya teks soal?
6. **Endpoint `/topics`:** apakah backend menyediakannya, atau frontend menurunkan dari `/problems`?
7. **Penyesuaian kontrak:** kontrak di bagian 6 harus dicocokkan dengan backend yang dipakai sebelum F4.2.
