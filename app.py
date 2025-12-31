import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.sql import func
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'curiocasa_luxury_secret_key_2025' 

# --- KONFIGURASI ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/curiocasa_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads')

db = SQLAlchemy(app)

# --- MODELS ---

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Integer, default=0) 
    bio = db.Column(db.String(250), nullable=True)
    phone = db.Column(db.String(20), nullable=True) # Kolom untuk WhatsApp
    profile_pic = db.Column(db.String(100), nullable=True, default='default.png')
    artworks = db.relationship('Artwork', backref='author', lazy=True)

class Artwork(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    artist_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(50), nullable=True)
    image_file = db.Column(db.String(100), nullable=False)
    date_posted = db.Column(db.DateTime, default=func.now()) 
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    reviews = db.relationship('Review', backref='artwork', lazy=True, cascade="all, delete-orphan")
    likes = db.relationship('Like', backref='artwork', lazy=True, cascade="all, delete-orphan")

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    user_name = db.Column(db.String(80), default="Anonymous Guest")
    date_posted = db.Column(db.DateTime, default=func.now())
    artwork_id = db.Column(db.Integer, db.ForeignKey('artwork.id'), nullable=False)

class Like(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    artwork_id = db.Column(db.Integer, db.ForeignKey('artwork.id'), nullable=False)

# Inisialisasi DB
with app.app_context():
    db.create_all()

# --- ROUTES ---

@app.route('/')
def index():
    artworks = Artwork.query.order_by(Artwork.date_posted.desc()).all()
    
    # Ambil data user yang sedang login untuk foto profil di navbar
    current_user = None
    if 'user_id' in session:
        current_user = User.query.get(session['user_id'])
        
    return render_template('index.html', artworks=artworks, is_search=False, current_user=current_user)

@app.route('/artwork/<int:art_id>', methods=['GET', 'POST'])
def artwork_detail(art_id):
    art = Artwork.query.get_or_404(art_id)
    artist = User.query.get(art.user_id)
    
    if request.method == 'POST':
        rating = request.form.get('rating')
        comment = request.form.get('comment')
        
        new_review = Review(
            rating=int(rating),
            comment=comment,
            user_name=session.get('username', 'Anonymous Guest'),
            artwork_id=art.id
        )
        db.session.add(new_review)
        db.session.commit()
        flash("Kritik profesional Anda telah terkirim!", "success")
        return redirect(url_for('artwork_detail', art_id=art.id))
        
    return render_template('detail.html', artwork=art, artist=artist)

@app.route('/admin/dashboard')
def admin_dashboard():
    if not session.get('is_admin'):
        flash("Akses ditolak! Anda bukan admin.", "danger")
        return redirect(url_for('index'))
    all_artworks = Artwork.query.all()
    all_users = User.query.all()
    return render_template('admin_dashboard.html', artworks=all_artworks, users=all_users)

@app.route('/admin/delete_artwork/<int:art_id>', methods=['POST'])
def admin_delete_artwork(art_id):
    if not session.get('is_admin') and session.get('user_id') != Artwork.query.get(art_id).user_id:
        flash("Akses ditolak!", "danger")
        return redirect(url_for('index'))
    art = Artwork.query.get_or_404(art_id)
    db.session.delete(art)
    db.session.commit()
    flash(f"Karya berhasil dihapus.", "warning")
    return redirect(request.referrer or url_for('index'))

@app.route('/upload', methods=['GET', 'POST'])
def upload_artwork():
    if 'logged_in' not in session: 
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        file = request.files.get('image')
        if file:
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            
            new_art = Artwork(
                title=request.form.get('title'), 
                artist_name=session['username'], 
                image_file=filename, 
                category=request.form.get('category'), 
                description=request.form.get('description'), 
                user_id=session['user_id']
            )
            db.session.add(new_art)
            db.session.commit()
            flash("Masterpiece berhasil dipublikasikan!", "success")
            return redirect(url_for('index'))
            
    return render_template('upload.html')

@app.route('/like/<int:art_id>', methods=['POST'])
def like_artwork(art_id):
    if 'logged_in' not in session: return redirect(url_for('login'))
    exist = Like.query.filter_by(user_id=session['user_id'], artwork_id=art_id).first()
    if exist: 
        db.session.delete(exist)
    else: 
        db.session.add(Like(user_id=session['user_id'], artwork_id=art_id))
    db.session.commit()
    return redirect(request.referrer or url_for('index'))

@app.route('/profile/<artist_name>')
def profile(artist_name):
    user_data = User.query.filter_by(username=artist_name).first_or_404()
    user_artworks = Artwork.query.filter_by(user_id=user_data.id).all()
    
    total_likes = sum(len(art.likes) for art in user_artworks)
    total_reviews = sum(len(art.reviews) for art in user_artworks)
    
    return render_template('profile.html', 
                           user=user_data, 
                           artist_name=artist_name, 
                           artworks=user_artworks, 
                           total_likes=total_likes, 
                           total_reviews=total_reviews)

@app.route('/edit_profile', methods=['GET', 'POST'])
def edit_profile():
    if 'logged_in' not in session:
        flash("Silakan login terlebih dahulu.", "danger")
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    
    if request.method == 'POST':
        user.username = request.form.get('username')
        user.bio = request.form.get('bio')
        user.phone = request.form.get('phone') # Menyimpan nomor WA
        
        file = request.files.get('profile_pic')
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            user.profile_pic = filename
            
        db.session.commit()
        session['username'] = user.username
        flash("Profil berhasil diperbarui!", "success")
        return redirect(url_for('profile', artist_name=user.username))
        
    return render_template('edit_profile.html', user=user)

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/send_whatsapp', methods=['POST'])
def send_whatsapp():
    name = request.form.get('name')
    subject = request.form.get('subject')
    message = request.form.get('message')
    
    # Nomor Admin
    phone_number = "6285194070540" 
    
    text = (
        f"*Halo Admin Curiocasa!*%0A"
        f"Ada pesan baru dari pengunjung galeri:%0A%0A"
        f"*Nama:* {name}%0A"
        f"*Subjek:* {subject}%0A"
        f"*Pesan:* {message}"
    )
    
    wa_url = f"https://wa.me/{phone_number}?text={text}"
    return redirect(wa_url)

# --- AUTHENTICATION ---

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        hashed_pw = generate_password_hash(request.form.get('password'), method='pbkdf2:sha256')
        if User.query.filter_by(email=request.form.get('email')).first():
            flash("Email sudah terdaftar.", "danger")
            return redirect(url_for('signup'))
        
        new_user = User(
            username=request.form.get('name'), 
            email=request.form.get('email'), 
            password=hashed_pw,
            phone=request.form.get('phone'), # Input nomor WA saat daftar
            profile_pic='default.png'
        )
        db.session.add(new_user)
        db.session.commit()
        session.update({'logged_in': True, 'user_id': new_user.id, 'username': new_user.username, 'is_admin': False})
        return redirect(url_for('index'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form.get('email')).first()
        if user and check_password_hash(user.password, request.form.get('password')):
            session.update({'logged_in': True, 'user_id': user.id, 'username': user.username, 'is_admin': user.is_admin})
            flash(f"Selamat datang kembali, {user.username}!", "success")
            return redirect(url_for('index'))
        flash("Email atau password salah", "danger")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/search')
def search():
    query = request.args.get('q', '')
    if query:
        artworks = Artwork.query.filter(
            (Artwork.title.contains(query)) | 
            (Artwork.category.contains(query)) | 
            (Artwork.artist_name.contains(query))
        ).all()
    else:
        artworks = []
    return render_template('index.html', artworks=artworks, query=query, is_search=True)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)