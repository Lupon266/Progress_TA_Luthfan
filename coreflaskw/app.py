from flask import Flask, render_template, request, redirect, send_file
import mysql.connector
from fpdf import FPDF
from datetime import datetime
import os

app = Flask(__name__)

# Koneksi Database
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="db_rawat_inap_luthfan"
)
cursor = db.cursor(dictionary=True)

# INDEX
@app.route("/")
def index():
    cursor.execute("""
        SELECT 
            t.id_transaksi_luthfan,
            p.nama_luthfan,
            k.kelas_luthfan AS status_kamar,
            r.tgl_masuk_luthfan,
            r.tgl_keluar_luthfan,
            t.total_biaya_luthfan,
            t.status_pembayaran_luthfan
        FROM transaksi_luthfan t
        JOIN pasien_luthfan p ON t.id_pasien_luthfan = p.id_pasien_luthfan
        LEFT JOIN rawat_inap_luthfan r ON t.id_rawat_luthfan = r.id_rawat_luthfan
        LEFT JOIN kamar_luthfan k ON r.id_kamar_luthfan = k.id_kamar_luthfan
    """)
    data = cursor.fetchall()
    return render_template("index_luthfan.html", data=data)

# TAMBAH TRANSAKSI
@app.route("/tambah", methods=["GET", "POST"])
def tambah():
    cursor.execute("SELECT id_pasien_luthfan, nama_luthfan FROM pasien_luthfan")
    pasien = cursor.fetchall()
    cursor.execute("""
        SELECT r.id_rawat_luthfan, r.id_pasien_luthfan, r.id_kamar_luthfan, 
               r.tgl_masuk_luthfan, r.tgl_keluar_luthfan, k.kelas_luthfan, k.status_kamar_luthfan
        FROM rawat_inap_luthfan r 
        JOIN kamar_luthfan k ON r.id_kamar_luthfan = k.id_kamar_luthfan
    """)
    rawat_inap = cursor.fetchall()

    if request.method == "POST":
        id_pasien = request.form["pasien"]

        # Jika tambah pasien baru
        if id_pasien == "tambah":
            nama_baru = request.form["nama_baru"]
            alamat_baru = request.form["alamat_baru"]
            kontak_baru = request.form["kontak_baru"]

            cursor.execute("""
                INSERT INTO pasien_luthfan (nama_luthfan, alamat_luthfan, kontak_luthfan)
                VALUES (%s, %s, %s)
            """, (nama_baru, alamat_baru, kontak_baru))
            db.commit()
            id_pasien = cursor.lastrowid

            # otomatis buat rawat inap baru untuk pasien ini
            cursor.execute("""
                INSERT INTO rawat_inap_luthfan (id_pasien_luthfan, id_kamar_luthfan, tgl_masuk_luthfan)
                VALUES (%s, NULL, %s)
            """, (id_pasien, datetime.now().date()))
            db.commit()

        id_rawat = request.form.get("rawat_inap")  # bisa kosong
        status = request.form["status"]
        tgl_masuk = request.form.get("tgl_masuk")
        tgl_keluar = request.form.get("tgl_keluar")

        total = 0

        if id_rawat:  # kalau pilih rawat inap
            cursor.execute("""
                UPDATE rawat_inap_luthfan SET
                    tgl_masuk_luthfan=%s,
                    tgl_keluar_luthfan=%s
                WHERE id_rawat_luthfan=%s
            """, (tgl_masuk, tgl_keluar if tgl_keluar else None, id_rawat))
            db.commit()

            cursor.execute("""
                SELECT tgl_masuk_luthfan, tgl_keluar_luthfan, id_kamar_luthfan 
                FROM rawat_inap_luthfan WHERE id_rawat_luthfan=%s
            """, (id_rawat,))
            rawat = cursor.fetchone()

            if rawat:
                masuk = datetime.strptime(str(rawat["tgl_masuk_luthfan"]), "%Y-%m-%d")
                keluar = datetime.strptime(str(rawat["tgl_keluar_luthfan"]), "%Y-%m-%d") if rawat["tgl_keluar_luthfan"] else masuk
                lama = max((keluar - masuk).days, 1)

                cursor.execute("SELECT harga_luthfan, status_kamar_luthfan FROM kamar_luthfan WHERE id_kamar_luthfan=%s", (rawat["id_kamar_luthfan"],))
                kamar = cursor.fetchone()

                if kamar and kamar["status_kamar_luthfan"] != "Terisi":
                    total = int(kamar["harga_luthfan"]) * lama
                else:
                    return "❌ Kamar sudah terisi!"

        # Insert transaksi (tanpa kolom tgl_luthfan, gunakan created_at otomatis)
        cursor.execute("""
            INSERT INTO transaksi_luthfan 
            (id_pasien_luthfan, id_rawat_luthfan, total_biaya_luthfan, status_pembayaran_luthfan)
            VALUES (%s, %s, %s, %s)
        """, (id_pasien, id_rawat if id_rawat else None, total, status))
        db.commit()
        return redirect("/")

    return render_template("form_luthfan.html", pasien=pasien, rawat_inap=rawat_inap)    

# EDIT TRANSAKSI
@app.route("/edit/<id>", methods=["GET", "POST"])
def edit(id):
    # Ambil data pasien
    cursor.execute("SELECT id_pasien_luthfan, nama_luthfan FROM pasien_luthfan")
    pasien = cursor.fetchall()

    # Ambil data rawat inap + kamar
    cursor.execute("""
        SELECT r.id_rawat_luthfan, r.id_pasien_luthfan, r.id_kamar_luthfan, 
               r.tgl_masuk_luthfan, r.tgl_keluar_luthfan, k.kelas_luthfan, k.status_kamar_luthfan
        FROM rawat_inap_luthfan r 
        JOIN kamar_luthfan k ON r.id_kamar_luthfan = k.id_kamar_luthfan
    """)
    rawat_inap = cursor.fetchall()

    if request.method == "POST":
        id_pasien = request.form["pasien"]
        id_rawat = request.form["rawat_inap"]
        tgl_masuk = request.form["tgl_masuk"]
        tgl_keluar = request.form["tgl_keluar"]
        status = request.form["status"]

        # Hitung lama rawat inap
        masuk = datetime.strptime(tgl_masuk, "%Y-%m-%d")
        keluar = datetime.strptime(tgl_keluar, "%Y-%m-%d")
        lama = (keluar - masuk).days

        # Ambil harga kamar
        cursor.execute("SELECT harga_luthfan, status_kamar_luthfan FROM kamar_luthfan WHERE id_kamar_luthfan=%s", (id_rawat,))
        kamar = cursor.fetchone()
        if kamar["status_kamar_luthfan"] == "Terisi":
            return "❌ Kamar sudah terisi!"

        total = int(kamar["harga_luthfan"]) * lama

        # Update transaksi (tanpa tgl_masuk/keluar)
        cursor.execute("""
            UPDATE transaksi_luthfan SET
                id_pasien_luthfan=%s,
                id_rawat_luthfan=%s,
                total_biaya_luthfan=%s,
                status_pembayaran_luthfan=%s
            WHERE id_transaksi_luthfan=%s
        """, (id_pasien, id_rawat, total, status, id))

        # Update tanggal masuk/keluar di tabel rawat inap
        cursor.execute("""
            UPDATE rawat_inap_luthfan SET
                tgl_masuk_luthfan=%s,
                tgl_keluar_luthfan=%s
            WHERE id_rawat_luthfan=%s
        """, (tgl_masuk, tgl_keluar, id_rawat))

        db.commit()
        return redirect("/")

    cursor.execute("SELECT * FROM transaksi_luthfan WHERE id_transaksi_luthfan=%s", (id,))
    data = cursor.fetchone()
    return render_template("update_luthfan.html", data=data, pasien=pasien, rawat_inap=rawat_inap)


# DELETE
@app.route("/hapus/<id>")
def hapus(id):
    cursor.execute("DELETE FROM transaksi_luthfan WHERE id_transaksi_luthfan=%s", (id,))
    db.commit()
    return redirect("/")

# DATA PASIEN
@app.route("/pasien")
def pasien():
    cursor.execute("SELECT * FROM pasien_luthfan")
    data = cursor.fetchall()
    return render_template("pasien_luthfan.html", pasien=data)

# CETAK PDF PASIEN
@app.route("/cetak_pasien")
def cetak_pasien():
    cursor.execute("SELECT id_pasien_luthfan, nama_luthfan FROM pasien_luthfan")
    data = cursor.fetchall()

    class PDF(FPDF):
        def header(self):
            self.set_font('DejaVu', '', 16)
            self.set_text_color(30, 64, 175)
            self.cell(0, 10, "Laporan Data Pasien", ln=True, align='C')
            self.ln(2)
            self.set_draw_color(30, 64, 175)
            self.set_line_width(1)
            self.line(10, self.get_y(), 200, self.get_y())
            self.ln(4)

        def footer(self):
            self.set_y(-15)
            self.set_font('DejaVu', '', 10)
            self.set_text_color(100, 100, 100)
            self.cell(0, 10, f'Halaman {self.page_no()}', align='C')

    pdf = PDF()
    # Tambahkan font SEBELUM add_page()
    pdf.add_font('DejaVu', '', os.path.join('fonts', 'DejaVuSans.ttf'), uni=True)
    pdf.set_font('DejaVu', '', 12)
    pdf.add_page()
    # Table header
    pdf.set_fill_color(30, 64, 175)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(40, 10, "ID Pasien", border=1, align='C', fill=True)
    pdf.cell(120, 10, "Nama Pasien", border=1, align='C', fill=True)
    pdf.ln()
    # Table body
    pdf.set_text_color(0, 0, 0)
    for row in data:
        pdf.cell(40, 10, str(row['id_pasien_luthfan']), border=1, align='C')
        pdf.cell(120, 10, row['nama_luthfan'], border=1)
        pdf.ln()
    pdf_path = "laporan_pasien.pdf"
    pdf.output(pdf_path)
    return send_file(pdf_path, as_attachment=True)

if __name__ == "__main__":
    app.run(debug=True)