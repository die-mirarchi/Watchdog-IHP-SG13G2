# Genera docs/Watchdog_SG13G2.pdf desde docs/Watchdog_SG13G2.md (Windows, Microsoft Edge en modo headless).
# Uso, desde la raíz del repo: tools\app\.venv\Scripts\python.exe docs\build_pdf.py     (necesita markdown-it-py)
import html, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from markdown_it import MarkdownIt

DOCS = Path(__file__).resolve().parent
MD, PDF = DOCS / 'Watchdog_SG13G2.md', DOCS / 'Watchdog_SG13G2.pdf'
EDGE = next((p for p in (Path(os.environ.get(v, '')) / 'Microsoft/Edge/Application/msedge.exe'
             for v in ('ProgramFiles(x86)', 'ProgramFiles')) if p.is_file()), None)
CSS = '''
@page{size:A4;margin:17mm 15mm 16mm;@bottom-center{content:counter(page);font:8.5pt "Segoe UI";color:#5c6670}}
@page:first{@bottom-center{content:""}}
body{font:9.6pt/1.45 "Segoe UI",Arial,sans-serif;color:#1d2329;margin:0}
h1,h2,h3{color:#0b4a68;line-height:1.2;break-after:avoid}
h1{font-size:17pt;border-bottom:1.5pt solid #0b6e99;padding-bottom:3pt;margin:20pt 0 8pt}
h1.cap{break-before:page;margin-top:0} h2{font-size:12.5pt;margin:15pt 0 5pt} h3{font-size:10.6pt;margin:11pt 0 4pt}
p,ul,ol{margin:5pt 0} li{margin:1.5pt 0} a{color:#0b6e99;text-decoration:none}
table{border-collapse:collapse;width:100%;font-size:8.3pt;line-height:1.32;margin:6pt 0 9pt}
th{background:#e2f0f7;text-align:left} th,td{border:.5pt solid #c9d3d9;padding:2.6pt 4.5pt;vertical-align:top}
tr{break-inside:avoid} thead{display:table-header-group}
code{font:8.2pt Consolas,monospace;background:#f1f3f4;padding:0 2pt;overflow-wrap:anywhere}
pre{background:#f1f3f4;border-left:2.5pt solid #0b6e99;padding:5pt 8pt;break-inside:avoid;white-space:pre-wrap;line-height:1.35}
pre code{background:none;padding:0;font-size:7.7pt}
blockquote{margin:7pt 0;padding:4pt 9pt;border-left:3pt solid #c77700;background:#fdf3dc;break-inside:avoid}
figure{margin:8pt 0 10pt;text-align:center;break-inside:avoid} figure img{max-width:100%;max-height:92mm}
figure img[src*="figuras/set"]{max-height:112mm}
figcaption{font-size:8.2pt;color:#5c6670;margin-top:2pt}
.toc{columns:2;column-gap:9mm;font-size:8.8pt} .toc div{break-inside:avoid;margin:1pt 0}
.toc .n1{font-weight:600;margin-top:5pt} .toc .n2{padding-left:9pt}
'''


def main():
    if EDGE is None:
        sys.exit('No se encontró Microsoft Edge.')
    body = MarkdownIt('commonmark').enable('table').render(MD.read_text(encoding='utf-8'))
    faltan = [s for s in re.findall(r'<img src="([^"]+)"', body) if not (DOCS / s).is_file()]
    if faltan:
        sys.exit('Faltan figuras: ' + ', '.join(faltan))
    body = re.sub(r'<p><img src="([^"]+)" alt="([^"]*)" ?/?></p>',
                  r'<figure><img src="\1" alt=""><figcaption>\2</figcaption></figure>', body)
    toc, n = [], 0

    def head(m):
        nonlocal n
        lvl, txt = int(m[1]), m[2]
        n += 1
        if n == 1:
            return f'<h1>{txt}</h1>'
        if lvl < 3:
            toc.append(f'<div class="n{lvl}"><a href="#s{n}">{txt}</a></div>')
        return f'<h{lvl} id="s{n}"{" class=cap" if lvl == 1 and not re.match(r"(8|11|12|13|14)\.", txt) else ""}>{txt}</h{lvl}>'
    body = re.sub(r'<h([123])>(.*?)</h\1>', head, body, flags=re.S)
    i = body.index('<h1 id=')
    body = body[:i] + '<h2>Contenido</h2><div class="toc">' + ''.join(toc) + '</div>' + body[i:]
    title = html.escape(MD.read_text(encoding='utf-8').splitlines()[0].lstrip('# '))
    tmp = Path(tempfile.mkdtemp())
    try:
        page = tmp / 'doc.html'
        page.write_text(f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><base href="{DOCS.as_uri()}/">'
                        f'<title>{title}</title><style>{CSS}</style></head><body>{body}</body></html>', encoding='utf-8')
        # los enlaces del índice son internos: con <base> hay que apuntarlos al propio archivo
        page.write_text(page.read_text(encoding='utf-8').replace('href="#', f'href="{page.as_uri()}#'), encoding='utf-8')
        out = tmp / 'doc.pdf'
        subprocess.run([str(EDGE), '--headless=new', '--disable-gpu', f'--user-data-dir={tmp / "edge"}',
                        '--no-pdf-header-footer', '--generate-pdf-document-outline', '--allow-file-access-from-files',
                        f'--print-to-pdf={out}', page.as_uri()], check=True, timeout=120, stderr=subprocess.DEVNULL)
        shutil.copyfile(out, PDF)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{PDF} ({PDF.stat().st_size / 1e6:.1f} MB)')


if __name__ == '__main__':
    main()
