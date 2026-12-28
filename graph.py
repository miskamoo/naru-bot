"""Membuat diagram batang hasil akhir polling."""
import io
import textwrap

from matplotlib.figure import Figure  # tanpa pyplot agar aman dijalankan di thread


def buat_diagram(judul, opsi, jumlah):
    total = sum(jumlah)
    persen = [n / total * 100 if total else 0 for n in jumlah]

    fig = Figure(figsize=(max(7, len(opsi) * 1.1), 5), dpi=130)
    ax = fig.subplots()
    posisi = range(len(opsi))
    batang = ax.bar(posisi, persen, color="#4F81BD", width=0.5)
    ax.bar_label(batang, labels=[f"{p:.1f}%\n({n})" for p, n in zip(persen, jumlah)], padding=3)

    # parse_math=False: tanda $ dari pengguna tidak dianggap rumus
    ax.set_xticks(posisi, [textwrap.fill(o, 12) for o in opsi], fontsize=8, parse_math=False)
    ax.set_title(textwrap.fill(judul, 55), fontweight="bold", parse_math=False)
    ax.set_ylabel("Persentase suara")
    ax.set_ylim(0, 115)
    ax.set_yticks(range(0, 101, 20))
    ax.grid(axis="y", alpha=0.4)
    ax.set_axisbelow(True)
    fig.tight_layout()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    buffer.seek(0)
    return buffer
