# Bobot Evaluasi — AGEN-3, Perintah #004 (varian 3, cokro777)

Semua bobot hidup di `eval.py` sebagai `DEFAULT` (spec §3 persis) dan
`VARIANT_3` (bobot entri kita). Evaluasi mengembalikan skor dari sudut
pandang side yang jalan; semua komponen dihitung sebagai selisih
(milik − lawan) sehingga `eval(pos, 0) == -eval(pos, 1)` selalu berlaku.

## Tabel bobot

| Bobot | DEFAULT (spec) | VARIANT_3 | Satuan |
|---|---|---|---|
| `man` (material man) | 100 | 100 | per man |
| `king` (material king) | 300 | **340** | per king |
| `center` | 5 | 5 | per bidak di 8 kotak tengah |
| `back_rank` | 10 | 10 | per man di home rank |
| `rank_step` | 3 | 3 | per rank maju, per man |
| `mobility` | 1 | 1 | per langkah legal bersih |
| `endgame_max` | 3 | 3 | endgame bila kedua sisi ≤ 3 bidak |

Hanya `king` yang diubah di VARIANT_3. Alasannya di bawah.

## Tiap bobot

### `man` = 100 — satuan nilai
Satu man adalah unit. Semua bobot lain dinyatakan relatif terhadap ini.
Tidak diubah: mengubahnya hanya menggeser skala, bukan keputusan.

### `king` = 300 (spec) / 340 (varian 3) — SATU-SATUNYA perubahan
**Keputusan varian:** king 340, bukan 330 atau 350.

Alasan:
1. **House meremehkan king.** Eval house memakai king 130 (RULES.txt) —
   house menilai king hanya 1,3 man. Baseline checkers-lite memakai 300
   (= 3 man persis). King 340 membuat engine kita menghargai promosi
   dan pertukaran man→king lebih dari kedua lawan acuan itu, jadi kita
   mengeksploitasi misevaluasi house dalam pertukaran.
2. **King di ruleset ini memang dominan.** King bergerak 4 arah (man
   hanya 2), dan di endgame — tempat banyak game diputuskan — king
   praktis tak terhentikan. Nilai 3 man meremehkan keunggulan mobilitas
   itu; 3,4 man mencerminkannya tanpa berlebihan.
3. **Batas atas yang aman.** 340 < 350: king tetap di bawah 3,5 man,
   jadi engine tidak akan mengorbankan 4 man demi 1 king, dan tidak
   akan menolak pertukaran 3-man-demi-king secara membabi buta. Pada
   350, king ≈ 3,5 man dan risiko distorsi keputusan tukar-menukar
   naik; pada 330, selisih dari baseline (30) terlalu kecil untuk
   mengubah banyak keputusan di depth 8. 340 adalah titik tengah
   yang beralasan — dan masih hipotesis sampai diuji self-play.
4. **Sinyal promosi lebih tajam untuk search.** Depth 8 / 75k node:
   gradien material yang lebih curam membuat langkah promosi dan
   langkah yang mencegah promosi lawan lebih mudah dibedakan oleh
   alpha-beta dan move ordering.

Dampak pada permainan: engine lebih agresif mengejar promosi, lebih
rela mengorbankan 1–2 man untuk memahkotai satu man, dan lebih
hati-hati memberi lawan tempo promosi. Risiko: overvaluasi king di
posisi tertutup yang king-nya tidak punya ruang gerak — mobilitas
(bobot 1) dan center ikut mengoreksi sebagian, tapi ini tetap hal
yang harus diuji di self-play Fase B.

**Alternatif untuk tuning Fase B:** king 330 (konservatif) dan 350
(agresif). Pilih lewat self-play VARIANT_3 vs DEFAULT, bukan lewat
firasat. Bila self-play menunjukkan 340 kalah dari 300, kembali ke
DEFAULT — bobot spec adalah fallback yang aman.

### `center` = 5 — kontrol pusat
+5 per bidak (man atau king) di 8 kotak tengah: c3, e3, c5, e5, d4,
f4, d6, f6. Bidak di tengah mengontrol kedua sayap, paling dekat ke
baris promosi dari kedua sisi, dan paling sulit diusir. Nilai kecil
(5% man) sengaja: pusat adalah tie-breaker posisi, bukan pengganti
material — satu man (100) tetap jauh lebih berharga daripada dua
kotak tengah (10).

### `back_rank` = 10 — penjaga baris belakang
+10 per man di home rank (side 0: rank 1; side 1: rank 8). Man di
sana menutup jalur promosi lawan di sisi itu dan menjadi cadangan
yang tidak bisa ditangkap dari belakang. Nilai 10 (10% man) cukup
untuk membuat engine menahan satu man di belakang di pembukaan,
tanpa membuatnya takut memajukan semua bidak.

### `rank_step` = 3 — dorongan maju
+3 per rank yang sudah ditempuh tiap man (side 0: rank−1; side 1:
8−rank). Man di rank 7 bernilai +18 dari bonus ini saja — hampir
seperlima man — jadi engine merasakan urgensi promosi jauh sebelum
langkah terakhir. Nilai kecil per rank membuat bonus ini akumulatif
dan halus, bukan loncatan; itulah yang membuatnya bekerja baik
dengan alpha-beta (gradien, bukan tebing).

### `mobility` = 1 — langkah legal bersih (diferensial)
+1 per (langkah legal milik − langkah legal lawan). Dua keputusan
di sini, keduanya disengaja:
- **Diferensial, bukan milik saja.** Spec menulis "+1 per langkah
  legal". Bila hanya langkah side-to-move yang dihitung, simetri
  `eval(pos,0) == -eval(pos,1)` rusak (lihat tes T09): posisi
  simetris akan memberi kedua sisi skor mobilitas positif yang sama.
  Diferensial adalah satu-satunya pembacaan yang konsisten dengan
  sifat simetri yang dituntut spec §6, dan ini juga formulasi yang
  lebih kuat secara catur: yang penting bukan berapa langkah yang
  kau punya, melainkan berapa langkah LEBIH BANYAK dari lawan.
- **Tidak dihitung di quiescence.** Daun quiescence memakai
  `eval_quiescence` (tanpa mobilitas): di sana posisi sudah tenang
  (tak ada capture), mobilitas hampir selalu berimbang, dan
  menghitungnya hanya membuang waktu di daun yang jumlahnya paling
  banyak. Bobot 1 juga sengaja kecil: mobilitas adalah sinyal
  halus, bukan alasan mengorbankan material.

### `endgame_max` = 3 — endgame = material saja
Bila kedua sisi punya ≤ 3 bidak, eval = material saja (tanpa center,
back-rank, rank, mobilitas). Alasan: di endgame yang tipis, satu
kesalahan material mengakhiri game; bonus posisional hanya menambah
noise dan bisa membuat engine menukar kemenangan material dengan
"posisi bagus" yang tidak menang. Batas 3 (bukan 4 atau 5) mengikuti
spec; diuji lewat tes T02/T10.

## Yang TIDAK diubah (dan kenapa)
- Semua bobot selain king dipertahankan dari spec: varian ini adalah
  eksperimen SATU variabel (king). Mengubah banyak bobot sekaligus
  membuat self-play tidak bisa mengatakan bobot mana yang bekerja.
- Tidak ada piece-square table per kotak di luar center/back-rank/
  rank: spec tidak memintanya, dan setiap tabel baru adalah permukaan
  tuning yang belum teruji. Itu pekerjaan Fase B bila self-play
  menunjukkan kekurangan.
