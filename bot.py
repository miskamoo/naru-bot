"""Bot Discord Polling Board ala WhatsApp. Jalankan: python bot.py"""
import asyncio
import collections
import re
import time

import discord
from discord import app_commands, ui
from discord.ext import tasks

import library as config
import database as db
from graph import buat_diagram

MAKS_OPSI = 10
HIJAU = discord.Color(0x25D366)
TANPA_MENTION = discord.AllowedMentions.none()
kunci = collections.defaultdict(asyncio.Lock)  # satu kunci per polling


def aman(teks):
    return discord.utils.escape_markdown(teks)


def baca_durasi(teks):
    """'30m', '2j', '1h 12j' -> detik. h=hari, j=jam, m=menit, d=detik."""
    teks = teks.lower().replace(" ", "")
    if not re.fullmatch(r"(\d+[hjmd])+", teks):
        return None
    satuan = {"h": 86400, "j": 3600, "m": 60, "d": 1}
    total = sum(int(n) * satuan[s] for n, s in re.findall(r"(\d+)([hjmd])", teks))
    return total if 10 <= total <= 365 * 86400 else None


def bar(nilai, total, panjang=14):
    isi = round(nilai / total * panjang) if total else 0
    persen = nilai / total * 100 if total else 0
    return f"`{'█' * isi}{'░' * (panjang - isi)}` {persen:.0f}%"


# ---------------- Papan polling ----------------
class Papan(ui.LayoutView):
    def __init__(self, poll, gambar=None):
        super().__init__(timeout=None)
        self.poll_id = poll["id"]
        selesai = bool(poll["closed"])
        jumlah = db.counts(poll["id"], len(poll["options"]))
        total = sum(jumlah)

        kotak = ui.Container(accent_color=discord.Color.greyple() if selesai else HIJAU)
        mode = "Boleh pilih lebih dari satu" if poll["multi"] else "Pilih satu"
        keterangan = "🔒 Polling selesai" if selesai else f"✅ {mode}"
        kotak.add_item(ui.TextDisplay(f"## 📊 {aman(poll['title'])}\n-# {keterangan}"))
        kotak.add_item(ui.Separator())

        for i, (nama, n) in enumerate(zip(poll["options"], jumlah)):
            teks = f"**{i + 1}. {aman(nama)}** — {n} suara\n{bar(n, total)}"
            if selesai:
                kotak.add_item(ui.TextDisplay(teks))
            else:
                tombol = ui.Button(label=str(i + 1), emoji="☑️", style=discord.ButtonStyle.secondary,
                                   custom_id=f"poll:{poll['id']}:v:{i}")
                tombol.callback = self.pilih(i)
                kotak.add_item(ui.Section(teks, accessory=tombol))

        if gambar:
            kotak.add_item(ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{gambar}")))

        kotak.add_item(ui.Separator())
        akhir = poll["ends_at"]
        waktu = f"Berakhir <t:{akhir}:f>" if selesai else f"Berakhir <t:{akhir}:R>"
        kotak.add_item(ui.TextDisplay(
            f"-# {waktu} • {db.voter_count(poll['id'])} pemilih • dibuat oleh <@{poll['creator_id']}>"))

        baris = ui.ActionRow()
        daftar = []
        if poll["comments"]:
            if not selesai:
                daftar.append(("Tulis Pendapat", "✍️", "tulis", self.tulis))
            daftar.append(("Lihat Pendapat", "💬", "lihat", self.lihat))
        if not selesai:
            daftar.append(("Akhiri", "⏹️", "akhiri", self.akhiri))
        for label, emoji, kode, fungsi in daftar:
            tombol = ui.Button(label=label, emoji=emoji, custom_id=f"poll:{poll['id']}:{kode}",
                               style=discord.ButtonStyle.primary)
            tombol.callback = fungsi
            baris.add_item(tombol)
        if daftar:
            kotak.add_item(baris)
        self.add_item(kotak)

    async def masih_buka(self, interaction):
        poll = db.get_poll(self.poll_id)
        if poll and not poll["closed"] and time.time() < poll["ends_at"]:
            return poll
        await interaction.response.send_message("⏰ Polling ini sudah berakhir.", ephemeral=True)
        return None

    def pilih(self, nomor):
        async def callback(interaction: discord.Interaction):
            async with kunci[self.poll_id]:
                poll = await self.masih_buka(interaction)
                if poll is None:
                    return
                dipilih = db.toggle_vote(poll["id"], interaction.user.id, nomor, poll["multi"])
                await interaction.response.edit_message(view=Papan(poll), allowed_mentions=TANPA_MENTION)
            info = "✅ Kamu memilih" if dipilih else "↩️ Kamu membatalkan"
            info += f" **{aman(poll['options'][nomor])}**."
            if dipilih and poll["comments"]:
                info += "\nMau berkomentar? Klik **✍️ Tulis Pendapat**."
            await interaction.followup.send(info, ephemeral=True, allowed_mentions=TANPA_MENTION)
        return callback

    async def tulis(self, interaction: discord.Interaction):
        poll = await self.masih_buka(interaction)
        if poll is None:
            return
        pilihan = db.user_options(poll["id"], interaction.user.id)
        if not pilihan:
            await interaction.response.send_message("Pilih salah satu opsi dulu, ya.", ephemeral=True)
            return
        await interaction.response.send_modal(FormPendapat(poll, pilihan))

    async def lihat(self, interaction: discord.Interaction):
        poll = db.get_poll(self.poll_id)
        komentar = db.get_comments(self.poll_id)
        if poll is None or not komentar:
            await interaction.response.send_message("Belum ada pendapat.", ephemeral=True)
            return
        halaman = [""]
        for k in komentar:
            blok = (f"**{aman(poll['options'][k['option']])}** — <@{k['user_id']}>\n"
                    f"> {aman(k['comment']).replace(chr(10), ' ')}\n\n")
            if len(halaman[-1]) + len(blok) > 3500:
                halaman.append("")
            halaman[-1] += blok
        await interaction.response.send_message(
            view=HalamanPendapat(halaman), ephemeral=True, allowed_mentions=TANPA_MENTION)

    async def akhiri(self, interaction: discord.Interaction):
        poll = await self.masih_buka(interaction)
        if poll is None:
            return
        if interaction.user.id != poll["creator_id"] and not interaction.permissions.manage_messages:
            await interaction.response.send_message(
                "Hanya pembuat polling atau moderator yang bisa mengakhiri.", ephemeral=True)
            return
        await interaction.response.defer()
        await tutup_polling(poll["id"])


class FormPendapat(ui.Modal, title="Tulis Pendapat"):
    def __init__(self, poll, pilihan):
        super().__init__()
        self.poll_id = poll["id"]
        self.pilihan = pilihan
        self.menu = None
        if len(pilihan) > 1:
            self.menu = ui.Select(options=[
                discord.SelectOption(label=poll["options"][i], value=str(i)) for i in pilihan])
            self.add_item(ui.Label(text="Komentari opsi", component=self.menu))
        self.isi = ui.TextInput(style=discord.TextStyle.paragraph, max_length=300)
        self.add_item(ui.Label(text="Pendapatmu", component=self.isi))

    async def on_submit(self, interaction: discord.Interaction):
        poll = db.get_poll(self.poll_id)
        if not poll or poll["closed"] or time.time() >= poll["ends_at"]:
            await interaction.response.send_message("⏰ Polling ini sudah berakhir.", ephemeral=True)
            return
        nomor = int(self.menu.values[0]) if self.menu else self.pilihan[0]
        if nomor not in db.user_options(self.poll_id, interaction.user.id):
            await interaction.response.send_message("Kamu sudah membatalkan pilihan itu.", ephemeral=True)
            return
        db.set_comment(self.poll_id, interaction.user.id, nomor, self.isi.value)
        await interaction.response.send_message("💬 Pendapatmu tersimpan.", ephemeral=True)


class HalamanPendapat(ui.LayoutView):
    def __init__(self, halaman, nomor=0):
        super().__init__(timeout=300)
        self.add_item(ui.TextDisplay(halaman[nomor] + f"-# Halaman {nomor + 1}/{len(halaman)}"))
        if len(halaman) > 1:
            baris = ui.ActionRow()
            for label, tujuan in (("◀", nomor - 1), ("▶", nomor + 1)):
                tombol = ui.Button(label=label, disabled=not 0 <= tujuan < len(halaman))
                tombol.callback = self.pindah(halaman, tujuan)
                baris.add_item(tombol)
            self.add_item(baris)

    def pindah(self, halaman, tujuan):
        async def callback(interaction: discord.Interaction):
            await interaction.response.edit_message(
                view=HalamanPendapat(halaman, tujuan), allowed_mentions=TANPA_MENTION)
        return callback


# ---------------- Form pembuatan ----------------
def ya_tidak():
    return [discord.SelectOption(label="Ya", value="1"), discord.SelectOption(label="Tidak", value="0")]


class FormPolling(ui.Modal, title="Buat Polling"):
    def __init__(self):
        super().__init__()
        self.judul = ui.TextInput(max_length=200)
        self.opsi = ui.TextInput(style=discord.TextStyle.paragraph, max_length=900,
                                 placeholder="Bisa\nTidak Bisa\nSedang Sakit")
        self.durasi = ui.TextInput(max_length=20)
        self.komentar = ui.Select(options=ya_tidak())
        self.multi = ui.Select(options=ya_tidak())
        self.add_item(ui.Label(text="Judul polling", component=self.judul))
        self.add_item(ui.Label(text="Pilihan (2-10, satu per baris)", component=self.opsi))
        self.add_item(ui.Label(text="Lama polling", component=self.durasi,
                               description="m=menit, j=jam, h=hari. Contoh: 30m, 2j, 1h12j"))
        self.add_item(ui.Label(text="Izinkan peserta berkomentar?", component=self.komentar))
        self.add_item(ui.Label(text="Boleh memilih lebih dari satu?", component=self.multi))

    async def on_submit(self, interaction: discord.Interaction):
        opsi = [o.strip() for o in self.opsi.value.splitlines() if o.strip()]
        detik = baca_durasi(self.durasi.value)
        judul = self.judul.value.strip()

        galat = None
        if not judul:
            galat = "Judul tidak boleh kosong."
        elif not 2 <= len(opsi) <= MAKS_OPSI:
            galat = f"Jumlah pilihan harus 2 sampai {MAKS_OPSI}."
        elif any(len(o) > 80 for o in opsi):
            galat = "Setiap pilihan maksimal 80 karakter."
        elif len({o.lower() for o in opsi}) != len(opsi):
            galat = "Ada pilihan yang sama."
        elif detik is None:
            galat = "Durasi tidak valid. Contoh: 30m, 2j, 1h12j (10 detik - 365 hari)."
        if galat or detik is None:
            isian = "\n".join(opsi)
            await interaction.response.send_message(
                f"❌ {galat}\nSalin pilihanmu lalu ulangi `/polling`:\n```\n{isian[:1500]}\n```",
                ephemeral=True)
            return

        channel = interaction.channel
        if not isinstance(channel, discord.abc.Messageable):
            await interaction.response.send_message("❌ Tidak bisa dipakai di channel ini.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        poll_id = db.create_poll(
            interaction.guild_id, interaction.channel_id, interaction.user.id, judul, opsi,
            int(time.time()) + detik,
            self.multi.values[0] == "1",
            self.komentar.values[0] == "1")
        try:
            pesan = await channel.send(
                view=Papan(db.get_poll(poll_id)), allowed_mentions=TANPA_MENTION)
        except discord.HTTPException:
            db.delete_poll(poll_id)
            await interaction.followup.send("❌ Bot tidak bisa mengirim pesan di channel ini.", ephemeral=True)
            return
        db.set_message(poll_id, pesan.id)
        await interaction.followup.send("✅ Polling berhasil dibuat.", ephemeral=True)


# ---------------- Penutupan ----------------
async def tutup_polling(poll_id):
    async with kunci[poll_id]:
        poll = db.get_poll(poll_id)
        if not poll or poll["closed"]:
            return
        db.close_poll(poll_id)  # suara langsung dikunci
        poll["closed"] = 1
        poll["ends_at"] = min(poll["ends_at"], int(time.time()))
        jumlah = db.counts(poll_id, len(poll["options"]))
        gambar = await asyncio.to_thread(buat_diagram, poll["title"], poll["options"], jumlah)
        nama = f"hasil_{poll_id}.png"
        try:
            channel = client.get_channel(poll["channel_id"]) or await client.fetch_channel(poll["channel_id"])
            if not isinstance(channel, (discord.TextChannel, discord.Thread,
                                        discord.VoiceChannel, discord.StageChannel)):
                return
            await channel.get_partial_message(poll["message_id"]).edit(
                view=Papan(poll, gambar=nama),
                attachments=[discord.File(gambar, filename=nama)],
                allowed_mentions=TANPA_MENTION)
        except discord.HTTPException as e:
            print(f"Gagal memperbarui polling {poll_id}: {e}")


class BotPolling(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        # Aktifkan kembali tombol polling lama setelah restart
        for poll_id in db.all_poll_ids():
            poll = db.get_poll(poll_id)
            if poll is None:
                continue
            self.add_view(Papan(poll), message_id=poll["message_id"])
        guild_id = config.GUILD_ID
        if guild_id:  # sinkron ke satu server: perintah langsung muncul
            guild = discord.Object(int(guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()
        cek_waktu.start()


client = BotPolling()


@client.tree.command(name="polling", description="Buat polling baru")
@app_commands.guild_only()
async def polling(interaction: discord.Interaction):
    await interaction.response.send_modal(FormPolling())


@tasks.loop(seconds=5)
async def cek_waktu():
    for poll_id in db.expired_poll_ids(int(time.time())):
        try:
            await tutup_polling(poll_id)
        except Exception as e:  # satu polling gagal tidak menghentikan loop
            print(f"Galat saat menutup polling {poll_id}: {e}")


@cek_waktu.before_loop
async def tunggu_siap():
    await client.wait_until_ready()


if __name__ == "__main__":
    if not config.DISCORD_TOKEN:
        raise SystemExit("DISCORD_TOKEN belum diisi di file token.env")
    client.run(config.DISCORD_TOKEN)
