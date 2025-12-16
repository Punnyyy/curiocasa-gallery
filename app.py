import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'curiocasa_secret_key_123' # Ganti dengan key rahasia Anda

# Konfigurasi Database & Upload
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'gallery.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')

db = SQLAlchemy(app)

# --- MODELS ---

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(80), nullable=False)
    # Relasi: Satu pelukis memiliki banyak karya
    artworks = db.relationship('Artwork', backref='author', lazy=True)

class Artwork(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    artist_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True) # Tambahan baru
    category = db.Column(db.String(50), nullable=True) # Tambahan baru
    image_file = db.Column(db.String(100), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    reviews = db.relationship('Review', backref='artwork', lazy=True, cascade="all, delete-orphan")
    
class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    date_posted = db.Column(db.DateTime, default=datetime.utcnow)
    artwork_id = db.Column(db.Integer, db.ForeignKey('artwork.id'), nullable=False)

# Buat Database
with app.app_context():
    db.create_all()

# --- ROUTES ---

@app.route('/')
def index():
    artworks = Artwork.query.all()
    # Menghitung rata-rata rating untuk tiap artwork secara dinamis
    for art in artworks:
        if art.reviews:
            # Menghitung (Jumlah Bintang) / (Jumlah Review)
            art.avg_rating = round(sum(r.rating for r in art.reviews) / len(art.reviews), 1)
        else:
            art.avg_rating = 0
    return render_template('index.html', artworks=artworks, is_search=False)

@app.route('/search')
def search():
    query = request.args.get('q')
    if query:
        # Cari berdasarkan judul, nama pelukis, atau KATEGORI
        results = Artwork.query.filter(
            (Artwork.title.contains(query)) | 
            (Artwork.artist_name.contains(query)) |
            (Artwork.category.contains(query))
        ).all()
        
        for art in results:
            if art.reviews:
                art.avg_rating = round(sum(r.rating for r in art.reviews) / len(art.reviews), 1)
            else:
                art.avg_rating = 0
                
        return render_template('index.html', artworks=results, query=query, is_search=True)
    return redirect(url_for('index'))

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # 1. Cek duplikasi
        if User.query.filter_by(username=username).first():
            flash("Username sudah digunakan.", "danger")
            return render_template('signup.html')
        if User.query.filter_by(email=email).first():
            flash("Email sudah terdaftar.", "danger")
            return render_template('signup.html')
            
        # 2. ENKRIPSI PASSWORD (HASHING)
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
        
        # 3. SIMPAN HASHED PASSWORD, BUKAN PASSWORD ASLI
        new_user = User(username=username, email=email, password=hashed_password) # Perubahan di sini
        db.session.add(new_user)
        db.session.commit()
        
        # 4. OTOMATIS LOGIN
        session['logged_in'] = True
        session['user_id'] = new_user.id
        session['username'] = new_user.username
        
        flash(f"Selamat datang, {username}!", "success")
        return redirect(url_for('index'))
    
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Mencari user di database
        user = User.query.filter_by(email=email).first()
        
        # DEBUG: Print ke terminal untuk memastikan data masuk
        print(f"Login attempt: {email}")

        # Cek apakah user ada dan password (hash) cocok
        if user and check_password_hash(user.password, password):
            session['logged_in'] = True
            session['user_id'] = user.id
            session['username'] = user.username
            
            print("Login success! Redirecting...")
            return redirect(url_for('index')) # Ini yang membuat halaman pindah
        else:
            print("Login failed: Wrong email or password")
            flash('Email atau password salah!', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# --- PELUKIS ONLY (PROTECTED) ---
@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if 'logged_in' not in session:
        flash("Hanya pelukis yang bisa mengunggah.", "danger")
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        file = request.files.get('image')
        title = request.form.get('title')
        category = request.form.get('category') # Ambil kategori
        description = request.form.get('description') # Ambil deskripsi
        
        if file and title:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            new_art = Artwork(
                title=title, 
                artist_name=session['username'], 
                image_file=filename,
                category=category,
                description=description,
                user_id=session['user_id']
            )
            db.session.add(new_art)
            db.session.commit()
            return redirect(url_for('index'))
    return render_template('upload.html')


@app.route('/profile/<artist_name>')
def profile(artist_name):
    if 'logged_in' not in session or session['username'] != artist_name:
        flash("Anda tidak memiliki akses ke profil ini.", "danger")
        return redirect(url_for('index'))
        
    user_artworks = Artwork.query.filter_by(artist_name=artist_name).all()
    return render_template('profile.html', artist_name=artist_name, artworks=user_artworks)

@app.route('/delete/<int:art_id>', methods=['POST'])
def delete_artwork(art_id):
    art = Artwork.query.get_or_404(art_id)
    if 'user_id' in session and art.user_id == session['user_id']:
        db.session.delete(art)
        db.session.commit()
        flash("Karya dihapus.", "success")
    return redirect(url_for('profile', artist_name=session['username']))

# --- PUBLIC (RATING & KRITIK) ---

@app.route('/artwork/<int:art_id>', methods=['GET', 'POST'])
def artwork_detail(art_id):
    # 1. Ambil data artwork berdasarkan ID
    art = Artwork.query.get_or_404(art_id)
    
    # 2. Logika jika user menekan tombol "Kirim Kritik" (POST)
    if request.method == 'POST':
        rating = request.form.get('rating')
        comment = request.form.get('comment')  # Kita gunakan 'comment' agar sinkron dengan HTML
        
        if rating and comment:
            try:
                # Simpan kritik baru ke database
                new_review = Review(
                    rating=int(rating), 
                    comment=comment, 
                    artwork_id=art.id
                )
                db.session.add(new_review)
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                print(f"Error: {e}")
                
            # Setelah simpan, refresh halaman agar kritik muncul
            return redirect(url_for('artwork_detail', art_id=art.id))
            
    # 3. Logika jika user hanya melihat halaman (GET)
    return render_template('detail.html', artwork=art)
if __name__ == '__main__':
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    app.run(debug=True)