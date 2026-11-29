"""Inline stylesheet for the offline comparison report."""
CSS = """
:root{font-family:system-ui,-apple-system,sans-serif;color:#16243a;background:#f2f5fa;font-size:14px}
*{box-sizing:border-box}
body{margin:0}
header{background:#142841;color:white;padding:34px max(24px,calc((100vw - 1400px)/2))}
header h1{margin:8px 0;font-size:32px}
header p{color:#ccd9e9}
main{max-width:1450px;margin:auto;padding:24px}
h2{font-size:21px;margin-top:36px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.card{background:white;border:1px solid #dce4ee;border-radius:12px;padding:18px}
.card span{display:block;color:#52647e}
.card strong{display:block;font-size:28px;margin-top:8px}
section{background:white;border:1px solid #dce4ee;border-radius:12px;padding:20px;margin:18px 0}
.scroll{overflow:auto;max-width:100%}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:14px 12px;border-bottom:1px solid #e4eaf2;vertical-align:top;min-width:135px}
thead th{background:#edf2f8;font-size:12px;position:sticky;top:0}
tbody th{min-width:235px}
small{display:block;font-size:11px;font-weight:400;color:#62718a;margin-top:5px}
.pass{background:#e8f6ef}
.fail{background:#fff3df}
.chart-row span{overflow-wrap:anywhere}
.chart-row{display:grid;grid-template-columns:minmax(180px,1fr) 2fr 130px;gap:15px;align-items:center;margin:18px 0}
.track{height:14px;background:#eef2f8;border-radius:8px;overflow:hidden}
.bar{height:100%;background:#2776ae;border-radius:8px}
details{margin:12px 0}
summary{cursor:pointer;line-height:1.7}
.run{border-bottom:1px solid #e1e6ed;padding:12px}
.status{font-size:11px;color:#405a76}
code,pre{font-size:11px;overflow-wrap:anywhere;white-space:pre-wrap}
a{color:#166caa}
.note{color:#5c6d83;line-height:1.6}
.identity{font-size:11px;overflow-wrap:anywhere}
.empty{padding:28px;background:#fff3df}
@media(max-width:650px){main{padding:12px}
header{padding:22px 16px}
header h1{font-size:25px}
section{padding:12px}
.chart-row{grid-template-columns:1fr 1fr 90px;gap:8px;font-size:11px}
}

"""
