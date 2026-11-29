#!/bin/sh
set -eu
mkdir -p templates
cat > templates/products.html <<'SOURCE'
{% from "components/card.html" import card %}
<h1>{{ title }}</h1>
{% if promotion %}<aside class="promotion">{{ promotion }}</aside>{% endif %}
<ul>{% for product in products %}{{ card(product) }}{% endfor %}</ul>
SOURCE
mkdir -p templates/components
cat > templates/components/card.html <<'SOURCE'
{% macro card(product) %}<li data-sku="{{ product.sku }}">{{ product.name }}<button{% if product.stock <= 0 %} disabled{% endif %}>Buy</button></li>{% endmacro %}
SOURCE
