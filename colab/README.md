# Demo inferensi GPU

**Baca [aturan aktivitas Colab](https://research.google.com/colaboratory/faq.html#disallowed-activities) terlebih dahulu.** Jalankan API dan tunnel hanya pada runtime yang mengizinkan alur ini. Semua runtime terkelola Colab membatasi layanan web yang tidak terkait komputasi interaktif dan koneksi ke proksi jarak jauh. Runtime gratis, termasuk akun berbayar tanpa saldo compute unit positif, juga melarang penggunaan yang melewati UI notebook untuk berinteraksi terutama lewat UI web. Jangan gunakan runtime gratis untuk alur gateway ini. Langganan tidak menghapus aturan yang berlaku untuk semua runtime terkelola. Jika izin tidak jelas atau runtime memblokir/menghentikan demo, jangan cari cara untuk melewati pembatasan. Gunakan VM GPU terkelola yang mengizinkan alur ini atau [runtime GPU lokal](https://research.google.com/colaboratory/local-runtimes.html) yang Anda kendalikan.

Quick Tunnel memberi URL HTTPS publik untuk uji singkat, bukan produksi. Kedua endpoint, termasuk `/health`, membutuhkan token. Pakai soal matematika sintetis saja. Jangan kirim data pribadi, data siswa, atau soal rahasia. Jangan simpan token di kode, sel atau keluaran notebook, Git, maupun env frontend.

## 1. Siapkan file dan token

1. Ekstrak `Finetune-process/models.zip` di komputer Anda. Di dalam ZIP, lokasi adapter adalah `models/qlora_main_en_v1/epoch1_keep/`. Jika repo sudah berisi hasil ekstraksi, ambil langsung dari `Finetune-process/models/qlora_main_en_v1/epoch1_keep/`. Gunakan hanya `adapter_config.json` dan `adapter_model.safetensors`, tanpa data latih, optimizer, atau file model penuh.
2. Di Google Drive, buat folder `My Drive/MathMentor/inference/adapter/` lalu unggah kedua file adapter ke sana. Unggah `colab/inference_server.py` ke `My Drive/MathMentor/inference/`, di samping folder `adapter/`. Biarkan folder tetap privat. Notebook tidak perlu clone repo, kredensial Git, atau token Hugging Face. Saat pertama dijalankan, server mengunduh base model publik `Qwen/Qwen2.5-Math-1.5B`.
3. Buat token di komputer Anda dengan `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Simpan nilainya di password manager atau penyimpanan privat. Di Colab, buka **Secrets** (ikon kunci), tambahkan `INFERENCE_TOKEN`, tempel nilainya, lalu aktifkan **Notebook access**. Alternatif: masukkan token yang sama lewat prompt tersembunyi `getpass` pada bagian 3.
4. Buka notebook kosong di runtime yang diizinkan. Pilih **Runtime → Change runtime type → GPU** bila menu tersebut tersedia. Gunakan GPU CUDA, Python 3.11+, dan PyTorch 2.6+ dengan dukungan CUDA. Untuk VM GPU atau runtime lokal tanpa Drive mount, salin `inference_server.py` dan dua file adapter ke mesin tersebut dengan struktur folder yang sama.

## 2. Instal dependensi dan akses file

Unggah [MathMentor_Inference.ipynb](MathMentor_Inference.ipynb) lewat **File → Upload notebook**, atau tempel blok Python berikut ke notebook kosong. Jalankan sel setup dan tes secara berurutan; jalankan sel stop hanya setelah demo. Pertahankan instalasi PyTorch dengan CUDA, bukan wheel CPU. NF4 dan double quantization mengikuti resep training/evaluasi; T4 memakai FP16, GPU dengan BF16 native memakai BF16. Checkpoint ini disimpan dengan PEFT `0.22.0`.

```python
import subprocess
import sys

subprocess.run([
    sys.executable, "-m", "pip", "install",
    "peft==0.22.0", "transformers==5.27.0", "accelerate==1.16.0",
    "bitsandbytes==0.50.2", "starlette==1.0.0", "uvicorn==0.42.0", "requests",
], check=True)
```

```python
from pathlib import Path
from google.colab import drive

drive.mount("/content/drive")
root = Path("/content/drive/MyDrive/MathMentor/inference")
assert (root / "inference_server.py").is_file()
assert (root / "adapter/adapter_config.json").is_file()
assert (root / "adapter/adapter_model.safetensors").is_file()

# Gunakan salinan runtime untuk menghindari baca bobot berulang dari Drive.
import shutil
staged = Path("/content/mathmentor-inference")
staged.mkdir(exist_ok=True)
shutil.copy2(root / "inference_server.py", staged / "inference_server.py")
shutil.copytree(root / "adapter", staged / "adapter", dirs_exist_ok=True)
root = staged
```

Jika file ada di disk mesin GPU, ganti sel Drive dengan `from pathlib import Path` dan `root = Path("/absolute/path/to/inference")`. Jalankan hanya salinan `inference_server.py` yang Anda percayai. Notebook tidak memuat kode proyek lain.

## 3. Jalankan server dan uji di localhost

Jika memakai input tersembunyi alih-alih Secrets, ganti kedua baris `userdata` dengan `token = getpass("INFERENCE_TOKEN: ")`. Jika server sudah berjalan, hentikan dulu sesuai bagian 6. Tunggu unduhan model dan pemuatan adapter selesai sebelum membuka tunnel.

```python
import os
import time
from getpass import getpass

import requests
from google.colab import userdata
token = userdata.get("INFERENCE_TOKEN")

assert token and len(token) >= 32, "Missing or short INFERENCE_TOKEN"
server = subprocess.Popen(
    [sys.executable, str(root / "inference_server.py")],
    env={**os.environ, "INFERENCE_TOKEN": token, "INFERENCE_ADAPTER_DIR": str(root / "adapter")},
)
origin = "http://127.0.0.1:8001"
auth = {"Authorization": f"Bearer {token}"}
for _ in range(300):
    if server.poll() is not None:
        raise RuntimeError("Server exited; check GPU, dependencies, token, and port 8001")
    try:
        health_response = requests.get(f"{origin}/health", headers=auth, timeout=2)
        break
    except requests.ConnectionError:
        time.sleep(2)
else:
    raise RuntimeError("Model startup timed out; stop server before retrying")
health_response.raise_for_status()
health = health_response.json()
assert health["loaded"] and health["adapter_loaded"], health
assert health["model_mode"] == "fine-tuned" and health["error"] is None, health
assert requests.get(f"{origin}/health", timeout=5).status_code == 401
print(health)

prompt = (
    "<|im_start|>system\nGive one short math hint without the answer.<|im_end|>\n"
    "<|im_start|>user\nHow do I add 3 and 4?<|im_end|>\n"
    "<|im_start|>assistant\n"
)
reply = requests.post(f"{origin}/generate", headers=auth, json={"prompt": prompt}, timeout=45)
reply.raise_for_status()
assert isinstance(reply.json()["text"], str) and reply.json()["text"].strip()
print(reply.json()["text"])
```

Jika `/health` melaporkan kegagalan, cek nama file, kecocokan adapter dengan base model, instalasi paket, CUDA, memori GPU, dan koneksi ke Hugging Face. Untuk uji kontrak API tanpa GPU dari repo lokal, pasang `starlette==1.0.0` dan `httpx`, lalu jalankan `python colab/test_inference_server.py`. Server tidak beralih ke base model tanpa adapter. Batas request: JSON 64 KiB, prompt 16.000 karakter, dan 2.048 token input. Generasi dibatasi 128 token baru. Server tidak mencatat data request. Request generasi saat GPU sibuk mendapat `503`. Timeout gateway tidak selalu membatalkan generasi yang sedang berjalan.

## 4. Buka Quick Tunnel HTTPS

Pasang `cloudflared` dari [unduhan resmi Cloudflare](https://developers.cloudflare.com/tunnel/downloads/). Untuk notebook Linux x86-64 yang mengizinkan alur ini, jalankan sel berikut. Di platform lain, pasang binary yang sesuai dan tambahkan ke `PATH`.

```python
import shutil

cloudflared = shutil.which("cloudflared") or "/content/cloudflared"
if not Path(cloudflared).exists():
    subprocess.run([
        "curl", "--fail", "--silent", "--show-error", "--location", "--output", cloudflared,
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
    ], check=True)
    Path(cloudflared).chmod(0o700)
```

Jalankan setelah uji localhost berhasil. Quick Tunnel tidak membutuhkan akun Cloudflare. Jika konfigurasi `cloudflared` yang sudah ada menghalangi Quick Tunnel, gunakan host demo yang diizinkan dan belum memiliki konfigurasi tunnel; jangan ubah tunnel lain.

```python
import re
import tempfile

with tempfile.TemporaryDirectory() as temp:
    log_path = Path(temp) / "cloudflared.log"
    with log_path.open("wb") as log:
        tunnel = subprocess.Popen(
            [cloudflared, "tunnel", "--url", origin, "--no-autoupdate"],
            stdout=log, stderr=subprocess.STDOUT,
            env={k: v for k, v in os.environ.items() if k != "INFERENCE_TOKEN"},
        )
    for _ in range(40):
        if tunnel.poll() is not None:
            raise RuntimeError("Quick Tunnel exited; check cloudflared install and runtime policy")
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", log_path.read_text(errors="replace"))
        if match:
            print(match.group())
            break
        time.sleep(1)
    else:
        tunnel.terminate()
        tunnel.wait(timeout=10)
        raise RuntimeError("Quick Tunnel URL did not appear")
```

Alternatif di mesin GPU: jalankan `cloudflared tunnel --url http://127.0.0.1:8001` di terminal terpisah dan salin URL HTTPS yang dicetak. Biarkan proses hidup selama uji.

## 5. Hubungkan dan uji backend lokal

Isi `backend/.env` privat atau env proses backend. Gunakan origin HTTPS lengkap tanpa path endpoint. Token harus sama dengan token server GPU. Lihat [README proyek](../README.md) untuk menjalankan aplikasi.

```dotenv
INFERENCE_URL=https://your-new-host.trycloudflare.com
INFERENCE_TOKEN=<same-generated-token>
INFERENCE_TIMEOUT_SECONDS=45
```

Di komputer lokal, jalankan uji berikut dengan PowerShell 7. Token tidak ditampilkan. Jika DNS atau routing tunnel belum siap, tunggu beberapa detik dan ulangi. Setelah berhasil, restart backend lokal agar konfigurasi baru terbaca, lalu uji chat melalui aplikasi.

```powershell
$url = (Read-Host 'Quick Tunnel HTTPS origin').TrimEnd('/')
if ($url -cnotmatch '^https://[a-z0-9-]+\.trycloudflare\.com$') { throw 'Expected a Quick Tunnel HTTPS origin' }
$headers = @{ Authorization = 'Bearer ' + (Read-Host 'INFERENCE_TOKEN' -MaskInput) }
try {
    $health = Invoke-RestMethod "$url/health" -Headers $headers -TimeoutSec 45
    if (-not $health.loaded -or -not $health.adapter_loaded -or $health.model_mode -ne 'fine-tuned' -or $health.error) {
        throw 'Fine-tuned server is not ready'
    }
    $prompt = "<|im_start|>system`nGive one short math hint without the answer.<|im_end|>`n<|im_start|>user`nHow do I add 3 and 4?<|im_end|>`n<|im_start|>assistant`n"
    $reply = Invoke-RestMethod "$url/generate" -Method Post -Headers $headers -ContentType 'application/json' -Body (@{ prompt = $prompt } | ConvertTo-Json -Compress) -TimeoutSec 45
    if (-not $reply.text) { throw 'Generation returned no text' }
    $reply.text
} finally {
    Remove-Variable headers
}
```

Kontrak API: `GET /health` mengembalikan `{loaded, model, model_mode, adapter_loaded, error}`. Periksa status model dan adapter, bukan hanya HTTP `200`. `POST /generate` menerima `{"prompt":"<formatted Qwen ChatML>"}` dan mengembalikan `{"text":"..."}`. Kedua endpoint wajib memakai `Authorization: Bearer <token>`. Gateway menyusun ChatML; server GPU tidak memformat ulang prompt.

## 6. Hentikan, jalankan ulang, atau ganti URL/token

Hentikan tunnel dulu, lalu server inferensi. Di notebook, jalankan:

```python
for process in (globals().get("tunnel"), globals().get("server")):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
```

Jika memakai terminal terpisah, tekan Ctrl+C di setiap terminal. Putuskan atau hapus runtime setelah selesai. Untuk menjalankan ulang di runtime yang sama, hentikan proses lama, lalu ulangi uji server dan buka tunnel. Di runtime baru, ulangi juga instalasi dan mount Drive. Setiap Quick Tunnel baru mendapat URL baru: salin ke `INFERENCE_URL`, restart backend, dan ulangi uji HTTPS. Jika token mungkin bocor, hentikan tunnel, buat token baru, perbarui Secrets dan env backend, lalu jalankan ulang kedua sisi. Hapus pengaturan backend lama saat runtime inferensi tidak digunakan.
