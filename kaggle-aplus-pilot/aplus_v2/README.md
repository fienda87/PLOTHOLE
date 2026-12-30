# A+ Kaggle Pilot Package

Paket ini menyiapkan pipeline A+ segmentasi biner per titik dari OAK-D Lite. Perintah aman melakukan validasi, rencana, dan preflight header. Perintah berat tetap terkunci secara bawaan.

## Status

- Sumber aktif berada di `kaggle-aplus-pilot/aplus_v2`; notebook yang tersedia tetap notebook pilot historis.
- Profil pilot mempertahankan perilaku lama. Profil utama memuat konfigurasi v28, validasi manifest, rencana 5-fold berkelompok, sampling, metrik, audit D6, dan format bundle.
- Aturan seleksi geometri 11A/11B sudah tercatat pada log v28. Parameter §9.2 tetap tertunda; `main_pending` terkunci.
- Runner training saat ini masih memakai controller nested group-LOO untuk profil lama. Controller eksekusi utama 5-fold belum diintegrasikan dan mode `main_pending` berhenti aman sebelum membaca manifest.
- Pemeriksaan sesi utama memeriksa keberadaan RGB serta metadata registrasi tanpa membaca payload RGB. Label atau data uji akhir tidak dibuka selama pekerjaan ini.
- Uji lokal memakai fixture sintetis dan fungsi murni terpilih. Tidak ada training, inferensi, ekstraksi fitur nyata, pencarian parameter, benchmark, notebook run, Kaggle, atau upload.

## Isi penting

- `config.py`, `manifest.py`, `dataio.py`: skema, pengelompokan, preflight header.
- `features.py`, `plane.py`, `pipeline.py`: statistik temporal, geometri lokal, bidang, domain bersama, dan pengendali lipatan.
- `modeling.py`, `sampling.py`, `metrics.py`, `baseline.py`: model, sampling, baseline, dan evaluasi.
- `runner.py`, `cli.py`, `security.py`: jalur pilot dan gerbang izin per mode; controller utama 5-fold belum tersedia.
- `configs/`, `templates/`, `notebooks/pilot_aplus.ipynb`: contoh konfigurasi, manifest, notebook aman.
- `tools/package_data.py`: pratinjau berkas data dan arsip allowlist eksplisit.

## Mulai aman

Jalankan dari direktori paket hasil ekstrak:

```text
python -m aplus_v2 --help
python -m aplus_v2 validate --config aplus_v2/configs/pilot_diagnostic_session.json
python -m aplus_v2 plan --config aplus_v2/configs/pilot_diagnostic_session.json
python -m aplus_v2 preflight --config aplus_v2/configs/pilot_diagnostic_session.json
```

`validate` dan `plan` tidak membaca isi data. `preflight` membaca header NPY dan `meta.json`, bukan payload array. Karena manifest pilot menunjuk data lokal yang mungkin tidak ada pada mesin lain, preflight dapat mengembalikan status input gagal tanpa berarti skema konfigurasi rusak.

## Kaggle

Baca [README-KAGGLE.md](README-KAGGLE.md) dan [CLOUD-INPUTS.md](CLOUD-INPUTS.md). Notebook meminta lokasi kode dan data secara eksplisit. Input Kaggle sebaiknya privat dan read-only; simpan output sesi di `/kaggle/working`, lalu buat versi output Kaggle atau unduh cadangan sebelum sesi berakhir.

## Izin eksekusi di masa depan

Jangan mengubah safety flag sampai protokol siap dan mahasiswa menyetujui aturan kandidat. Token konfirmasi terikat pada mode, profil, dan `run_id`. Satu pemanggilan `one-fold` hanya menerima satu `--group-id`. `resume --all-remaining` memerlukan pemanggilan terpisah dan izin mode resume. Contoh lengkap hanya ada pada Markdown `README-KAGGLE.md`; tidak berjalan otomatis.

Konfigurasi utama tetap memerlukan persetujuan parameter §9.2. Walaupun gerbang itu dibuka, eksekusi `main_pending` tetap menolak jalan sampai controller utama 5-fold tersedia. Tidak ada konfigurasi yang mengubah runner LOHO lama menjadi eksperimen utama.
