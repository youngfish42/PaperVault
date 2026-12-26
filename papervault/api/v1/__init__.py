"""v1 API blueprints."""

from .ai import bp as ai_bp
from .confs import bp as confs_bp
from .health import bp as health_bp
from .papers import bp as papers_bp
from .publications import bp as publications_bp, page_bp as publication_pages_bp
from .saved_queries import bp as saved_queries_bp
from .suggest import bp as suggest_bp
from .auth import bp as auth_bp
from .admin import bp as admin_bp

__all__ = ["health_bp", "confs_bp", "papers_bp", "publications_bp", "publication_pages_bp", "suggest_bp", "ai_bp", "auth_bp", "admin_bp", "saved_queries_bp"]


def register_blueprints(app):
    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(confs_bp, url_prefix="/api/v1")
    app.register_blueprint(papers_bp, url_prefix="/api/v1")
    app.register_blueprint(publications_bp, url_prefix="/api/v1")
    app.register_blueprint(publication_pages_bp)
    app.register_blueprint(suggest_bp, url_prefix="/api/v1")
    app.register_blueprint(ai_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1")
    app.register_blueprint(admin_bp, url_prefix="/api/v1")
    app.register_blueprint(saved_queries_bp, url_prefix="/api/v1")
