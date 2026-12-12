"""Single source of dashboard colors. Keep .streamlit/config.toml in sync with these values."""
from string import Template

COLORS = dict(
    bg='#ffffff', panel='#f4f6f2', card='#ffffff', border='#e1e6dc', rule='#eceee8',
    text='#293c30', muted='#6d806e', primary='#526b50', accent='#627b5a',
    highlight='#edf2e8', highlight_text='#304c38',
)

def css(template):
    """Fill $name color placeholders in a CSS/HTML template."""
    return Template(template).substitute(COLORS)
