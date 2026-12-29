"""CaloTrack - Kalkulator Defisit Kalori & Pencatat Makro Harian."""
import json
import math
import os
from functools import wraps

from flask import Flask, flash, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = "calotrack-kunci-rahasia-uas"  # wajib untuk session & flash

# File data disimpan di folder yang sama dengan app.py
FILE_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_kalori.json")
USERNAME, PASSWORD = "fabian", "Wakwaw133"  # akun statis
AKTIVITAS = {"1.2": "< 5.000 langkah", "1.375": "5.000-9.999 langkah", "1.55": ">= 10.000 langkah"}
WAKTU_MAKAN = ["Sarapan", "Makan Siang", "Makan Malam", "Camilan"]


# Membaca JSON; jika file belum ada atau rusak, pakai data kosong
def baca_data():
    try:
        with open(FILE_DATA, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"profil": None, "makanan": []}


# Menulis data ke JSON (file dibuat otomatis)
def simpan_data(data):
    with open(FILE_DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# Validasi angka: menolak teks kosong, huruf, nan/inf, dan di luar rentang
def ambil_angka(nama, minimum, maksimum):
    nilai = float(request.form.get(nama, "").strip().replace(",", "."))
    if not math.isfinite(nilai) or not minimum <= nilai <= maksimum:
        raise ValueError
    return nilai


# Decorator: halaman hanya bisa diakses setelah login
def wajib_login(fungsi):
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fungsi(*args, **kwargs)
    return pembungkus


# Halaman login: cek username & password, lalu simpan session
@app.route("/", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        if (request.form.get("username") == USERNAME
                and request.form.get("password") == PASSWORD):
            session["user"] = USERNAME
            return redirect(url_for("dashboard"))
        error = "Username atau password salah."
    return render_template("login.html", error=error)


# Logout: hapus session
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# Dashboard: hitung ringkasan harian lalu tampilkan
@app.route("/dashboard")
@wajib_login
def dashboard():
    data = baca_data()
    total_kalori = round(sum(m["kalori"] for m in data["makanan"]), 1)
    total_protein = round(sum(m["protein"] for m in data["makanan"]), 1)
    profil = data["profil"]
    sisa = round(profil["target_kalori"] - total_kalori, 1) if profil else None
    return render_template("dashboard.html", profil=profil, makanan=data["makanan"],
                           total_kalori=total_kalori, total_protein=total_protein,
                           sisa=sisa, aktivitas=AKTIVITAS, waktu_makan=WAKTU_MAKAN)


# Kalkulator: rumus Mifflin-St Jeor -> BMR, TDEE, target defisit, protein
@app.route("/hitung", methods=["POST"])
@wajib_login
def hitung():
    try:
        jenis_kelamin = request.form.get("jenis_kelamin")
        aktivitas = request.form.get("aktivitas")
        if jenis_kelamin not in ("Pria", "Wanita") or aktivitas not in AKTIVITAS:
            raise ValueError
        usia = int(ambil_angka("usia", 18, 80))
        berat = ambil_angka("berat", 30, 300)
        tinggi = ambil_angka("tinggi", 100, 250)
    except ValueError:
        flash("Data tidak valid. Usia 18-80, berat 30-300 kg, tinggi 100-250 cm.", "danger")
        return redirect(url_for("dashboard"))

    # BMR = 10*berat + 6.25*tinggi - 5*usia + (5 untuk pria, -161 untuk wanita)
    bmr = 10 * berat + 6.25 * tinggi - 5 * usia + (5 if jenis_kelamin == "Pria" else -161)
    tdee = bmr * float(aktivitas)
    data = baca_data()
    data["profil"] = {
        "jenis_kelamin": jenis_kelamin, "usia": usia, "berat": berat,
        "tinggi": tinggi, "aktivitas": aktivitas,
        "bmr": round(bmr), "tdee": round(tdee),
        "target_kalori": max(round(tdee - 400), 1200),  # batas minimal 1200 kkal
        "target_protein": round(1.8 * berat, 1),
    }
    simpan_data(data)
    flash("Target harian berhasil disimpan.", "success")
    return redirect(url_for("dashboard"))


# Menambah satu makanan ke riwayat
@app.route("/tambah", methods=["POST"])
@wajib_login
def tambah():
    try:
        waktu = request.form.get("waktu")
        nama = request.form.get("nama_makanan", "").strip()
        if waktu not in WAKTU_MAKAN or not nama:
            raise ValueError
        kalori = ambil_angka("kalori", 0, 10000)
        protein = ambil_angka("protein", 0, 1000)
    except ValueError:
        flash("Isi nama makanan, kalori (0-10000), dan protein (0-1000) dengan benar.", "danger")
        return redirect(url_for("dashboard"))

    data = baca_data()
    data["makanan"].append({"waktu": waktu, "nama": nama, "kalori": kalori, "protein": protein})
    simpan_data(data)
    flash("Makanan ditambahkan.", "success")
    return redirect(url_for("dashboard"))


# Menghapus satu makanan berdasarkan indeks (mulai dari 0)
@app.route("/hapus/<int:indeks>", methods=["POST"])
@wajib_login
def hapus(indeks):
    data = baca_data()
    if indeks < len(data["makanan"]):
        data["makanan"].pop(indeks)
        simpan_data(data)
        flash("Makanan dihapus.", "success")
    return redirect(url_for("dashboard"))


# Mengosongkan seluruh daftar makanan (profil tetap disimpan)
@app.route("/reset", methods=["POST"])
@wajib_login
def reset():
    data = baca_data()
    data["makanan"] = []
    simpan_data(data)
    flash("Daftar makanan hari ini dikosongkan.", "success")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)