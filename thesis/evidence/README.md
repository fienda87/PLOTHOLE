# Paket bukti eksperimen

`manifest.json` hanya mendaftarkan hasil yang telah ditinjau untuk dipakai dalam naskah. Setiap paket mencatat ID/run, tanggal, eksperimen, unit fisik, jumlah sampel, baseline, commit Git, seed, perintah, konfigurasi aktual, dan berkas beserta SHA-256. Semua path berkas harus relatif terhadap akar repository.

Isi `files` dengan berkas laporan dan hasil yang mendasari klaim. Catat `status: VERIFIED` setelah angka, unit, baseline, cakupan sampel, konfigurasi, dan commit diperiksa terhadap artefak run. Jangan daftarkan pilot atau hasil eksploratif sebagai bukti final. Skrip verifikasi hanya membaca manifest dan berkas; skrip tidak menjalankan eksperimen.

Jalankan `python -B thesis/evidence/verify_evidence.py`. Kode keluar 2 berarti data final belum tersedia; kode 1 berarti integritas atau metadata paket bermasalah.

Contoh struktur satu entri:

```json
{
  "id": "run-2026-01",
  "status": "VERIFIED",
  "run_date": "2026-01-15",
  "experiment": "nested-lofo-ablation",
  "unit": "lubang fisik",
  "sample_count": 14,
  "baseline": "model A: h",
  "commit": "0123456789abcdef0123456789abcdef01234567",
  "seed": 42,
  "command": "python -B run_experiment.py --config config.json",
  "config": {"fold": "LOFO", "features": ["h"]},
  "files": [{"path": "experiments/run-2026-01/report.md", "sha256": "<64 karakter heksadesimal>"}]
}
```

Status saat ini: `PENDING_FINAL_DATA`; belum ada paket final.
