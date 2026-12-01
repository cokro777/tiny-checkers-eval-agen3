"""Tes otomatis modul eval (AGEN-3, Perintah #004).

Move generator referensi di file ini ditulis INDEPENDEN dari eval.py:
berbasis koordinat (file, rank) dan string posisi 32 huruf ala env,
langsung dari RULES.txt -- bukan dari tabel/bitboard eval.py. Fungsinya
dua: (1) memverifikasi _count_moves eval.py cocok dengan aturan main,
(2) menjadi oracle untuk kasus capture / multi-jump yang dihitung
dengan tangan.

Jalankan:  python3 test_eval.py   (exit 0 bila semua PASS)
"""
import random
import sys

sys.path.insert(0, ".")
import eval as E  # noqa: E402  (modul yang dites; nama sama dgn builtin)

FILES = "abcdefgh"


# ------------------------------------------------------- helper posisi
def sq(name):
    f = FILES.index(name[0])
    r = int(name[1]) - 1
    return r * 4 + (f - (r % 2)) // 2


def bb(p0=(), p1=(), k0=(), k1=()):
    """Bangun bitboard dari nama kotak, mis. bb(p0=['c3','a1'])."""
    def m(names):
        v = 0
        for n in names:
            v |= 1 << sq(n)
        return v
    return (m(p0), m(p1), m(k0), m(k1))


def pos_of(b):
    """Bitboard -> string posisi 32 huruf (format env)."""
    p0, p1, k0, k1 = b
    out = []
    for i in range(32):
        bit = 1 << i
        if p0 & bit:
            out.append("b")
        elif p1 & bit:
            out.append("w")
        elif k0 & bit:
            out.append("B")
        elif k1 & bit:
            out.append("W")
        else:
            out.append(".")
    return "".join(out)


def sq_name(i):
    r, x = divmod(i, 4)
    return FILES[2 * x + (r % 2)] + str(r + 1)


# ------------------------------------------- reference move generator
# Ditulis dari RULES.txt saja: capture wajib; lompatan berlanjut dengan
# bidak yang sama sampai tidak bisa; man maju saja (side 0 ke rank 8,
# side 1 ke rank 1); king 4 arah; crowning mengakhiri langkah; bidak
# yang dilompati langsung keluar dari papan.
def ref_gen_moves(pos32, side):
    """Semua langkah legal sebagai string, mis. ['c3d4', 'a3c5e7'].

    pos32: 32 huruf (b/B/w/W/.), side: 0 = black, 1 = white.
    """
    board = {}  # sq -> huruf
    for i, ch in enumerate(pos32):
        if ch != ".":
            board[i] = ch
    own = ("b", "B") if side == 0 else ("w", "W")
    foe = ("w", "W") if side == 0 else ("b", "B")
    fwd = 1 if side == 0 else -1  # arah maju man, dalam rank

    def rc(i):
        r, x = divmod(i, 4)
        return 2 * x + (r % 2), r

    def at(f, r):
        if 0 <= f < 8 and 0 <= r < 8 and (f + r) % 2 == 0:
            return r * 4 + (f - (r % 2)) // 2
        return -1

    def jumps_from(i, piece, brd):
        """Semua rangkaian capture lengkap dari bidak di i."""
        f, r = rc(i)
        is_king = piece.isupper()
        dirs = ((1, 1), (-1, 1), (1, -1), (-1, -1)) if is_king \
            else ((1, fwd), (-1, fwd))
        out = []
        for df, dr in dirs:
            mid = at(f + df, r + dr)
            land = at(f + 2 * df, r + 2 * dr)
            if mid < 0 or land < 0 or mid not in brd or brd[mid] not in foe:
                continue
            if land in brd:
                continue
            brd2 = dict(brd)
            del brd2[mid]
            del brd2[i]
            brd2[land] = piece
            far = 8 if side == 0 else 1
            if not is_king and (land // 4) + 1 == far:
                out.append([i, land])  # crowning: berhenti
            else:
                rest = jumps_from(land, piece, brd2)
                if rest:
                    out.extend([[i] + seq for seq in rest])
                else:
                    out.append([i, land])
        return out

    caps = []
    for i, piece in sorted(board.items()):
        if piece in own:
            caps.extend(jumps_from(i, piece, board))
    if caps:
        return ["".join(sq_name(s) for s in seq) for seq in caps]
    moves = []
    for i, piece in sorted(board.items()):
        if piece not in own:
            continue
        f, r = rc(i)
        is_king = piece.isupper()
        dirs = ((1, 1), (-1, 1), (1, -1), (-1, -1)) if is_king \
            else ((1, fwd), (-1, fwd))
        for df, dr in dirs:
            t = at(f + df, r + dr)
            if t >= 0 and t not in board:
                moves.append(sq_name(i) + sq_name(t))
    return moves


def rot180(b):
    """Rotasi 180 derajat + tukar sisi: (p0,p1,k0,k1) -> (p1',p0',k1',k0')."""
    def rev(v):
        r = 0
        for i in range(32):
            if (v >> i) & 1:
                r |= 1 << (31 - i)
        return r
    p0, p1, k0, k1 = b
    return (rev(p1), rev(p0), rev(k1), rev(k0))


# ------------------------------------------------------------- kerangka
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else " -- " + detail))
    if not cond:
        FAILS.append(name)


def eq(name, got, want):
    check(name, got == want, f"got {got}, want {want}")


# ------------------------------------------------------------------ tes
def test_start():
    b = E._START
    eq("T01 start eval side0 == 0", E.eval(b, 0), 0)
    eq("T01 start eval side1 == 0", E.eval(b, 1), 0)
    eq("T01 start moves side0 == 7", E._count_moves(b, 0), 7)
    eq("T01 start moves side1 == 7", E._count_moves(b, 1), 7)
    eq("T01 ref-gen start side0 == 7",
       len(ref_gen_moves(pos_of(b), 0)), 7)
    eq("T01 ref-gen start side1 == 7",
       len(ref_gen_moves(pos_of(b), 1)), 7)


def test_endgame_material_only():
    # king hitam d4 + man c3 vs man h8 + man g7: kedua sisi 2 bidak
    b = bb(p0=["c3"], p1=["h8", "g7"], k0=["d4"])
    eq("T02 endgame eval side0 == 200 (material saja)", E.eval(b, 0), 200)
    eq("T02 endgame eval side1 == -200", E.eval(b, 1), -200)
    c = E._components(b, E.DEFAULT, True)
    eq("T02 komponen non-material nol di endgame",
       (c["center"], c["back_rank"], c["rank"], c["mobility"]), (0, 0, 0, 0))
    eq("T02 varian3 endgame == 240 (king 340)", E.eval_with(b, 0, E.VARIANT_3), 240)


def test_components_cancel():
    # hitam: c3,e3,a1,b2 | putih: d6,f6,h8,g7 -- semua komponen saling hapus
    b = bb(p0=["c3", "e3", "a1", "b2"], p1=["d6", "f6", "h8", "g7"])
    c = E._components(b, E.DEFAULT, True)
    eq("T03 material 0", c["material"], 0)
    eq("T03 center 0 (2 lawan 2)", c["center"], 0)
    eq("T03 back_rank 0 (1 lawan 1)", c["back_rank"], 0)
    eq("T03 rank 0 (15 lawan 15)", c["rank"], 0)
    eq("T03 mobility 0 (5 lawan 5)", c["mobility"], 0)
    eq("T03 total 0", E.eval(b, 0), 0)


def test_asymmetric_hand():
    # hitam: c3,a1,b2,h2 | putih: h8,g7,b8,d8 -- dihitung tangan di bawah
    b = bb(p0=["c3", "a1", "b2", "h2"], p1=["h8", "g7", "b8", "d8"])
    c = E._components(b, E.DEFAULT, True)
    eq("T04 material 0", c["material"], 0)
    eq("T04 center +5 (c3 saja)", c["center"], 5)
    eq("T04 back_rank -20 (10 lawan 30)", c["back_rank"], -20)
    eq("T04 rank +9 (12 lawan 3)", c["rank"], 9)
    eq("T04 mobility -2 (4 lawan 6)", c["mobility"], -2)
    eq("T04 total -8", E.eval(b, 0), -8)
    eq("T04 antisimetri side1 == +8", E.eval(b, 1), 8)


def test_capture_counts():
    # hitam: c3,a1,b2,h2 | putih: d4,h8,g7,b8 -- hitam HARUS c3e5 (1 langkah)
    # putih: d4->e3 (c3 ditempati hitam, lompatan ke b2 terhalang),
    # g7->f6,h6, b8->a7,c7, h8 terhalang g7 -> 5 langkah
    b = bb(p0=["c3", "a1", "b2", "h2"], p1=["d4", "h8", "g7", "b8"])
    eq("T05 hitam moves == 1 (capture wajib)", E._count_moves(b, 0), 1)
    eq("T05 ref-gen hitam == ['c3e5']",
       ref_gen_moves(pos_of(b), 0), ["c3e5"])
    eq("T05 putih moves == 5", E._count_moves(b, 1), 5)
    eq("T05 ref-gen putih == 5", len(ref_gen_moves(pos_of(b), 1)), 5)
    c = E._components(b, E.DEFAULT, True)
    eq("T05 mobility -4 (1 lawan 5)", c["mobility"], -4)
    eq("T05 rank -3 (12 lawan 15)", c["rank"], -3)
    eq("T05 total -17", E.eval(b, 0), -17)


def test_multijump_choice():
    # hitam: a3,a1,b2,h2 | putih: b4,d6,b6,h8
    # a3 bisa a3c5e7 atau a3c5a7 -> 2 langkah
    b = bb(p0=["a3", "a1", "b2", "h2"], p1=["b4", "d6", "b6", "h8"])
    eq("T06 hitam moves == 2 (pilihan lanjutan)", E._count_moves(b, 0), 2)
    eq("T06 ref-gen hitam == {a3c5e7, a3c5a7}",
       set(ref_gen_moves(pos_of(b), 0)), {"a3c5e7", "a3c5a7"})
    eq("T06 putih moves == 6", E._count_moves(b, 1), 6)
    c = E._components(b, E.DEFAULT, True)
    eq("T06 mobility -4 (2 lawan 6)", c["mobility"], -4)
    eq("T06 rank -12 (12 lawan 24)", c["rank"], -12)
    eq("T06 total -21", E.eval(b, 0), -21)


def test_king():
    # king hitam d4 + man a1,b2,h2 vs man h8,g7,b8,d8
    b = bb(p0=["a1", "b2", "h2"], p1=["h8", "g7", "b8", "d8"], k0=["d4"])
    c = E._components(b, E.DEFAULT, True)
    eq("T07 material +200 (600 lawan 400)", c["material"], 200)
    eq("T07 center +5 (king d4)", c["center"], 5)
    eq("T07 back_rank -20", c["back_rank"], -20)
    eq("T07 rank +3 (6 lawan 3; king tanpa rank bonus)", c["rank"], 3)
    eq("T07 mobility +1 (7 lawan 6)", c["mobility"], 1)
    eq("T07 total +189", E.eval(b, 0), 189)
    eq("T07 varian3 total +229 (king 340)", E.eval_with(b, 0, E.VARIANT_3), 229)
    eq("T07 ref-gen king moves hitam == 7",
       len(ref_gen_moves(pos_of(b), 0)), 7)


def test_blocked_and_empty():
    # man hitam di rank 8 tidak bisa maju; tidak ada capture
    b = bb(p0=["b8", "d8", "f8", "h8"], p1=["a1", "c1", "e1", "g1"])
    eq("T08 hitam moves == 0 (terblokir rank 8)", E._count_moves(b, 0), 0)
    eq("T08 ref-gen hitam == []", ref_gen_moves(pos_of(b), 0), [])
    eq("T08 putih moves == 0 (terblokir rank 1)", E._count_moves(b, 1), 0)
    eq("T08 sisi tanpa bidak == 0",
       E._count_moves(bb(p0=["a1", "b2", "c3", "h2"]), 1), 0)


def test_symmetry_and_antisymmetry():
    cases = [
        E._START,
        bb(p0=["c3", "e3", "a1", "b2"], p1=["d6", "f6", "h8", "g7"]),
        bb(p0=["c3", "a1", "b2", "h2"], p1=["h8", "g7", "b8", "d8"]),
        bb(p0=["a3", "a1", "b2", "h2"], p1=["b4", "d6", "b6", "h8"]),
        bb(p0=["a1", "b2", "h2"], p1=["h8", "g7", "b8", "d8"], k0=["d4"]),
    ]
    for i, b in enumerate(cases):
        check(f"T09 antisimetri kasus {i}: eval(0)==-eval(1)",
              E.eval(b, 0) == -E.eval(b, 1),
              f"{E.eval(b, 0)} vs {E.eval(b, 1)}")
        rb = rot180(b)
        check(f"T09 rot180 kasus {i}: eval(P,0)==eval(rot,1)",
              E.eval(b, 0) == E.eval(rb, 1),
              f"{E.eval(b, 0)} vs {E.eval(rb, 1)}")


def test_quiescence():
    b = bb(p0=["c3", "a1", "b2", "h2"], p1=["h8", "g7", "b8", "d8"])
    c = E._components(b, E.DEFAULT, True)
    eq("T10 quiescence == eval - mobility",
       E.eval_quiescence(b, 0), E.eval(b, 0) - c["mobility"])
    eq("T10 quiescence == -6", E.eval_quiescence(b, 0), -6)
    be = bb(p0=["c3"], p1=["h8", "g7"], k0=["d4"])  # endgame
    eq("T10 quiescence endgame == eval (material saja)",
       E.eval_quiescence(be, 0), E.eval(be, 0))


def test_tables():
    ok = True
    for s in range(32):
        r, x = divmod(s, 4)
        f = 2 * x + (r % 2)
        for d, (df, dr) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
            def at(ff, rr):
                if 0 <= ff < 8 and 0 <= rr < 8 and (ff + rr) % 2 == 0:
                    return rr * 4 + (ff - (rr % 2)) // 2
                return -1
            if E._STEP[s][d] != at(f + df, r + dr):
                ok = False
            mid, land = E._JUMP[s][d]
            if (mid, land) != (at(f + df, r + dr), at(f + 2 * df, r + 2 * dr)):
                ok = False
    check("T11 tabel _STEP/_JUMP cocok rumus koordinat", ok)


def test_king_sensitivity():
    # king vs 3 man (endgame): DEFAULT 0, VARIANT_3 +40
    b = bb(k0=["d4"], p1=["a1", "b2", "c3"])
    eq("T12 DEFAULT king == 3 man (0)", E.eval(b, 0), 0)
    eq("T12 VARIANT_3 king > 3 man (+40)", E.eval_with(b, 0, E.VARIANT_3), 40)


def test_random_crosscheck(n=300, seed=20261201):
    rng = random.Random(seed)
    bad = 0
    for t in range(n):
        squares = rng.sample(range(32), rng.randint(0, 16))
        p0 = p1 = k0 = k1 = 0
        for s in squares:
            kind = rng.choice(("p0", "p1", "k0", "k1"))
            if kind == "p0":
                p0 |= 1 << s
            elif kind == "p1":
                p1 |= 1 << s
            elif kind == "k0":
                k0 |= 1 << s
            else:
                k1 |= 1 << s
        b = (p0, p1, k0, k1)
        pos = pos_of(b)
        for side in (0, 1):
            a = E._count_moves(b, side)
            c = len(ref_gen_moves(pos, side))
            if a != c:
                bad += 1
                if bad <= 3:
                    print(f"   mismatch t={t} side={side} pos={pos}: "
                          f"eval={a} ref={c}")
        if E.eval(b, 0) != -E.eval(b, 1):
            bad += 1
            print(f"   antisimetri gagal t={t} pos={pos}")
        if E.eval(b, 0) != E.eval(b, 0) or E.eval(b, 1) != E.eval(b, 1):
            bad += 1
        if E.eval_with(b, 0, E.VARIANT_3) != -E.eval_with(b, 1, E.VARIANT_3):
            bad += 1
            print(f"   antisimetri varian3 gagal t={t} pos={pos}")
    check(f"T13 crosscheck acak {n} posisi (counts+antisimetri+determinisme)",
          bad == 0, f"{bad} mismatch")


def main():
    test_start()
    test_endgame_material_only()
    test_components_cancel()
    test_asymmetric_hand()
    test_capture_counts()
    test_multijump_choice()
    test_king()
    test_blocked_and_empty()
    test_symmetry_and_antisymmetry()
    test_quiescence()
    test_tables()
    test_king_sensitivity()
    test_random_crosscheck()
    print()
    if FAILS:
        print(f"GAGAL: {len(FAILS)} tes: {FAILS}")
        return 1
    print("SEMUA TES PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
