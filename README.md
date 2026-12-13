# Indie Signal

Repositori: https://github.com/AkbarLingga/Steam-Predicter

PjBL Machine Learning, Kelompok 01, Universitas Maritim Raja Ali Haji. Dosen pengampu: Marisha Pertiwi, S.Tr.Kom., M.Kom.

Studio prediksi penerimaan game indie di Steam dengan Random Forest. Seluruh proyek memakai Python. Demo adalah aplikasi web Flask kecil yang memuat model scikit-learn (`artifacts/random_forest.joblib`). Demo tidak membutuhkan basis data, Node.js, atau akses ke Steam.

## Menjalankan demo

Dari direktori utama proyek (Python 3.12):

```powershell
python -m pip install -r requirements.txt
python app/app.py
```

Buka http://127.0.0.1:5000. Pilih preset atau isi atribut (cerita, dunia, cara main, jangkauan, angka halaman toko, spesifikasi PC minimum dan genre), lalu tekan **Hitung peluang**. Skor menunjukkan estimasi peluang game mencapai sedikitnya 80% ulasan positif. Ambang keputusan model adalah 0,5. Letakkan gambar GTA 6 di `app/static/gta6.jpg` untuk mengisi bagian ungu di tengah halaman. Bila tidak ada, bagian itu memakai gradasi.

## Data dan eksperimen

Satu baris mewakili satu game bertag Indie, rilis pada 2023–2024 dan memiliki sedikitnya 20 ulasan. Dataset beku berisi 5.055 game dan 41 kolom. Sebanyak 3.185 game mencapai ambang. Sumber primer adalah hasil pencarian Steam Store, API appdetails dan populartags/english. CSV menyimpan hash identitas pengembang dan penerbit. Arsip respons API lokal memuat metadata sumber asli. Tanggal pencarian pada CSV adalah 3 Desember 2026. Pencarian memakai tampilan bahasa Inggris. Ringkasan yang dibaca tidak merinci bahasa setiap ulasan.

Model memakai 36 atribut: harga, bahasa teks dan suara, konten halaman toko, batas usia, platform, penerbitan, enam indikator cerita dan dunia yang dibaca dari deskripsi toko (fokus cerita, cerita bercabang, lore, eksplorasi, open world, side quest), empat indikator cara main, lima spesifikasi PC minimum (RAM, penyimpanan, memori kartu grafis, inti prosesor, jenis grafis; -1 bila tidak dicantumkan) dan sepuluh indikator genre. Atribut cerita dan spesifikasi dibuat oleh `scripts/build_game_profiles.py` dari arsip `appdetails.jsonl`. Skor, teks, dan jumlah ulasan dikeluarkan dari masukan. Setiap percobaan menggunakan 2.152 game rilis 2023 untuk pelatihan dengan tiga lipatan validasi kronologis. F1-makro menentukan hiperparameter. Uji akhir memakai 2.903 game rilis 2024. Tag pemain hanya masuk ke eksperimen pembanding karena dapat terbentuk setelah rilis.

| Model | Akurasi | F1-makro | ROC-AUC |
|---|---:|---:|---:|
| Logistic Regression | 0,667 | 0,606 | 0,676 |
| Decision Tree | 0,665 | 0,626 | 0,634 |
| Random Forest tanpa tag (demo) | 0,672 | 0,605 | 0,685 |
| Random Forest dengan tag | 0,680 | 0,610 | 0,706 |

Random Forest demo mengenali 1.570 dari 1.854 game yang mencapai ambang. Model juga salah mengelompokkan 669 dari 1.049 game di bawah ambang sebagai diterima baik. Atribut paling berpengaruh adalah ruang penyimpanan, jenis grafis, genre Simulation dan RAM. Akurasi tebakan kelas mayoritas pada data uji adalah 63,9%. Atribut toko direkam sesudah rilis. Pengukuran ini belum menjamin hasil serupa saat dipakai sebelum rilis.

## Privasi data

Arsip respons API di `data/raw/` sudah disamarkan dengan `scripts/sanitize_raw.py`: e-mail dukungan, info dukungan, catatan legal dan situs dihapus atau disamarkan, nama pengembang dan penerbit diganti hash. Salinan asli hanya disimpan lokal di `data/private/` (diabaikan git). Dataset yang dibangun ulang dari arsip tersamar identik byte demi byte dengan dataset beku.

## Reproduksi

Notebook (hasil sudah tersimpan, buka dengan Jupyter atau ekstensi notebook di IDE):

- `notebooks/01_eksplorasi.ipynb`: label dan ketidakseimbangan kelas, nilai kosong, statistik deskriptif, pencilan, korelasi Spearman, atribut cerita/dunia/spesifikasi, keputusan pra-pemrosesan.
- `notebooks/02_pemodelan.ipynb`: tabel hasil, penyetelan, overfitting, confusion matrix dan ROC, analisis kesalahan, kepentingan fitur, perbandingan implementasi dari nol, contoh prediksi.

Gambar untuk laporan tersimpan di `reports/figures/`. Dari direktori utama:

```powershell
python -m pip install -r requirements.txt
python scripts/03_build_dataset.py           # opsional: bangun ulang CSV dari arsip mentah
python scripts/build_game_profiles.py        # atribut cerita, dunia, cara main, spesifikasi
python scripts/04_train.py                   # tuning, evaluasi, simpan model
python scripts/06_scratch_vs_sklearn.py      # prediksi Random Forest dari nol vs scikit-learn
```

Skrip memakai seed 42. `04_train.py` menulis `artifacts/random_forest.joblib`, `artifacts/forest.bin` serta metrik latih/validasi/uji, parameter terbaik, matriks kebingungan, kepentingan fitur permutasi, sidik SHA-256 dataset dan contoh verifikasi ke `artifacts/results.json`. Hentikan demo saat melatih ulang.

`scripts/forest_scratch.py` menghitung prediksi Random Forest secara manual (menelusuri setiap pohon lalu merata-ratakan peluang daun). Hasilnya dibandingkan dengan scikit-learn pada 2.903 game uji dan dicatat di `artifacts/scratch_check.json`.

Untuk menguji demo dari formulir hingga respons HTTP, jalankan server lalu di terminal kedua:

```powershell
python scripts/05_check_demo.py --url http://127.0.0.1:5000
```

Untuk mengumpulkan snapshot **baru**, jalankan tahapan ini di salinan proyek. Pengambilan ulang dapat menghasilkan sampel berbeda.

```powershell
python scripts/01_scrape_search.py --start-date 2023-01-01 --end-date 2024-12-31
python scripts/02_fetch_details.py --min-reviews 20
python scripts/sanitize_raw.py
python scripts/03_build_dataset.py
```

## Pengumpulan

Laporan akhir (`Laporan_Akhir_Indie_Signal_Final.pdf`), lembar pernyataan penggunaan AI, lembar kontribusi individu dan logbook ada di direktori utama dalam bentuk PDF. Kelompok perlu melengkapi identitas, kontribusi, verifikasi dan pernyataan AI sesuai pekerjaan masing-masing. Untuk membuat berkas zip pengumpulan:

```powershell
python scripts/make_package.py --kelas 3A --kelompok 5
```

Hasilnya mengikuti format dosen, misalnya `PJBL_ML_3A_Kelompok05_RandomForest.zip` berisi semua PDF, notebook, skrip, aplikasi Flask, model, dataset, arsip tersamar dan gambar. Folder `data/private/` dan `.git/` sengaja tidak ikut.
