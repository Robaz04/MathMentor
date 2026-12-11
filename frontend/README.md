# MathMentor — Frontend

React + Vite + TypeScript + Tailwind CSS v4 + React Router. Dibangun dari `PRD_Frontend.md`.

## Menjalankan

```bash
cd frontend
npm install
cp .env.example .env      # Windows: copy .env.example .env
npm run dev               # buka http://localhost:5173
```

| Perintah | Fungsi |
| --- | --- |
| `npm run dev` | Server pengembangan (port 5173, wajib port ini karena CORS backend) |
| `npm run typecheck` | Cek tipe TypeScript |
| `npm run build` | Typecheck + build produksi ke `dist/` |
| `npm run preview` | Menjalankan hasil build |

## Variabel env (`.env`)

| Variabel | Default | Arti |
| --- | --- | --- |
| `VITE_API_URL` | `http://localhost:8000` | Alamat backend FastAPI |
| `VITE_USE_MOCK` | `true` | `true` = API palsu (tanpa backend), `false` = backend asli |
| `VITE_ROLE_STYLE` | `backend` | `backend` = kirim role `user`/`assistant` (kode backend sekarang); `prd` = `student`/`tutor` (kontrak PRD) |

Setelah mengubah `.env`, matikan lalu jalankan ulang `npm run dev`.

### Pindah dari mock ke backend asli

1. Jalankan backend: `cd backend && uvicorn app.main:app --reload --port 8000`
2. Di `frontend/.env` ubah `VITE_USE_MOCK=false`
3. Jalankan ulang `npm run dev`. Titik status di header harus hijau ("Tutor connected").

### Parameter URL untuk pengujian

- `?debug=1` — tampilkan `source` dan `flags` di bawah balasan tutor
- `?chaos=1` — (mode mock) 20% request gagal, untuk menguji state error dan Retry

Mode mock memakai 7 soal contoh dengan jawaban: Maya 7, bus 12, garden 43, Leo 43, notebooks 27, apples 96, class 4.

## Struktur folder

```
frontend/
├─ index.html                 entry HTML
├─ vite.config.ts             plugin React + Tailwind, port 5173
├─ .env.example               contoh variabel env
├─ public/favicon.svg
└─ src/
   ├─ main.tsx                titik masuk: font Geist + CSS + <App/>
   ├─ App.tsx                 daftar rute, layout (Header + banner mock), provider
   ├─ styles/
   │  ├─ tokens.css           ★ token warna (PRD 3.1) — ubah warna di sini saja
   │  └─ index.css            hubungan token → kelas Tailwind, skala font, animasi
   ├─ api/
   │  ├─ types.ts             tipe data yang dipakai UI (Problem, ChatResult, ...)
   │  ├─ client.ts            ★ fetch + timeout + NORMALISASI respons backend
   │  └─ mock.ts              API palsu (PRD 6.1)
   ├─ state/
   │  ├─ types.ts             bentuk data sesi di localStorage (PRD 7)
   │  ├─ session.tsx          ★ store sesi + user (Context + useReducer + localStorage)
   │  └─ health.tsx           status server, polling /health tiap 60 detik
   ├─ lib/
   │  ├─ config.ts            ★ angka aturan: 5 soal/sesi, 3 hint, 500 karakter, timeout
   │  ├─ score.ts             rumus skor & label (Got it / Almost there / Needs practice)
   │  ├─ topics.ts            ikon/deskripsi topik, pengelompokan & pemilihan soal
   │  ├─ storage.ts           localStorage aman (prefix mm_)
   │  ├─ avatars.ts, format.ts
   ├─ routes/guards.tsx       penjaga rute (PRD 8)
   ├─ components/
   │  ├─ Header.tsx           logo, status server, How it works, chip nama + Change name
   │  ├─ Button.tsx           varian primary / secondary / ghost / danger
   │  ├─ ui.tsx               Card, Chip, ProgressBar, ErrorBanner, Skeleton, StatCard, ScoreRing, Accordion
   │  ├─ Modal.tsx            Modal + ConfirmModal (Esc, focus trap, fokus kembali)
   │  ├─ Toast.tsx            toast 3 detik
   │  ├─ NicknameForm.tsx     form nama + AvatarPicker
   │  ├─ chat/                ChatBubble (tutor/student/hint/error), TypingIndicator, ChatInput, ChatList
   │  └─ learn/ProblemPanel.tsx  teks soal, progress, hint, skip
   └─ pages/
      ├─ Home.tsx             /        landing + nama
      ├─ Topics.tsx           /topics  pilih topik & level
      ├─ Learn.tsx            /learn   ★ ruang tutor (alur kirim, hint, retry, skip, exit)
      ├─ Summary.tsx          /summary ringkasan sesi
      ├─ About.tsx            /about   panduan, FAQ, status server, reset data
      └─ NotFound.tsx         *        404
```

## Penyesuaian terhadap backend saat ini

Kontrak di PRD_Frontend bagian 6 berbeda dengan kode `backend/app`. Semua perbedaan ditangani di `src/api/client.ts`, sehingga halaman tidak perlu diubah kalau backend nanti disesuaikan dengan PRD:

| Hal | PRD | Backend sekarang | Penanganan di frontend |
| --- | --- | --- | --- |
| `/health` | `model_mode`, `model`, `loaded` | `inference_mode`, `model_name`, `adapter_loaded` | dua-duanya dibaca |
| `/problems` | array, ada `topic`, `opener` | `{problems, count}`, tanpa `topic`/`opener` | dua bentuk diterima; `topic` dicocokkan dari `topic_name`; opener default |
| filter topik | `?topic=` | tidak ada | semua soal diambil, difilter di frontend |
| role chat | `student`/`tutor` | `user`/`assistant` | `VITE_ROLE_STYLE` |
| `progress` | angka 0–1 | `"in_progress"`/`"correct"` | angka dipakai bila ada; `"correct"` → 1 |
| `/topics` | opsional | tidak ada | diturunkan dari `/problems` |

Catatan untuk tim backend: `hint_requested` belum dipakai di prompt, dan `/chat` mengembalikan 503 saat model gagal dimuat (belum memakai template fallback).

## Keputusan yang masih terbuka (PRD 15)

- **Jumlah soal per sesi**: 5 (PRD_Frontend). PRD.md menyebut 3 → ubah `PROBLEMS_PER_SESSION` di `src/lib/config.ts`.
- **Rumus skor & label**: versi PRD_Frontend. Versi PRD.md → ubah `src/lib/score.ts`.
- **Font**: Geist (via `@fontsource-variable/geist`).
