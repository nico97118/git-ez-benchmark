"""Standalone escaped HTML/SVG from the versioned comparison JSON; no LLM/CDN."""
import json
from html import escape
from .report_style import CSS
from urllib.parse import quote, urlsplit


def text(value):
    return escape(str(value), quote=True)


def number(value, digits=2):
    if value is None:
        return 'ND'
    return f'{value:,.{digits}f}' if digits else f'{value:,}'


def rate(metric):
    r = metric['rate']
    return ('ND' if r is None else f'{100*r:.1f}%') + f" <small>{metric['numerator']}/{metric['denominator']}</small>"


def service(config):
    host = urlsplit(config.get('endpoint') or '').hostname
    return 'OpenRouter' if host == 'openrouter.ai' else 'Ollama' if config['provider'] == 'ollama' else host or config['provider']


def metric(summary, key):
    m = summary['observability']['metrics'][key]
    stat = m['complete']['statistics']
    c = m['coverage']
    return (number(stat['median']) if stat else 'ND') + f" <small>n={c['complete']}/{m['denominator']} · partiel={c['partial']}</small>"


def chart(configs, value, unit):
    values = [value(c) for c in configs]
    maximum = max([v for v in values if v is not None] or [1]) or 1
    rows=[]
    for c,v in zip(configs,values):
        width=0 if v is None else 100*v/maximum
        rows.append(f'<div class="chart-row"><span>{text(c["model"])} <small>{c["id"][:8]}</small></span>'
                    f'<div class="track"><div class="bar" style="width:{width:.4f}%"></div></div>'
                    f'<strong>{number(v)} {text(unit) if v is not None else ""}</strong></div>')
    return ''.join(rows)


def overview_cards(document):
    configs=document['configurations']
    planned=sum(c['summary']['planned'] for c in configs)
    present=sum(c['summary']['completed'] for c in configs)
    passed=sum(c['summary']['outcomes']['SUCCESS'] for c in configs)
    cards=''.join(f'<div class="card"><span>{label}</span><strong>{value}</strong></div>' for label,value in [
        ('Modèles',document['model_count']),('Configurations',len(configs)),('Cas scénario/opération',len(document['cases'])),
        ('Exécutions présentes / prévues',f'{present} / {planned}'),('Réussites',f'{passed} / {planned}')])
    return cards


def summary_rows(configs):
    rows=[]
    for c in configs:
        s=c['summary']; m=s['observability']['metrics']['total_tokens']
        tokens=m['complete']['sum']; outcomes=' · '.join(f'{text(k)} : {v}' for k,v in s['outcomes'].items() if k!='SUCCESS' and v) or 'Aucun'
        params=text(json.dumps(c['settings'],ensure_ascii=False,sort_keys=True))
        rows.append(f'<tr><th scope="row">{text(c["model"])}<small>{text(service(c))} · configuration {c["id"][:8]}</small>'
                    f'<details><summary>Paramètres</summary><code>{params}</code></details></th>'
                    f'<td>{rate(s["end_to_end_success"])}</td><td>{rate(s["functional_success_among_evaluable"])}</td>'
                    f'<td>{s["completed"]}/{s["planned"]}<small>{s["missing"]} manquante(s)</small></td>'
                    f'<td>{metric(s,"wall_seconds")}</td><td>{number(tokens,0)}<small>n={m["coverage"]["complete"]}/{s["planned"]}</small></td>'
                    f'<td>{outcomes}</td></tr>')
    return ''.join(rows)


def column_headers(configs):
    return ''.join(f'<th scope="col">{text(c["model"])}<small>{text(service(c))} · {c["id"][:8]}</small></th>' for c in configs)


def case_rows(document):
    configs = document['configurations']
    matrix=[]
    for case in document['cases']:
        cells=[]
        for c in configs:
            s=next(x['summary'] for x in c['by_case'] if (x['scenario'],x['operation'])==(case['scenario'],case['operation']))
            status='pass' if s['outcomes']['SUCCESS']==s['planned'] and s['planned'] else 'fail'
            cells.append(f'<td class="{status}">{rate(s["end_to_end_success"])}<small>{s["missing"]} manquante(s)</small></td>')
        badge=' · contrôle sans conflit' if not case['conflict_expected'] else ''
        matrix.append(f'<tr><th scope="row">{text(case["scenario"])} / {text(case["operation"])}<small>Niveau {case["difficulty"]} · {text(case["language"])}{badge}</small></th>'+''.join(cells)+'</tr>')
    return ''.join(matrix)


def breakdown_tables(configs, heads):
    breakdowns=[]
    for field,title in [('by_difficulty','Difficulté'),('by_language','Langage'),('cohorts','Conflits et contrôles')]:
        keys=sorted({k for c in configs for k in c[field]})
        lines=[]
        for key in keys:
            label={'conflict_expected':'Conflit attendu','clean_controls':'Contrôle sans conflit'}.get(key,key)
            lines.append('<tr><th scope="row">'+text(label)+'</th>'+''.join('<td>'+rate(c[field][key]['end_to_end_success'])+'</td>' for c in configs)+'</tr>')
        breakdowns.append(f'<details><summary>{title}</summary><div class="scroll"><table><thead><tr><th>{title}</th>{heads}</tr></thead><tbody>'+''.join(lines)+'</tbody></table></div></details>')
    return ''.join(breakdowns)


def coverage_rows(configs):
    coverage=[]
    for key,label in [('wall_seconds','Durée externe'),('llm.model_calls','Appels de modèle observés'),('total_tokens','Tokens totaux'),('input_tokens','Tokens d’entrée'),('output_tokens','Tokens de sortie'),('reasoning_tokens','Tokens de raisonnement')]:
        coverage.append('<tr><th scope="row">'+label+'</th>'+''.join('<td>'+metric(c['summary'],key)+'</td>' for c in configs)+'</tr>')
    # Cost availability is reported explicitly rather than estimated from token counts.
    coverage.append('<tr><th scope="row">Coût observé</th>'+''.join('<td>'+number(c['summary']['metrics']['cost']['total_available'])+f'<small>n={c["summary"]["metrics"]["cost"]["available_runs"]}/{c["summary"]["planned"]}</small></td>' for c in configs)+'</tr>')
    return ''.join(coverage)


def run_details(document):
    configs = document['configurations']
    details=[]
    names={c['id']:c for c in configs}
    for run in document['runs']:
        c=names[run['configuration_id']]
        failures=''.join(f'<li><strong>{text(check["id"])}</strong> · {text(check["status"])} — {text(check.get("description",""))}<pre>{text(check.get("diagnostic",""))}</pre></li>' for check in run['failed_checks'])
        links=f'<a href="{quote(run["path"]+"/metadata.json",safe="/")}">Métadonnées JSON</a>'
        if run['repository']:
            links+=f' · dépôt Git : <code>{text(run["repository"])}</code>'
        diagnostics=''.join(f'<li>{text(d)}</li>' for d in run['diagnostics'])
        details.append(f'<details class="run"><summary><b>{text(c["model"])}</b> · {text(run["scenario"])} / {text(run["operation"])} · répétition {run["repetition"]} <span class="status">{text(run["status"])}</span></summary>'
                       f'<p>{text(service(c))} · configuration {c["id"][:8]} · {text(run["id"])}</p><ul>{diagnostics}{failures}</ul><p>{links}</p></details>')
    return ''.join(details)


def median(config, key, population="complete"):
    stat = config["summary"]["observability"]["metrics"][key][population]["statistics"]
    return stat["median"] if stat else None


def render(document):
    configs = document['configurations']
    cards = overview_cards(document)
    rows = summary_rows(configs)
    heads = column_headers(configs)
    matrix = case_rows(document)
    breakdowns = breakdown_tables(configs, heads)
    coverage = coverage_rows(configs)
    details = run_details(document)
    exclusions=''.join(f'<li>{text(c["campaign"])} : {text(c["reason"])} ({c["planned"]} prévues)</li>' for c in document['excluded_campaigns']) or '<li>Aucun lancement exclu.</li>'
    timings=chart(configs,lambda c:median(c,'wall_seconds'),'s')
    usage=chart(configs,lambda c:median(c,'total_tokens'),'tokens')
    successful=chart(configs,lambda c:(c['summary']['observability']['metrics']['wall_seconds']['successful_complete']['statistics'] or {}).get('median'),'s')
    variability=''.join(f'<tr><th scope="row">{text(c["model"])}<small>{c["id"][:8]}</small></th><td>{number((c["summary"]["resolution_seconds"] or {}).get("min"))}</td><td>{number((c["summary"]["resolution_seconds"] or {}).get("max"))}</td><td>{number((c["summary"]["resolution_seconds"] or {}).get("population_stddev"))}</td></tr>' for c in configs)
    return f'''<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><link rel="icon" href="data:,"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Comparatif des modèles — git-ez-benchmark</title>
<style>
{CSS}
</style></head><body><header><div>GIT-EZ-BENCHMARK</div><h1>Comparatif des modèles</h1><p>Même corpus · même binaire git-ez · mêmes limites d’exécution</p><div class="identity">git-ez : {text(document['executable']['version'])}<br>SHA-256 : {text(document['executable']['sha256'])}<br>Corpus : {text(document['corpus_id'])}</div></header>
<main><div class="cards">{cards}</div>
{'<p class="empty">Aucune campagne sur le corpus complet dans ce groupe. Les essais partiels restent consultables ci-dessous.</p>' if not configs else ''}
<h2>1. Synthèse des modèles</h2><section><div class="scroll"><table><thead><tr><th>Modèle / configuration</th><th>Réussite de bout en bout</th><th>Réussite fonctionnelle parmi les évaluables</th><th>Présentes / prévues</th><th>Durée médiane</th><th>Tokens totaux connus</th><th>Échecs</th></tr></thead><tbody>{rows}</tbody></table></div><p class="note">Les échecs et exécutions manquantes restent dans le dénominateur de bout en bout. Les métriques de consommation précisent leur couverture. ND = non disponible.</p></section>
<h2>2. Résultats par cas</h2><section><div class="scroll"><table><thead><tr><th>Scénario / opération</th>{heads}</tr></thead><tbody>{matrix}</tbody></table></div>{breakdowns}</section>
<h2>3. Temps et consommation</h2><section><h3>Durée médiane — toutes les résolutions observées</h3>{timings}<h3>Durée médiane — résolutions réussies uniquement</h3>{successful}<h3>Tokens médians — mesures complètes uniquement</h3>{usage}<p class="note">Ces distributions sont descriptives. Un échec rapide ne constitue pas un gain de performance. Les échantillons de succès peuvent couvrir des cas différents ; aucune supériorité statistique n’est déduite.</p><details><summary>Dispersion des durées (secondes)</summary><div class="scroll"><table><thead><tr><th>Modèle</th><th>Minimum</th><th>Maximum</th><th>Écart-type</th></tr></thead><tbody>{variability}</tbody></table></div></details><div class="scroll"><table><thead><tr><th>Médianes et couverture</th>{heads}</tr></thead><tbody>{coverage}</tbody></table></div></section>
<h2>4. Détail des exécutions et échecs</h2><section>{details or '<p>Aucun résultat admissible.</p>'}</section>
<section><details><summary>Provenance et lancements hors comparatif</summary><p>{len(document['campaigns'])} campagne(s) admissible(s). Les essais volontairement partiels ne contribuent pas aux KPI globaux.</p><ul>{exclusions}</ul><p><a href="report.json">Données complètes du rapport JSON</a></p></details><p class="note">Rapport généré à partir des données persistées, sans LLM. Aucun score pondéré. Un faible nombre de répétitions ne permet pas de conclusion statistique.</p></section></main></body></html>'''
