from flask import Blueprint, render_template

info_bp = Blueprint('info', __name__)


@info_bp.route('/about')
def about():
    """About VeriShield platform and technology architecture."""
    return render_template('about.html')


@info_bp.route('/limitations')
def limitations():
    """Important Technical and Legal Limitations page."""
    return render_template('limitations.html')
