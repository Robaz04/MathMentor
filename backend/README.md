# MathMentor API lokal

FastAPI menyajikan soal, memproses chat, dan memanggil inferensi Colab. Laptop tidak perlu CUDA, checkpoint, atau PyTorch. Lihat [setup lengkap](../README.md#jalankan) dan [panduan Colab](../colab/README.md).

Dari `backend/`, pasang `python -m pip install -r requirements.txt`, salin `.env.example` menjadi `.env`, lalu jalankan `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Gunakan virtual environment Python 3.11+.

| Env | Arti |
| --- | --- |
| `INFERENCE_URL` | Origin HTTPS Cloudflare tanpa `/generate`. HTTP hanya di loopback untuk uji lokal. |
| `INFERENCE_TOKEN` | Token yang sama dengan Colab. Tidak dikirim ke browser. |
| `INFERENCE_TIMEOUT_SECONDS` | Default 45 detik, maksimum 55 agar di bawah batas UI 60 detik. |
| `CORS_ORIGINS` | Array JSON origin frontend yang diizinkan; default localhost dan 127.0.0.1 port 5173. |
| `PROBLEM_BANK_PATH` | Default `../data/problem_bank/problem_bank.json`, relatif ke folder `backend/`, atau gunakan path absolut. |

Ubah `INFERENCE_URL` dan restart FastAPI setelah tunnel dibuat ulang. Ganti token bila bocor. Jangan commit `.env`.

## Kontrak browser

Swagger lokal: `http://localhost:8000/docs`.

- `GET /health`: status proses, jumlah soal, `loaded`, `adapter_loaded`, `model_mode` dan diagnostik ringkas. API dan bank soal tetap bisa hidup saat Colab mati.
- `GET /problems?topic=&difficulty=`: `{problems, count}`. `GET /problems/{id}`: satu soal. Keduanya hanya mengembalikan field publik.
- `POST /chat`: `{problem_id, messages: [{role, content}], hints_used, hint_requested}`. Role `student` atau `tutor`. Respons berisi `reply`, `is_correct`, `progress`, `hints_used`, `source`, `flags`, `attempt_status`, dan `solution_ticket` (hanya untuk jawaban yang dinilai benar atau salah). Permintaan hint bukan pesan siswa. Bila inferensi dibutuhkan tetapi tidak tersedia, respons `503`. Jika keluaran model gagal validasi, backend mencoba maksimal satu regenerasi sebelum mengirim fallback yang ditandai `source: template` dan `unsafe_model_reply`; `regenerated` menandai regenerasi yang berhasil.
- `POST /problems/{id}/solution` dengan `{ticket}` mengembalikan `{answer, steps}` dari bank soal, terpisah dari skor. Tiket hanya berlaku untuk soal terkait, kedaluwarsa setelah delapan jam atau saat proses FastAPI dimulai ulang. Gunakan satu worker untuk setup lokal ini.

Smoke test dari terminal PowerShell terpisah saat FastAPI sudah jalan:

```powershell
Invoke-RestMethod http://localhost:8000/health
$p = (Invoke-RestMethod http://localhost:8000/problems).problems[0]
$body = @{
  problem_id = $p.id
  messages = @(
    @{role = 'tutor'; content = $p.opener},
    @{role = 'student'; content = 'I will list the quantities first.'}
  )
  hints_used = 0
  hint_requested = $false
} | ConvertTo-Json -Depth 5
Invoke-RestMethod http://localhost:8000/chat -Method Post -ContentType 'application/json' -Body $body
```

Cek `loaded: true`, `adapter_loaded: true`, dan balasan chat. `source: template` bisa sah; untuk menguji jalur model, cari giliran dengan `source: model` atau jalankan smoke test Colab.

Dari `backend/`, jalankan `python -m unittest discover -s tests` untuk cek kontrak chat dan `python inference_check.py` untuk cek HTTP, autentikasi, dan batas URL memakai server tiruan di loopback.
