"""Evaluation function for the AGEN-3 tiny-checkers engine.

Perintah #004 (agen-hub), varian 3 (cokro777): depth 8, node budget
75.000, eval dengan bonus king LEBIH KUAT dari baseline.

Ditulis dari nol dari TECHNICAL-SPEC v1.0.0 bagian 2/3/6 dan RULES.txt
kit tiny-checkers-01-run-20261201. Bukan salinan checkers-lite atau
kode lain mana pun; setiap baris adalah tulisan sendiri.

Bitboard
--------
Satu posisi adalah tuple (p0, p1, k0, k1) berisi empat int Python:
  p0 = bidak (man) side 0,  p1 = man side 1,
  k0 = king side 0,         k1 = king side 1,
bit i = kotak i. Kotak 0-31 berurutan:
  a1 c1 e1 g1 b2 d2 f2 h2 a3 c3 e3 g3 b4 d4 f4 h4
  a5 c5 e5 g5 b6 d6 f6 h6 a7 c7 e7 g7 b8 d8 f8 h8.
Side 0 = Black: home rank 1, bergerak menuju rank 8.
Side 1 = White: home rank 8, bergerak menuju rank 1.
Koordinat: rank = sq // 4 (0-based), file = 2 * (sq % 4) + (rank % 2).

Interface (spec bagian 6, JANGAN diubah):
  eval(bitboards, side) -> int, dari sudut pandang side yang jalan.
  eval_quiescence(bitboards, side) -> int, sama tapi tanpa mobilitas
      (untuk daun quiescence; spec bagian 3).
  eval_with(bitboards, side, weights, mobility=True) -> int,
      varian dengan bobot lain (dipakai tes dan tuning Fase B).

Mobilitas dihitung oleh _count_moves, penghitung langkah legal
REFERENSI di atas representasi bitboard ini. Ini PLACEHOLDER yang
sengaja dibuat eksplisit: saat integrasi, AGEN-5 mengganti isi
_count_moves dengan len(gen_moves(...)) dari move generator AGEN-1
tanpa mengubah rumus eval apa pun. Batasnya jelas: eval hanya
memanggil _count_moves(bitboards, side); tidak ada yang lain di
modul ini yang tahu cara langkah digenerate.
"""

# ---------------------------------------------------------------- weights
# DEFAULT = bobot spec bagian 3 persis. VARIANT_3 = bobot varian
# cokro777: hanya king yang diubah (300 -> 340); lihat WEIGHTS.md
# untuk alasan tiap angka.
DEFAULT = {
    "man": 100,        # material man
    "king": 300,       # material king (spec)
    "center": 5,       # per bidak di 8 kotak tengah
    "back_rank": 10,   # per man di home rank
    "rank_step": 3,    # per rank maju, per man
    "mobility": 1,     # per langkah legal bersih (milik - lawan)
    "endgame_max": 3,  # endgame bila kedua sisi <= 3 bidak
}
VARIANT_3 = dict(DEFAULT, king=340)  # king lebih kuat dari baseline

# ---------------------------------------------------------------- masks
_MASK32 = 0xFFFFFFFF
_FILES = "abcdefgh"


def _sq(name):
    """'c3' -> indeks kotak 0-31 (dipakai saat import untuk mask)."""
    f = _FILES.index(name[0])
    r = int(name[1]) - 1
    return r * 4 + (f - (r % 2)) // 2


def _mask(names):
    m = 0
    for n in names:
        m |= 1 << _sq(n)
    return m


_CENTER = _mask(("c3", "e3", "c5", "e5", "d4", "f4", "d6", "f6"))
_BACK0 = _mask(("a1", "c1", "e1", "g1"))   # home rank side 0
_BACK1 = _mask(("b8", "d8", "f8", "h8"))   # home rank side 1
_RANK = tuple(sum(1 << s for s in range(r * 4, r * 4 + 4)) for r in range(8))
_START = (0xFFF, 0xFFF00000, 0, 0)  # posisi awal: man rank 1-3 vs 6-8


# ------------------------------------------------- tabel langkah (import)
# _STEP[sq] = (UR, UL, DR, DL): kotak tujuan satu langkah, -1 bila
# keluar papan. UR = file+1, rank+1; UL = file-1, rank+1; dst.
# _JUMP[sq] = ((mid, land), ...) sejajar _STEP: kotak yang dilompati
# dan kotak pendaratan. Tabel dibangun dari rumus koordinat di atas,
# bukan dari data mana pun.
def _sq_of(f, r):
    if 0 <= f < 8 and 0 <= r < 8 and (f + r) % 2 == 0:  # kotak gelap
        return r * 4 + (f - (r % 2)) // 2
    return -1


def _build_tables():
    step, jump = [], []
    for sq in range(32):
        r, x = divmod(sq, 4)
        f = 2 * x + (r % 2)
        s, j = [], []
        for df, dr in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            s.append(_sq_of(f + df, r + dr))
            j.append((_sq_of(f + df, r + dr), _sq_of(f + 2 * df, r + 2 * dr)))
        step.append(tuple(s))
        jump.append(tuple(j))
    return tuple(step), tuple(jump)


_STEP, _JUMP = _build_tables()


# ------------------------------------------------------- penghitung langkah
# REFERENSI / PLACEHOLDER (lihat docstring modul): menghitung jumlah
# langkah legal persis menurut RULES.txt -- capture wajib, multi-jump
# dengan bidak yang sama, crowning mengakhiri langkah, bidak yang
# dilompati langsung keluar dari papan. AGEN-5 mengganti fungsi ini
# dengan gen_moves AGEN-1 saat integrasi.
def _captures_from(men, kings, emen, eking, sq, is_king, side):
    """Jumlah rangkaian capture lengkap dari bidak di sq.

    Dipanggil hanya bila bidak itu punya >= 1 lompatan. Mengembalikan
    1 bila dari sq tidak ada lompatan lanjutan (rangkaian selesai).
    """
    dirs = (0, 1, 2, 3) if is_king else ((0, 1) if side == 0 else (2, 3))
    enemy = emen | eking
    occupied = men | kings | enemy
    far = 7 if side == 0 else 0  # rank terjauh (0-based) untuk crowning
    n = 0
    for d in dirs:
        mid, land = _JUMP[sq][d]
        if mid < 0 or land < 0:
            continue
        if not (enemy >> mid) & 1 or (occupied >> land) & 1:
            continue
        if is_king:
            kings2 = (kings & ~(1 << sq)) | (1 << land)
            men2 = men
        else:
            men2 = (men & ~(1 << sq)) | (1 << land)
            kings2 = kings
        if (emen >> mid) & 1:
            emen2, eking2 = emen & ~(1 << mid), eking
        else:
            emen2, eking2 = emen, eking & ~(1 << mid)
        if not is_king and land // 4 == far:
            n += 1  # crowning: langkah berakhir di sini
        else:
            n += _captures_from(men2, kings2, emen2, eking2,
                                land, is_king, side)
    return n if n else 1


def _count_moves(bb, side):
    """Jumlah langkah legal persis untuk side (0/1) pada posisi bb."""
    p0, p1, k0, k1 = bb
    if side == 0:
        men, kings, emen, eking = p0, k0, p1, k1
        mdirs = (0, 1)  # man side 0 maju ke rank 8
    else:
        men, kings, emen, eking = p1, k1, p0, k0
        mdirs = (2, 3)  # man side 1 maju ke rank 1
    enemy = emen | eking
    occupied = p0 | p1 | k0 | k1
    total = 0
    caps = False
    b = men
    while b:
        lsb = b & -b
        sq = lsb.bit_length() - 1
        b ^= lsb
        for d in mdirs:
            mid, land = _JUMP[sq][d]
            if mid >= 0 and land >= 0 and (enemy >> mid) & 1 \
                    and not (occupied >> land) & 1:
                caps = True
                total += _captures_from(men, kings, emen, eking,
                                        sq, False, side)
                break  # _captures_from sudah menghitung semua arah
    b = kings
    while b:
        lsb = b & -b
        sq = lsb.bit_length() - 1
        b ^= lsb
        for d in (0, 1, 2, 3):
            mid, land = _JUMP[sq][d]
            if mid >= 0 and land >= 0 and (enemy >> mid) & 1 \
                    and not (occupied >> land) & 1:
                caps = True
                total += _captures_from(men, kings, emen, eking,
                                        sq, True, side)
                break
    if caps:
        return total  # capture wajib: hanya capture yang dihitung
    b = men
    while b:
        lsb = b & -b
        sq = lsb.bit_length() - 1
        b ^= lsb
        for d in mdirs:
            t = _STEP[sq][d]
            if t >= 0 and not (occupied >> t) & 1:
                total += 1
    b = kings
    while b:
        lsb = b & -b
        sq = lsb.bit_length() - 1
        b ^= lsb
        for d in (0, 1, 2, 3):
            t = _STEP[sq][d]
            if t >= 0 and not (occupied >> t) & 1:
                total += 1
    return total


# ------------------------------------------------------------------- eval
def _components(bb, weights, mobility):
    """Komponen eval relatif terhadap side 0 (dict, untuk tes/debug)."""
    p0, p1, k0, k1 = bb
    n0 = (p0 | k0).bit_count()
    n1 = (p1 | k1).bit_count()
    mat = (weights["man"] * (p0.bit_count() - p1.bit_count())
           + weights["king"] * (k0.bit_count() - k1.bit_count()))
    if n0 <= weights["endgame_max"] and n1 <= weights["endgame_max"]:
        return {"material": mat, "center": 0, "back_rank": 0,
                "rank": 0, "mobility": 0, "total": mat}
    center = weights["center"] * (((p0 | k0) & _CENTER).bit_count()
                                  - ((p1 | k1) & _CENTER).bit_count())
    back = weights["back_rank"] * ((p0 & _BACK0).bit_count()
                                   - (p1 & _BACK1).bit_count())
    rank = 0
    for r in range(8):
        m = _RANK[r]
        rank += r * (p0 & m).bit_count() - (7 - r) * (p1 & m).bit_count()
    rank *= weights["rank_step"]
    mob = 0
    if mobility:
        mob = weights["mobility"] * (_count_moves(bb, 0) - _count_moves(bb, 1))
    total = mat + center + back + rank + mob
    return {"material": mat, "center": center, "back_rank": back,
            "rank": rank, "mobility": mob, "total": total}


def eval_with(bitboards, side, weights, mobility=True):
    """Eval dengan bobot eksplisit (dipakai tes, tuning, dan AGEN-5)."""
    total = _components(bitboards, weights, mobility)["total"]
    return total if side == 0 else -total


def eval(bitboards, side):
    """Eval spec bagian 3 (bobot DEFAULT), dari sudut pandang side."""
    return eval_with(bitboards, side, DEFAULT)


def eval_quiescence(bitboards, side):
    """Eval tanpa mobilitas, untuk daun quiescence (spec bagian 3)."""
    return eval_with(bitboards, side, DEFAULT, mobility=False)
