# Panduan anotasi ABSA SENTIMIND

## Tujuan dan unit anotasi

Anotasi dilakukan per pasangan **ulasan × aspek**. Untuk setiap `sample_id`,
periksa tepat lima baris: `produk`, `harga`, `pengiriman`, `seller`, dan
`kemasan`. Jangan menambahkan kategori aspek lain. Baris tetap harus diisi
meskipun aspek tidak disebutkan.

Gunakan blind sheet `*_blind_annotation_sheet.csv` agar keputusan tidak
terpengaruh prediksi model. Simpan salinan sumber tanpa perubahan, dan minta
anotator bekerja pada salinan terpisah. Isi `gold_*`, `annotator_id`,
`annotation_status`, serta catatan pada blind sheet. Jangan menyalin prediksi
atau label keseluruhan ke kolom gold.

## Batas aspek

- **produk**: mutu, fungsi, kondisi, keaslian, rasa/fitur produk.
- **harga**: harga, nilai dibanding mutu, diskon, biaya yang dikenakan.
- **pengiriman**: proses pengiriman, waktu tiba, kurir, keterlambatan.
- **seller**: komunikasi, layanan, tanggung jawab, respons penjual.
- **kemasan**: bungkus, pelindung, kerapian dan keamanan pengemasan.

Pilih aspek dari konteks yang benar-benar tertulis, bukan dari rating,
kategori produk, atau dugaan. Sebuah ulasan dapat memiliki beberapa aspek
dengan polaritas berbeda. Labelkan setiap aspek secara independen.

## Kolom manual

- `gold_aspect_present`: `yes` bila aspek dibahas secara eksplisit, `no` bila
  tidak dibahas, `uncertain` bila teks tidak cukup jelas untuk memutuskan.
  Jangan gunakan `no` untuk menyamarkan ketidakpastian.
- `gold_aspect_sentiment`: `positive`, `neutral`, atau `negative`; wajib bila
  keberadaan aspek `yes`, dan kosong untuk `no` atau `uncertain`.
- `gold_aspect_context`: kutipan kontigu dari `review_text` yang mendukung
  keputusan; wajib bila aspek hadir, kosong selain itu.
- `annotator_id`: ID konsisten untuk orang yang mengerjakan satu sampel.
- `annotation_status`: `complete` hanya setelah kelima aspek telah diputuskan;
  selain itu gunakan `pending` atau `needs_review`.
- `reviewer_notes`: alasan label sulit, konteks majemuk, atau catatan
  ketidaksepakatan. Catat adjudikasi di salinan final.

## Aturan polaritas dan kasus sulit

- **Positive**: pujian atau kepuasan yang jelas terhadap aspek.
- **Negative**: keluhan, kerusakan, keterlambatan, atau ketidakpuasan yang jelas.
- **Neutral**: aspek dibahas secara faktual/tidak evaluatif tanpa polaritas
  yang dapat disimpulkan.
- Jika satu aspek memiliki pujian dan keluhan, pilih polaritas yang paling
  dominan pada konteks aspek dan jelaskan unsur campuran di `reviewer_notes`.
  Jangan memaksakan `neutral` hanya karena polaritas bercampur.
- Untuk ironi/sarkasme, gunakan makna pragmatis yang paling jelas; bila bukti
  tidak cukup, tandai `uncertain` dan jelaskan.
- Ulasan sumber yang kosong (misalnya baris kosong D1) tidak dimasukkan ke
  template dan tidak boleh dianggap sebagai lima aspek `no`. Jika ditemukan
  saat pemeriksaan sumber, catat sebagai `needs_review` di log adjudikasi dan
  keluarkan dari evaluasi; evaluator menolak `review_text` kosong. Untuk teks
  tidak kosong tetapi tidak terbaca, gunakan `uncertain` atau `needs_review`
  dan jelaskan alasannya.
- Pernyataan umum seperti “bagus” tanpa sasaran yang dapat dikenali tidak
  otomatis menjadi sentimen untuk semua aspek. Gunakan `uncertain` bila sasaran
  tidak dapat ditentukan.

## Pemeriksaan dan adjudikasi

Anotator pertama dan kedua memberi label secara independen pada blind sheet.
Bandingkan hanya setelah keduanya menyelesaikan seluruh lima baris per sampel.
Catat setiap perbedaan presence, konteks, maupun sentimen; adjudikator memilih
label final dengan meninjau teks asli dan alasan kedua anotator. Pertahankan
salinan anotasi independen dan final, jangan menimpa sumber.

Gabungkan label manusia final ke template prediksi dengan
`scripts/merge_absa_annotations.py`. Penggabungan hanya menyalin kolom manual
berdasarkan `(sample_id, aspect)` dan menolak unit yang hilang, duplikat, atau
berubah. Jalankan evaluator pada hasil gabungan. Prediksi tetap ditampilkan
terpisah dari gold; laporan tidak boleh dianggap sebagai evaluasi penelitian
representatif karena sampel dipilih secara deterministik dan distratifikasi
berdasarkan aspek hasil prediksi.
