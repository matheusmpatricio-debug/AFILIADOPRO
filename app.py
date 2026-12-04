#!/usr/bin/env python3
"""AfiliadoPro Web - Aplicação Flask principal."""
import os
import sqlite3
import secrets
import threading
import atexit
import logging
from datetime import datetime
from flask import Flask, render_template, jsonify, redirect, url_for, request
from flask_login import LoginManager, login_required, current_user

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Initialize Flask app
app = Flask(__name__)

# Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['DATABASE'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'database', 'afiliadopro.db')
app.config['WTF_CSRF_ENABLED'] = False  # We'll use custom CSRF

# Background scheduler state
_scheduler_thread = None
_scheduler_running = False


def start_background_scheduler():
    """Inicia o scheduler de background."""
    global _scheduler_thread, _scheduler_running

    if _scheduler_running:
        logger = __import__('logging').getLogger(__name__)
        logger.warning("Scheduler já está em execução")
        return

    try:
        from services.scheduler import start_scheduler
        import atexit

        _scheduler_thread = start_scheduler(poll_interval=30)

        # Register cleanup
        def cleanup_scheduler():
            from services.scheduler import stop_scheduler
            stop_scheduler()

        atexit.register(cleanup_scheduler)

        import logging
        logging.info("Scheduler de background iniciado via app")
    except Exception as e:
        import logging
        logging.error(f"Erro ao iniciar scheduler: {e}")

# CSRF token generation
_csrf_token = None

def generate_csrf_token():
    """Generate a CSRF token for the session."""
    global _csrf_token
    if _csrf_token is None:
        _csrf_token = secrets.token_hex(32)
    return _csrf_token


@app.context_processor
def csrf_token():
    """Make CSRF token available in templates."""
    return dict(csrf_token=lambda: generate_csrf_token())


# Template globals
@app.context_processor
def inject_globals():
    """Inject global variables into templates."""
    return {
        'now': datetime.now(),
        'app_name': 'AfiliadoPro'
    }


# Jinja2 datetime filter
@app.template_filter('datetimeformat')
def datetime_format(value, format='%d/%m/%Y %H:%M'):
    """Format datetime values for display."""
    if isinstance(value, str):
        try:
            from datetime import datetime as dt
            value = dt.fromisoformat(value.replace('Z', '+00:00').replace(' ', 'T'))
        except:
            return value
    if isinstance(value, datetime):
        return value.strftime(format)
    return value


# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Por favor, faça login para acessar esta página.'


class User:
    """User class for Flask-Login."""
    def __init__(self, user_dict):
        self.id = user_dict.get('id')
        self.username = user_dict.get('username')
        self.email = user_dict.get('email')
        self._is_authenticated = True

    def is_authenticated(self):
        return self._is_authenticated

    def is_active(self):
        return True

    def is_anonymous(self):
        return False

    def get_id(self):
        return str(self.id)

    def __repr__(self):
        return f'<User {self.username}>'


@login_manager.user_loader
def load_user(user_id):
    """Load user by ID for Flask-Login."""
    try:
        conn = sqlite3.connect(app.config['DATABASE'])
        conn.row_factory = sqlite3.Row
        cursor = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        conn.close()
        if user:
            return User(dict(user))
        return None
    except Exception:
        return None


# Register blueprints
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.products import products_bp
from routes.analytics import analytics_bp
from routes.notifications import notifications_bp
from routes.settings import settings_bp
from routes.comments import comments_bp
from routes.webhooks import webhooks_bp
from routes.artwork import artwork_bp
from routes.reels import reels_bp
from routes.posting import posting_bp

app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(products_bp)
app.register_blueprint(analytics_bp)
app.register_blueprint(notifications_bp)
app.register_blueprint(settings_bp)
app.register_blueprint(comments_bp)
app.register_blueprint(webhooks_bp)
app.register_blueprint(artwork_bp)
app.register_blueprint(reels_bp)
app.register_blueprint(posting_bp)


# Health check endpoint (no login required for SquareCloud monitoring)
@app.route('/health')
def health():
    """Health check endpoint for SquareCloud."""
    return jsonify({
        'status': 'ok',
        'version': '2.0.0-automated',
        'database': 'connected',
        'user': current_user.username if current_user.is_authenticated else None
    })


# Stats API endpoint for dashboard
@app.route('/stats')
@login_required
def stats():
    """Get stats for dashboard cards."""
    from routes.analytics import get_stats
    stats_data = get_stats()
    return jsonify({
        'products_count': stats_data.get('products_count', 0),
        'sales_count': stats_data.get('sales_count', 0),
        'total_revenue': stats_data.get('total_revenue', 0)
    })


# Home redirect
@app.route('/')
def index():
    """Redirect root to dashboard."""
    if current_user.is_authenticated:
        return render_template('dashboard/index.html')
    return render_template('auth/login.html')


# Error handlers
@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors."""
    return render_template('errors/404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors."""
    return render_template('errors/500.html'), 500


# Create database directory if needed
db_dir = os.path.dirname(app.config['DATABASE'])
if not os.path.exists(db_dir):
    os.makedirs(db_dir)

# Initialize database on startup using migrations
from core.migrations import run_migrations
import os

# Reset database if SCHEMA_RESET is set (for development/migration fixes)
if os.environ.get('SCHEMA_RESET') == '1':
    from core.migrations import reset_database
    reset_database(app.config['DATABASE'], verbose=True)
else:
    run_migrations(app.config['DATABASE'], verbose=True)

# Start background scheduler for Instagram automation
start_background_scheduler()


if __name__ == '__main__':
    # Run the app
    app.run(host='0.0.0.0', port=5000, debug=os.environ.get('FLASK_DEBUG', '0') == '1')