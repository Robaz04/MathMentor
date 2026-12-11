// Pembungkus localStorage yang aman (PRD 7 dan 11):
// data rusak atau versi lama diabaikan tanpa membuat aplikasi crash.

const PREFIX = 'mm_'

export function readJSON<T>(key: string, isValid: (v: unknown) => v is T): T | null {
  try {
    const raw = localStorage.getItem(PREFIX + key)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    return isValid(parsed) ? parsed : null
  } catch {
    return null
  }
}

export function writeJSON(key: string, value: unknown): void {
  try {
    if (value === null || value === undefined) localStorage.removeItem(PREFIX + key)
    else localStorage.setItem(PREFIX + key, JSON.stringify(value))
  } catch {
    /* storage penuh / mode privat: abaikan */
  }
}

/** Hapus semua kunci mm_ (tombol "Reset my name & progress"). */
export function clearAll(): void {
  try {
    Object.keys(localStorage)
      .filter((k) => k.startsWith(PREFIX))
      .forEach((k) => localStorage.removeItem(k))
  } catch {
    /* abaikan */
  }
}
