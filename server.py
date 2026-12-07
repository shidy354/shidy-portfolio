import base64
import http.server
import json
import os
import re
import socketserver
import subprocess

PORT = 8080
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCRATCH_DIR = os.path.join(BASE_DIR, '.cache')
os.makedirs(SCRATCH_DIR, exist_ok=True)
CUTOUT_BIN = os.path.join(SCRATCH_DIR, 'cutout')
UPLOADS_PATH = os.path.join(BASE_DIR, 'uploads.json')
TEXT_EDITS_PATH = os.path.join(BASE_DIR, 'text_edits.json')


class AutoSaveHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

    def translate_custom_path(self):
        clean_path = self.path.split('?')[0].strip('/')
        query = ('?' + self.path.split('?', 1)[1]) if '?' in self.path else ''
        if clean_path in ('', 'index', 'index.html', 'v2'):
            self.path = '/v2-home.html' + query
        elif clean_path in ('work', 'v2/work'):
            self.path = '/v2-work.html' + query
        elif clean_path in ('about', 'v2/about'):
            self.path = '/v2-about.html' + query
        elif clean_path in ('contact', 'v2/contact'):
            self.path = '/v2-contact.html' + query
        elif clean_path.startswith(('project/', 'v2/')):
            self.path = '/v2-project.html' + query

    def do_GET(self):
        self.translate_custom_path()
        return super().do_GET()

    def do_HEAD(self):
        self.translate_custom_path()
        return super().do_HEAD()

    def do_POST(self):
        if self.path == '/api/cutout-hero':
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                payload = json.loads(body)
                data_url = payload.get('dataUrl', '')
                if not data_url or ',' not in data_url:
                    self.send_response(400)
                    self.end_headers()
                    return

                uploads_dir = os.path.join(BASE_DIR, 'assets', 'uploads')
                os.makedirs(uploads_dir, exist_ok=True)

                header, b64_data = data_url.split(',', 1)
                ext = '.png' if 'png' in header else ('.webp' if 'webp' in header else '.jpg')
                in_file = os.path.join(SCRATCH_DIR, 'hero_upload_input' + ext)
                out_file = os.path.join(uploads_dir, 'hero-cutout.png')
                raw_bytes = base64.b64decode(b64_data)
                with open(in_file, 'wb') as f:
                    f.write(raw_bytes)

                if os.path.exists(CUTOUT_BIN):
                    subprocess.run([CUTOUT_BIN, in_file, out_file], check=True)
                    scratch_out = os.path.join(SCRATCH_DIR, 'shidy_cutout.png')
                    with open(out_file, 'rb') as rf, open(scratch_out, 'wb') as wf:
                        wf.write(rf.read())
                else:
                    with open(out_file, 'wb') as f:
                        f.write(raw_bytes)

                cutout_url = '/assets/uploads/hero-cutout.png'

                uploads = {}
                if os.path.exists(UPLOADS_PATH):
                    try:
                        with open(UPLOADS_PATH, 'r', encoding='utf-8') as f:
                            uploads = json.load(f)
                    except Exception:
                        uploads = {}
                uploads['hero-cutout'] = cutout_url
                with open(UPLOADS_PATH, 'w', encoding='utf-8') as f:
                    json.dump(uploads, f, indent=2)

                for fname in ('v2-home.html', 'v2.html'):
                    fpath = os.path.join(BASE_DIR, fname)
                    if os.path.exists(fpath):
                        with open(fpath, 'r', encoding='utf-8') as f:
                            html = f.read()
                        new_html = re.sub(
                            r'(<img\b[^>]*data-upload-slot="hero-cutout"[^>]*>)',
                            lambda m: re.sub(r'(?<=\s)src="[^"]*"', lambda _: f'src="{cutout_url}"', m.group(1)),
                            html
                        )
                        with open(fpath, 'w', encoding='utf-8') as f:
                            f.write(new_html)

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'ok': True,
                    'cutout': cutout_url,
                    'cutoutDataUrl': cutout_url
                }).encode('utf-8'))
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))
        elif self.path == '/api/save-text':
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                payload = json.loads(body)
                page = payload.get('page', '')
                key = payload.get('key', '')
                text = payload.get('text', '')
                font_size = payload.get('fontSize', '')
                href = payload.get('href', None)

                page_file_map = {
                    'contact': ['v2-contact.html'],
                    'about': ['v2-about.html'],
                    'work': ['v2-work.html'],
                    'home': ['v2-home.html', 'v2.html'],
                    'v2': ['v2-home.html', 'v2.html'],
                    'project': ['v2-project.html']
                }
                target_files = page_file_map.get(page, [f'v2-{page}.html' if not page.endswith('.html') else page])

                for target_filename in target_files:
                    target_filepath = os.path.join(BASE_DIR, target_filename)
                    if os.path.exists(target_filepath):
                        with open(target_filepath, 'r', encoding='utf-8') as f:
                            html = f.read()

                        pat = re.compile(
                            r'(<(p|h1|h2|h3|h4|h5|h6|div|span)\\b[^>]*data-mq-text-key="' + re.escape(key) + r'"[^>]*>)(.*?)(</\\2>)',
                            flags=re.S
                        )
                        if pat.search(html):
                            def repl_text(m):
                                open_tag = m.group(1)
                                close_tag = m.group(4)
                                if font_size:
                                    clean_fs = str(font_size).strip()
                                    if not clean_fs.endswith('px'):
                                        clean_fs += 'px'
                                    if 'style="' in open_tag:
                                        open_tag = re.sub(
                                            r'style="([^"]*)"',
                                            lambda sm: f'style="{re.sub(r"--framer-font-size:[^;]+;?|font-size:[^;]+;?", "", sm.group(1)).strip()} font-size:{clean_fs} !important; --framer-font-size:{clean_fs} !important;"',
                                            open_tag
                                        )
                                    else:
                                        open_tag = open_tag.replace('>', f' style="font-size:{clean_fs} !important; --framer-font-size:{clean_fs} !important;">')
                                inner = text
                                if href is not None:
                                    clean_h = str(href).strip()
                                    if clean_h and clean_h.lower() not in ('hapus', 'reset', 'none', '#'):
                                        inner = f'<a href="{clean_h}" target="_blank" rel="noopener">{text}</a>'
                                return f'{open_tag}{inner}{close_tag}'

                            html = pat.sub(repl_text, html)
                            with open(target_filepath, 'w', encoding='utf-8') as f:
                                f.write(html)

                # Save persistent record to text_edits.json
                edits = {}
                if os.path.exists(TEXT_EDITS_PATH):
                    try:
                        with open(TEXT_EDITS_PATH, 'r', encoding='utf-8') as f:
                            edits = json.load(f)
                    except Exception:
                        edits = {}
                if 'v2_texts' not in edits:
                    edits['v2_texts'] = {}
                edits['v2_texts'][f'{page}_{key}'] = {'text': text, 'fontSize': font_size, 'href': href}
                with open(TEXT_EDITS_PATH, 'w', encoding='utf-8') as f:
                    json.dump(edits, f, ensure_ascii=False, indent=2)

                safe_json = json.dumps(edits.get('v2_texts', {}), ensure_ascii=False).replace('</script>', '<\\/script>')
                script_tag = f'<script id="mq-server-text-edits" type="application/json">{safe_json}</script>'
                script_pat = re.compile(r'<script id="mq-server-text-edits" type="application/json">.*?</script>', flags=re.S)
                for target_filename in target_files:
                    target_filepath = os.path.join(BASE_DIR, target_filename)
                    if os.path.exists(target_filepath):
                        with open(target_filepath, 'r', encoding='utf-8') as f:
                            html = f.read()
                        if script_pat.search(html):
                            html = script_pat.sub(lambda _: script_tag, html)
                        else:
                            html = html.replace('</body>', script_tag + '\n</body>')
                        with open(target_filepath, 'w', encoding='utf-8') as f:
                            f.write(html)

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"ok":true}')
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))

        elif self.path == '/api/save-socials':
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                payload = json.loads(body)
                page = payload.get('page', '')
                key = payload.get('key', '')
                sid = payload.get('sid', '')
                dx = int(payload.get('dx', 0))
                dy = int(payload.get('dy', 0))
                url = payload.get('url', '')

                page_file_map = {
                    'home': ['v2-home.html', 'v2.html'],
                    'contact': ['v2-contact.html'],
                    'v2': ['v2-home.html', 'v2.html'],
                    'project': ['v2-project.html'],
                    'about': ['v2-about.html'],
                    'work': ['v2-work.html']
                }
                target_files = page_file_map.get(page, ['v2-home.html', 'v2.html'])

                for target_filename in target_files:
                    target_filepath = os.path.join(BASE_DIR, target_filename)
                    if os.path.exists(target_filepath):
                        with open(target_filepath, 'r', encoding='utf-8') as f:
                            html = f.read()

                        match_id = sid or key.replace('social_label_', '').split('_')[0]
                        pat = re.compile(
                            r'(<div[^>]*class="[^"]*mq-social-pill[^"]*"[^>]*data-mq-social-id="' + re.escape(match_id) + r'"[^>]*>)(.*?)(</div>(?:\s*</a>)?)',
                            flags=re.S
                        )
                        if pat.search(html):
                            def repl_soc(m):
                                open_div = m.group(1)
                                inner = m.group(2)
                                end_div = m.group(3)
                                if 'style="' in open_div:
                                    open_div = re.sub(
                                        r'style="([^"]*)"',
                                        lambda sm: f'style="{re.sub(r"transform:[^;]+;?", "", sm.group(1)).strip()} transform:translate({dx}px, {dy}px);"',
                                        open_div
                                    )
                                else:
                                    open_div = open_div.replace('>', f' style="transform:translate({dx}px, {dy}px);">')
                                if url:
                                    inner = re.sub(r'href="[^"]*"', f'href="{url}"', inner)
                                return f'{open_div}{inner}{end_div}'

                            html = pat.sub(repl_soc, html)
                            with open(target_filepath, 'w', encoding='utf-8') as f:
                                f.write(html)

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"ok":true}')
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))

        elif self.path == '/api/delete-image':
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                payload = json.loads(body)
                page = payload.get('page', '')
                slot = payload.get('slot', '')
                img_key = payload.get('imgKey', '')
                default_src = payload.get('defaultSrc', '')

                uploads = {}
                if os.path.exists(UPLOADS_PATH):
                    try:
                        with open(UPLOADS_PATH, 'r', encoding='utf-8') as f:
                            uploads = json.load(f)
                    except Exception:
                        uploads = {}
                keys_to_del = {slot, f"{page}_{slot}", f"{page}_{img_key}", img_key}
                for k in keys_to_del:
                    if k and k in uploads:
                        del uploads[k]
                with open(UPLOADS_PATH, 'w', encoding='utf-8') as f:
                    json.dump(uploads, f, indent=2)

                page_file_map = {
                    'contact': ['v2-contact.html'],
                    'about': ['v2-about.html'],
                    'work': ['v2-work.html'],
                    'home': ['v2-home.html', 'v2.html'],
                    'v2': ['v2-home.html', 'v2.html'],
                    'project': ['v2-project.html']
                }
                target_files = page_file_map.get(page, [f'v2-{page}.html'])

                for target_filename in target_files:
                    target_filepath = os.path.join(BASE_DIR, target_filename)
                    if os.path.exists(target_filepath):
                        with open(target_filepath, 'r', encoding='utf-8') as f:
                            html = f.read()

                        def_src = default_src
                        replaced = False
                        if slot:
                            pat = re.compile(r'(<img[^>]*data-upload-slot="' + re.escape(slot) + r'"[^>]*>)', flags=re.S)
                            m = pat.search(html)
                            if m:
                                if not def_src:
                                    dm = re.search(r'data-default-src="([^"]+)"', m.group(1))
                                    if dm: def_src = dm.group(1)
                                if def_src:
                                    html = pat.sub(lambda sm: re.sub(r'(?<=\s)src="[^"]*"', f'src="{def_src}"', sm.group(1)), html)
                                    replaced = True
                        if not replaced and img_key:
                            pat = re.compile(r'(<img[^>]*data-mq-img-key="' + re.escape(img_key) + r'"[^>]*>)', flags=re.S)
                            m = pat.search(html)
                            if m:
                                if not def_src:
                                    dm = re.search(r'data-default-src="([^"]+)"', m.group(1))
                                    if dm: def_src = dm.group(1)
                                if def_src:
                                    html = pat.sub(lambda sm: re.sub(r'(?<=\s)src="[^"]*"', f'src="{def_src}"', sm.group(1)), html)
                                    replaced = True

                        if replaced:
                            with open(target_filepath, 'w', encoding='utf-8') as f:
                                f.write(html)

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"ok":true}')
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))

        elif self.path == '/api/save-image':
            try:
                length = int(self.headers.get('Content-Length', 0))
                body = self.rfile.read(length).decode('utf-8')
                payload = json.loads(body)
                page = payload.get('page', '')
                slot = payload.get('slot', '')
                img_key = payload.get('imgKey', '')
                data_url = payload.get('dataUrl', '')

                if not data_url or ',' not in data_url:
                    self.send_response(400)
                    self.end_headers()
                    return

                uploads_dir = os.path.join(BASE_DIR, 'assets', 'uploads')
                os.makedirs(uploads_dir, exist_ok=True)

                header, b64_data = data_url.split(',', 1)
                ext = '.png' if 'png' in header else ('.webp' if 'webp' in header else '.jpg')
                file_prefix = f"{page}_{slot or img_key or 'image'}"
                filename = f"{file_prefix}{ext}"
                file_path = os.path.join(uploads_dir, filename)
                raw_bytes = base64.b64decode(b64_data)
                with open(file_path, 'wb') as f:
                    f.write(raw_bytes)

                relative_url = f"/assets/uploads/{filename}"

                uploads = {}
                if os.path.exists(UPLOADS_PATH):
                    try:
                        with open(UPLOADS_PATH, 'r', encoding='utf-8') as f:
                            uploads = json.load(f)
                    except Exception:
                        uploads = {}
                key_name = slot or f"{page}_{img_key}"
                uploads[key_name] = relative_url
                if slot:
                    uploads[slot] = relative_url
                with open(UPLOADS_PATH, 'w', encoding='utf-8') as f:
                    json.dump(uploads, f, indent=2)

                page_file_map = {
                    'contact': ['v2-contact.html'],
                    'about': ['v2-about.html'],
                    'work': ['v2-work.html'],
                    'home': ['v2-home.html', 'v2.html'],
                    'v2': ['v2-home.html', 'v2.html'],
                    'project': ['v2-project.html']
                }
                target_files = page_file_map.get(page, [f"v2-{page}.html" if not page.endswith('.html') else page])

                for target_filename in target_files:
                    target_filepath = os.path.join(BASE_DIR, target_filename)
                    if os.path.exists(target_filepath):
                        with open(target_filepath, 'r', encoding='utf-8') as f:
                            html = f.read()

                        replaced = False
                        if slot:
                            pat = re.compile(r'(<img[^>]*data-upload-slot="' + re.escape(slot) + r'"[^>]*>)', flags=re.S)
                            if pat.search(html):
                                def repl_slot(m):
                                    t = m.group(1)
                                    t = re.sub(r'\s+srcset="[^"]*"', '', t)
                                    t = re.sub(r'(?<=\s)src="[^"]*"', f'src="{relative_url}"', t)
                                    return t
                                html = pat.sub(repl_slot, html)
                                replaced = True

                        if not replaced and img_key:
                            pat = re.compile(r'(<img[^>]*data-mq-img-key="' + re.escape(img_key) + r'"[^>]*>)', flags=re.S)
                            if pat.search(html):
                                def repl_key(m):
                                    t = m.group(1)
                                    t = re.sub(r'\s+srcset="[^"]*"', '', t)
                                    t = re.sub(r'(?<=\s)src="[^"]*"', f'src="{relative_url}"', t)
                                    return t
                                html = pat.sub(repl_key, html)
                                replaced = True

                        safe_up = json.dumps(uploads, ensure_ascii=False).replace('</script>', '<\\/script>')
                        up_tag = f'<script id="mq-server-uploads" type="application/json">{safe_up}</script>'
                        up_pat = re.compile(r'<script id="mq-server-uploads" type="application/json">.*?</script>', flags=re.S)
                        if up_pat.search(html):
                            html = up_pat.sub(lambda _: up_tag, html)
                        else:
                            html = html.replace('</body>', up_tag + '\n</body>')

                        with open(target_filepath, 'w', encoding='utf-8') as f:
                            f.write(html)

                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'ok': True, 'url': relative_url}).encode('utf-8'))
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()


if __name__ == '__main__':
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(('', PORT), AutoSaveHTTPRequestHandler) as httpd:
        print(f'Serving Shidy Portfolio with Auto-Save HTML at http://localhost:{PORT}')
        httpd.serve_forever()
