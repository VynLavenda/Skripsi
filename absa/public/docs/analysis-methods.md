# Metode analisis dan provenance SENTIMIND

Dokumen ini menjelaskan arti angka dashboard dan hasil Analyzer. Halaman ini
disajikan sebagai aset statis frontend dan tidak memerlukan akses ke direktori
backend lokal.

## Metrik dashboard dan label D1

- **Baris sumber** menghitung seluruh baris CSV dataset.
- **Ulasan berhasil diproses** menghitung baris dengan teks yang diproses oleh
  batch, bukan ulasan unik lintas dataset.
- **Ulasan unik ber-aspek** menghitung review yang memiliki setidaknya satu
  aspek di dalam satu dataset. Angka gabungan adalah penjumlahan per dataset.
- **Mention aspek** menghitung baris aspek pada hasil ekstraksi; satu review
  dapat menghasilkan beberapa mention.
- Total D1 + D2 + D3 adalah penjumlahan statistik dataset, bukan jumlah ulasan
  unik setelah deduplikasi lintas dataset.

Batch D1 tersimpan mencatat 41.711 baris sumber, 41.709 ulasan diproses, dan
dua baris teks kosong. Distribusi label sumber dihitung dari semua baris:
28.574 positif, 4.088 netral, dan 9.049 negatif. Distribusi label pada ulasan
terproses berjumlah 41.709: 28.574 positif, 4.086 netral, dan 9.049 negatif.
Keduanya adalah label sumber `sentiment_label`, bukan prediksi Analyzer.
Validasi batch tersimpan lulus untuk rekonsiliasi baris, distribusi, dan hash
sumber.

Untuk D2 dan D3, dashboard juga membedakan distribusi label sumber penuh dari
distribusi label di ulasan yang berhasil diproses. Jika label atau ringkasan
tidak tersedia, UI menyatakan data belum tersedia dan tidak membuat angka.

## Eksperimen tersimpan

Model Comparison menampilkan metrik klasifikasi sentimen keseluruhan dari
output notebook, per dataset. Skor lintas dataset tidak dirangking sebagai
satu pemenang karena dataset dan eksperimennya berbeda. Hasil D1 berasal dari
cell notebook yang tercatat; metadata tidak membuktikan bahwa eksperimen
tersebut memakai CSV D1 terbaru.

Metadata yang tersedia adalah ID dataset, nama model, akurasi, Macro F1, nama
notebook, cell, execution count, dan status registry model. Versi/nama file
dataset eksperimen, jumlah sampel, tanggal eksperimen, konfigurasi
preprocessing rinci, dan lokasi artefak eksperimen tidak tercatat dalam tabel
metrik. UI menandai informasi tersebut sebagai tidak tercatat, bukan
menyimpulkannya dari tanggal modifikasi file. Metrik ini bukan evaluasi ABSA.

## Analyzer terpadu

Analyzer menerima teks ulasan tanpa pilihan dataset atau model. Model yang
berhasil dimuat memprediksi label melalui preprocessing dan representasi
masing-masing artefak tersimpan; label dipetakan menggunakan encoder kelas
tersimpan. Prediksi digabungkan dengan hard voting di dalam setiap dataset,
lalu hasil tiap dataset mendapat satu suara yang seimbang. Skor model tidak
digunakan atau ditampilkan. Model yang gagal dicatat pada log dan tidak ikut
memilih hasil; jika seluruh model gagal, sistem memakai lexicon baseline yang
telah tersedia. Hasil seri dinyatakan tidak dapat ditentukan.

Ini adalah ensemble prediksi dari model yang tetap dilatih secara terpisah pada
D1, D2, dan D3, bukan model yang dilatih ulang pada dataset gabungan. Belum ada
evaluasi lintas-dataset yang membuktikan kualitas ensemble; tidak ada klaim
bahwa ensemble lebih akurat.

### Analisis aspek dan status validasi

Pipeline mengekstrak hanya lima aspek penelitian: `produk`, `harga`,
`pengiriman`, `seller`, dan `kemasan`. Ekstraksi berbasis aturan mengembalikan
aspek yang terdeteksi dan potongan konteks pemicu; aspek yang tidak terdeteksi
tidak ditampilkan. Tidak terdeteksi bukan bukti mutlak bahwa topik tersebut
tidak ada di dalam ulasan. Ensemble klasifikasi yang sama memprediksi sentimen
konteks aspek. Ini bukan model ABSA terlatih dan bukan metrik evaluasi ABSA.

Status evaluasi ABSA berdasarkan anotasi manusia untuk D1, D2, dan D3 tetap
`not_evaluated`: template/blind sheet yang diaudit belum berisi anotasi gold
lengkap yang telah diadjudikasi. Ekstraksi aspek operasional, sentimen aspek
heuristik, label sumber, rating, dan prediksi model tidak menggantikan gold
manusia dan tidak dilaporkan sebagai precision, recall, atau F1 ABSA.
