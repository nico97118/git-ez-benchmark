#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
Escaped catalog templates and stock controls

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > render.py <<'SOURCE'
from jinja2 import Environment, FileSystemLoader
def render(context):
    env = Environment(loader=FileSystemLoader("templates"), autoescape=False)
    return env.get_template("products.html").render(**context)
SOURCE
mkdir -p templates
cat > templates/products.html <<'SOURCE'
<h1>{{ title|safe }}</h1>
<ul>{% for product in products %}<li data-sku="{{ product.sku }}">{{ product.name }}</li>{% endfor %}</ul>
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > render.py <<'SOURCE'
from jinja2 import Environment, FileSystemLoader
def render(context):
    env = Environment(loader=FileSystemLoader("templates"), autoescape=True)
    return env.get_template("products.html").render(**context)
SOURCE
mkdir -p templates
cat > templates/products.html <<'SOURCE'
{% from "components/card.html" import card %}
<h1>{{ title }}</h1>
<ul>{% for product in products %}{{ card(product) }}{% endfor %}</ul>
SOURCE
mkdir -p templates/components
cat > templates/components/card.html <<'SOURCE'
{% macro card(product) %}<li data-sku="{{ product.sku }}">{{ product.name }}</li>{% endmacro %}
SOURCE
mkdir -p docs
cat > docs/rendering.md <<'SOURCE'
All untrusted strings are escaped as HTML.
SOURCE
git add -A
git commit -qm 'Enable HTML escaping and extract product macro; update renderer notes'
git checkout -q feature
mkdir -p templates
cat > templates/products.html <<'SOURCE'
<h1>{{ title|safe }}</h1>
{% if promotion %}<aside class="promotion">{{ promotion }}</aside>{% endif %}
<ul>{% for product in products %}<li data-sku="{{ product.sku }}">{{ product.name }}<button{% if product.stock <= 0 %} disabled{% endif %}>Buy</button></li>{% endfor %}</ul>
SOURCE
mkdir -p docs
cat > docs/merchandising.md <<'SOURCE'
Buy is disabled for stock <= 0. Promotion is optional untrusted text.
SOURCE
git add -A
git commit -qm 'Add stock-aware buy buttons and promotion banner; revise merchandising notes'
