#!/usr/bin/env python3
"""
Builds the 100% authentic Multi-Page Margot Quinn portfolio (/, /work, /about, /contact, /project/:slug)
directly from the 5 original Margot Quinn Framer HTML pages:
- margot_raw.html     -> v2-home.html (& v2.html)
- margot_work.html    -> v2-work.html
- margot_about.html   -> v2-about.html
- margot_contact.html -> v2-contact.html
- margot_project.html -> v2-project.html
"""
import json
import os
import re
import base64

SCRATCH_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE_DIR = os.path.dirname(SCRATCH_DIR)

uploads = {}
opt_uploads_path = os.path.join(SCRATCH_DIR, "optimized_uploads.json")
if os.path.exists(opt_uploads_path):
    with open(opt_uploads_path, "r", encoding="utf-8") as f:
        uploads = json.load(f)

workspace_uploads_path = os.path.join(WORKSPACE_DIR, "uploads.json")
if os.path.exists(workspace_uploads_path):
    try:
        with open(workspace_uploads_path, "r", encoding="utf-8") as f:
            w_uploads = json.load(f)
            uploads.update(w_uploads)
    except Exception as e:
        print("Could not load workspace uploads:", e)

workspace_text_edits_path = os.path.join(WORKSPACE_DIR, "text_edits.json")
v2_saved_texts = {}
if os.path.exists(workspace_text_edits_path):
    try:
        with open(workspace_text_edits_path, "r", encoding="utf-8") as f:
            t_data = json.load(f)
            v2_saved_texts = t_data.get("v2_texts", {})
    except Exception as e:
        print("Could not load workspace text_edits:", e)

modal_images = {}
opt_modals_path = os.path.join(SCRATCH_DIR, "optimized_modals.json")
ws_modals_path = os.path.join(WORKSPACE_DIR, "modal_images.json")
if os.path.exists(opt_modals_path):
    with open(opt_modals_path, "r", encoding="utf-8") as f:
        modal_images = json.load(f)
elif os.path.exists(ws_modals_path):
    with open(ws_modals_path, "r", encoding="utf-8") as f:
        modal_images = json.load(f)

# Ensure /assets/uploads/hero-cutout.png is saved on disk so v2-home.html uses a fast static URL
uploads_dir = os.path.join(WORKSPACE_DIR, "assets", "uploads")
os.makedirs(uploads_dir, exist_ok=True)
hero_cutout_disk_path = os.path.join(uploads_dir, "hero-cutout.png")
if not os.path.exists(hero_cutout_disk_path) and os.path.exists(os.path.join(SCRATCH_DIR, "shidy_cutout.png")):
    with open(os.path.join(SCRATCH_DIR, "shidy_cutout.png"), "rb") as rf, open(hero_cutout_disk_path, "wb") as wf:
        wf.write(rf.read())
cutout_url = uploads.get("hero-cutout") or "/assets/uploads/hero-cutout.png"
if str(cutout_url).startswith("data:"):
    cutout_url = "/assets/uploads/hero-cutout.png"


def tag_static_keys(html, page_key=None):
    """Deterministically stamps data-mq-text-key and data-mq-img-key onto HTML before writing to disk, and applies saved text edits."""
    non_social_idx = 0
    def repl_p(m):
        nonlocal non_social_idx
        tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
        key_match = re.search(r'data-mq-text-key="([^"]+)"', tag)
        if key_match:
            key = key_match.group(1)
        else:
            key = f"p_{non_social_idx}"
            non_social_idx += 1
            tag = tag[:-1] + f' data-mq-text-key="{key}">'

        if page_key and f"{page_key}_{key}" in v2_saved_texts:
            saved_item = v2_saved_texts[f"{page_key}_{key}"]
            if isinstance(saved_item, dict):
                s_txt = saved_item.get("text")
                s_fs = saved_item.get("fontSize")
                s_href = saved_item.get("href")
                if s_fs:
                    clean_fs = str(s_fs).strip()
                    if not clean_fs.endswith("px"):
                        clean_fs += "px"
                    if 'style="' in tag:
                        tag = re.sub(
                            r'style="([^"]*)"',
                            lambda sm: f'style="{re.sub(r"--framer-font-size:[^;]+;?|font-size:[^;]+;?", "", sm.group(1)).strip()}; font-size:{clean_fs} !important; --framer-font-size:{clean_fs} !important;"',
                            tag
                        )
                    else:
                        tag = tag[:-1] + f' style="font-size:{clean_fs} !important; --framer-font-size:{clean_fs} !important;">'
                if s_txt is not None:
                    inner = s_txt
                    if s_href and str(s_href).strip().lower() not in ("", "hapus", "reset", "none", "#"):
                        inner = f'<a href="{str(s_href).strip()}" target="_blank" rel="noopener">{s_txt}</a>'
        return tag + inner + close_tag

    html = re.sub(r'(<p\b[^>]*\bclass="[^"]*framer-text[^"]*"[^>]*>)(.*?)(</p>)', repl_p, html, flags=re.S)

    img_idx = 0
    def repl_img(m):
        nonlocal img_idx
        tag = m.group(0)
        if "data-mq-img-key" in tag:
            return tag
        key = f"img_{img_idx}"
        img_idx += 1
        src_match = re.search(r'src="([^"]+)"', tag)
        def_src = src_match.group(1) if src_match else ""
        tag_clean = tag[:-1].strip()
        if page_key and f"{page_key}_{key}" in uploads:
            saved_src = uploads[f"{page_key}_{key}"]
            tag_clean = re.sub(r'(?<=\s)src="[^"]*"', f'src="{saved_src}"', tag_clean)
        return f'{tag_clean} data-mq-img-key="{key}" data-default-src="{def_src}">'

    html = re.sub(r'<img\b[^>]+>', repl_img, html)

    # Embed server text edits & uploads JSON so pages always rehydrate accurately
    safe_texts = json.dumps(v2_saved_texts, ensure_ascii=False).replace("</script>", "<\\/script>")
    safe_uploads = json.dumps({k: v for k, v in uploads.items() if not str(v).startswith("data:")}, ensure_ascii=False).replace("</script>", "<\\/script>")
    embedded_scripts = (
        f'<script id="mq-server-text-edits" type="application/json">{safe_texts}</script>\n'
        f'<script id="mq-server-uploads" type="application/json">{safe_uploads}</script>\n'
    )
    html = html.replace("</head>", embedded_scripts + "</head>", 1)
    return html

def make_char_spans(text):
    """Creates Margot Quinn's character-by-character blur-reveal span structure using .mq-char CSS animations."""
    words = text.split(" ")
    word_blocks = []
    char_idx = 0
    for w in words:
        if not w:
            continue
        chars_html = []
        for ch in w:
            delay = round(0.04 + char_idx * 0.026, 3)
            chars_html.append(
                f'<span class="mq-char" style="--char-delay:{delay}s">{ch}</span>'
            )
            char_idx += 1
        word_blocks.append(f'<span style="white-space:nowrap">{"".join(chars_html)}</span>')
    return " ".join(word_blocks)


def replace_div_p_inner(html, div_class, new_inner_list):
    """Replaces the innerHTML of <p> tags inside all occurrences of <div class="div_class ...">."""
    pattern = re.compile(
        r'(<div\s+class="[^"]*\b' + re.escape(div_class) + r'\b[^"]*"[^>]*>)(.*?)(</div>)',
        re.S
    )
    def repl(m):
        prefix, content, suffix = m.group(1), m.group(2), m.group(3)
        p_idx = [0]
        def repl_p(pm):
            p_open, _, p_close = pm.group(1), pm.group(2), pm.group(3)
            idx = p_idx[0]
            p_idx[0] += 1
            if idx < len(new_inner_list):
                return f"{p_open}{new_inner_list[idx]}{p_close}"
            return pm.group(0)
        new_content = re.sub(r'(<p[^>]*>)(.*?)(</p>)', repl_p, content, flags=re.S)
        return f"{prefix}{new_content}{suffix}"
    return pattern.sub(repl, html)


def make_social_pill_html(social_id, label, url, container_cls="framer-ghsfw8-container"):
    """Builds an authentic Margot Quinn social media pill with manual placement attributes and smooth entrance."""
    label_spans = make_char_spans(label)
    return (
        f'<div class="{container_cls} mq-social-pill" data-mq-social-id="{social_id}" '
        f'data-framer-name="{label}" name="{label}" style="will-change:transform,opacity">'
        f'<a name="{label}" class="framer-pHCpY framer-xgjbml framer-v-xgjbml framer-1v087ce" '
        f'data-border="true" data-framer-name="Variant 1" href="{url}" target="_blank" rel="noopener" '
        f'style="--border-bottom-width:1px;--border-color:rgb(255, 255, 255);--border-left-width:1px;'
        f'--border-right-width:1px;--border-style:solid;--border-top-width:1px;backdrop-filter:none;'
        f'background-color:rgba(0, 0, 0, 0);-webkit-backdrop-filter:none;border-bottom-left-radius:32px;'
        f'border-bottom-right-radius:32px;border-top-left-radius:32px;border-top-right-radius:32px">'
        f'<div class="framer-rcjdxu" data-framer-component-type="RichTextContainer" '
        f'style="--extracted-r6o4lv:rgb(255, 255, 255);--framer-link-text-color:rgb(0, 153, 255);'
        f'--framer-link-text-decoration:underline;transform:none">'
        f'<p class="framer-text" data-mq-text-key="social_label_{social_id}" style="--font-selector:Q1VTVE9NO05ldWUgTW9udHJlYWwgUmVndWxhcg==;'
        f'--framer-font-family:&quot;Neue Montreal Regular&quot;, &quot;Neue Montreal Regular Placeholder&quot;, sans-serif;'
        f'--framer-font-size:14px;--framer-text-color:var(--extracted-r6o4lv, rgb(255, 255, 255))">{label_spans}</p>'
        f'</div></a></div>'
    )


def inject_four_socials(html):
    """Replaces the 2-pill Social Media block (Instagram + Twitter) with 4 pills: Instagram, LinkedIn, Threads, TikTok."""
    socials_desktop = (
        make_social_pill_html("instagram", "Instagram", "https://www.instagram.com/shidynk/", "framer-ghsfw8-container")
        + make_social_pill_html("linkedin", "LinkedIn", "https://www.linkedin.com/in/shidynurkholish/", "framer-hmwfw8-container")
        + make_social_pill_html("threads", "Threads", "https://www.threads.net/@shidynk", "framer-ghsfw8-container")
        + make_social_pill_html("tiktok", "TikTok", "https://www.tiktok.com/@shidynk", "framer-hmwfw8-container")
    )
    socials_mobile = (
        '<div class="ssr-variant">'
        + make_social_pill_html("instagram", "Instagram", "https://www.instagram.com/shidynk/", "framer-1akmqwa-container")
        + '</div><div class="ssr-variant">'
        + make_social_pill_html("linkedin", "LinkedIn", "https://www.linkedin.com/in/shidynurkholish/", "framer-1ke14l0-container")
        + '</div><div class="ssr-variant">'
        + make_social_pill_html("threads", "Threads", "https://www.threads.net/@shidynk", "framer-1akmqwa-container")
        + '</div><div class="ssr-variant">'
        + make_social_pill_html("tiktok", "TikTok", "https://www.tiktok.com/@shidynk", "framer-1ke14l0-container")
        + '</div>'
    )
    socials_contact = (
        make_social_pill_html("instagram", "Instagram", "https://www.instagram.com/shidynk/", "framer-hgwzc3-container")
        + make_social_pill_html("linkedin", "LinkedIn", "https://www.linkedin.com/in/shidynurkholish/", "framer-maaoc4-container")
        + make_social_pill_html("threads", "Threads", "https://www.threads.net/@shidynk", "framer-hgwzc3-container")
        + make_social_pill_html("tiktok", "TikTok", "https://www.tiktok.com/@shidynk", "framer-maaoc4-container")
    )

    # Desktop home social container (.framer-wmyug2)
    html = re.sub(
        r'(<div class="framer-wmyug2" data-framer-name="Social media">).*?(</p></div></a><!--/\$--></div></div>)',
        lambda m: m.group(1) + socials_desktop + '</div>',
        html,
        flags=re.S
    )
    # Tablet/Mobile home social container (.framer-1o8ca5j)
    html = re.sub(
        r'(<div class="framer-1o8ca5j" data-framer-name="Social media">).*?(</p></div></a><!--/\$--></div></div></div>)',
        lambda m: m.group(1) + socials_mobile + '</div>',
        html,
        flags=re.S
    )
    # Contact page social container (.framer-1buk9mx)
    html = re.sub(
        r'(<div class="framer-1buk9mx" data-framer-name="social stack">).*?(</p></div></a><!--/\$--></div></div>)',
        lambda m: m.group(1) + socials_contact + '</div>',
        html,
        flags=re.S
    )
    return html


def clean_common_framer_html(html, active_page, page_title):
    """Applies common transformations across all 5 raw Margot Quinn HTML files."""
    # 1. Remove Framer React hydration scripts (so React doesn't overwrite our DOM)
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.S)
    html = re.sub(r'<link[^>]+rel="modulepreload"[^>]*>', '', html)

    # 2. Remove Framer watermark badge (#__framer-badge-container)
    html = re.sub(r'<div id="__framer-badge-container">.*?</a></div>', '', html, flags=re.S)

    # 3. Update <title> and meta description
    html = re.sub(r'<title>.*?</title>', f'<title>{page_title}</title>', html, flags=re.S)
    html = re.sub(
        r'<meta name="description" content="[^"]*">',
        '<meta name="description" content="Shidy Nur Kholish — Digital Marketing &amp; Creative Specialist Portfolio">',
        html
    )

    # 4. Rewrite navbar and internal links to the public page routes
    html = html.replace('href="./work"', 'href="/work"')
    html = html.replace('href="../work"', 'href="/work"')
    html = html.replace('href="./about"', 'href="/about"')
    html = html.replace('href="../about"', 'href="/about"')
    html = html.replace('href="./contact"', 'href="/contact"')
    html = html.replace('href="../contact"', 'href="/contact"')
    html = html.replace('href="./"', 'href="/"')
    html = html.replace('href="../"', 'href="/"')

    # 5. Replace center navbar logo text "margot" -> "shidy"
    html = re.sub(r'>margot</p>', '>shidy</p>', html)

    # 6. Remove Corner Video Preview Widget (Explore / fJXdbC2BmAgEKvJafta3Kk5SM.mp4)
    html = re.sub(
        r'<div class="framer-1wxzbpq" data-framer-name="Explore">.*?fJXdbC2BmAgEKvJafta3Kk5SM\.mp4.*?</video></div></div></a>(?:<!--/\$-->)*</div></div>',
        '',
        html,
        flags=re.S
    )

    # 7. Convert any raw Framer inline blur spans into .mq-char so CSS keyframes always animate cleanly
    html = re.sub(
        r'<span style="display:inline-block;opacity:0\.001;filter:blur\(10px\);[^"]*">',
        '<span class="mq-char">',
        html
    )

        # 8. Clean, uniform footer copyright across all pages
    footer_text = "© 2026 Shidy Nur Kholish. All rights reserved"
    for footer_cls in ("framer-rilszi", "framer-3eh6b2", "framer-v03xve", "framer-h0qhh7"):
        html = replace_div_p_inner(
            html,
            footer_cls,
            [footer_text]
        )

    # 9. Modern mobile viewport meta & dedicated mobile stylesheet/script
    html = html.replace(
        '<meta name="viewport" content="width=device-width">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">'
    )
    html = html.replace(
        '</head>',
        '<link id="mq-mobile-stylesheet" rel="stylesheet" href="/assets/mobile.css">\n</head>',
        1
    )
    html = html.replace(
        '</body>',
        '<script id="mq-mobile-script" src="/assets/mobile.js" defer></script>\n</body>',
        1
    )

    return html


COMMON_ENHANCEMENTS_CSS = """
<style id="mq-authentic-Runtime-css">
/* 1. Margot Character Blur-to-Sharp Entrance Animation */
@keyframes mqCharBlurIn {
  0% {
    opacity: 0;
    filter: blur(12px);
    transform: translateY(14px) scale(0.96);
  }
  100% {
    opacity: 1;
    filter: blur(0px);
    transform: translateY(0px) scale(1);
  }
}
.mq-char {
  display: inline-block;
  opacity: 0;
  filter: blur(12px);
  transform: translateY(14px) scale(0.96);
  animation-name: mqCharBlurIn;
  animation-duration: 0.85s;
  animation-timing-function: cubic-bezier(0.16, 1, 0.3, 1);
  animation-fill-mode: forwards;
  animation-delay: var(--char-delay, 0.06s);
  will-change: transform, opacity, filter;
}

/* 2. Margot Social Pill & Hero Cutout Entrance Animations */
@keyframes mqSlideUpIn {
  0% { opacity: 0; transform: translateY(40px); }
  100% { opacity: 1; transform: translateY(0px); }
}
.framer-wmyug2,
.framer-1o8ca5j,
.framer-1buk9mx,
.framer-1396ljl {
  display: flex !important;
  flex-direction: row !important;
  flex-wrap: nowrap !important;
  align-items: center !important;
  width: max-content !important;
  max-width: none !important;
  height: auto !important;
  overflow: visible !important;
  gap: 10px !important;
  z-index: 25 !important;
}
.mq-social-pill {
  position: relative;
  user-select: none;
  flex-shrink: 0 !important;
  opacity: 0;
  animation: mqSlideUpIn 0.85s cubic-bezier(0.16, 1, 0.3, 1) forwards !important;
  transition: box-shadow 0.2s ease, background-color 0.2s ease, border-color 0.2s ease;
}
.mq-social-pill[data-mq-social-id="instagram"], .mq-social-pill:nth-child(1) { animation-delay: 0.15s !important; }
.mq-social-pill[data-mq-social-id="linkedin"], .mq-social-pill:nth-child(2)  { animation-delay: 0.28s !important; }
.mq-social-pill[data-mq-social-id="threads"], .mq-social-pill:nth-child(3)   { animation-delay: 0.41s !important; }
.mq-social-pill[data-mq-social-id="tiktok"], .mq-social-pill:nth-child(4)    { animation-delay: 0.54s !important; }

.mq-social-pill a {
  padding: 8px 16px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  text-decoration: none !important;
  white-space: nowrap !important;
  transition: background-color 0.22s ease, border-color 0.22s ease, transform 0.22s ease !important;
}
.mq-social-pill a:hover {
  background-color: rgba(255, 255, 255, 0.2) !important;
  border-color: rgba(255, 255, 255, 0.85) !important;
  transform: translateY(-2px);
}
.mq-social-pill a {
  padding: 8px 16px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  text-decoration: none !important;
  white-space: nowrap !important;
}
body.mq-social-move-on .mq-social-pill {
  outline: 1.5px dashed #f59e0b !important;
  border-radius: 32px;
  cursor: move !important;
  z-index: 9999 !important;
}
body.mq-social-move-on .mq-social-pill a {
  pointer-events: none !important;
}

/* 2b. Prevent Footer & Social Media Clipping */
.framer-1frrwb0,
.framer-13rxgx0,
.framer-169227i,
.framer-1exd824 {
  overflow: visible !important;
}
.framer-1tytqa0,
.framer-11ofk6i,
.framer-d587zk,
.framer-r2wvlg {
  width: max-content !important;
  min-width: 250px !important;
  overflow: visible !important;
}
.framer-rilszi,
.framer-3eh6b2,
.framer-v03xve,
.framer-h0qhh7 {
  white-space: pre !important;
  width: max-content !important;
  overflow: visible !important;
}

/* About & Contact & Project text containers: auto height and visible overflow without clipping */
[data-framer-component-type="RichTextContainer"],
p.framer-text,
div.framer-text,
span.framer-text,
.framer-s438rz,
.framer-1gc1v6m,
.framer-1p4rgh3,
.framer-19hp158,
.framer-1bf7ki5,
.framer-5myopn,
.framer-183mx8g,
.framer-10me882,
.framer-3qvprk,
.framer-6g5nmi,
.framer-18swahu,
.framer-zz2501,
.framer-1e0t9tn,
.framer-h0eon5,
.framer-rza5ln {
  height: auto !important;
  min-height: auto !important;
  max-height: none !important;
  overflow: visible !important;
  word-break: break-word !important;
  overflow-wrap: break-word !important;
}
.framer-rza5ln {
  min-height: 42px !important;
  padding: 10px 14px !important;
}

body.mq-edit-text-on [data-framer-component-type="RichTextContainer"],
body.mq-edit-text-on p.framer-text,
body.mq-edit-text-on h1,
body.mq-edit-text-on h2,
body.mq-edit-text-on h3 {
  outline: 1.5px dashed rgba(34, 197, 94, 0.6) !important;
  cursor: text !important;
}
body.mq-edit-text-on .mq-char,
body.mq-edit-text-on p.framer-text span {
  white-space: pre-wrap !important;
  display: inline !important;
  opacity: 1 !important;
  filter: none !important;
  transform: none !important;
}

/* Back Button for Project Section */
#mq-work-back-btn {
  position: fixed;
  top: 86px;
  left: 36px;
  z-index: 99990;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 9px 18px 9px 14px;
  border-radius: 999px;
  background: rgba(15, 15, 20, 0.58);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  border: 1px solid rgba(255, 255, 255, 0.24);
  color: #ffffff;
  font-family: "Neue Montreal Regular", sans-serif;
  font-size: 13px;
  letter-spacing: 0.02em;
  text-decoration: none;
  cursor: pointer;
  transition: transform 0.22s ease, background 0.22s ease, border-color 0.22s ease;
}
#mq-work-back-btn:hover {
  background: rgba(255, 255, 255, 0.16);
  border-color: rgba(255, 255, 255, 0.55);
  transform: translateX(-3px);
}
#mq-work-back-btn svg {
  width: 16px;
  height: 16px;
  stroke: currentColor;
  stroke-width: 2;
  fill: none;
  flex-shrink: 0;
}
@media (max-width: 809px) {
  #mq-work-back-btn {
    top: 74px;
    left: 18px;
    padding: 7px 14px 7px 11px;
    font-size: 12px;
  }
}

@keyframes mqCutoutAppear {
  0% { opacity: 0.001; transform: translateX(-50%) scale(0.9); }
  100% { opacity: 1; transform: translateX(-50%) scale(1); }
}
.framer-8u1f8n {
  animation-name: mqCutoutAppear;
  animation-duration: 1.15s;
  animation-timing-function: cubic-bezier(0.16, 1, 0.3, 1);
  animation-delay: 0.1s;
  animation-fill-mode: forwards;
  pointer-events: none;
}

/* 3. About Page Infinite Marquee Tickers (Stacks ❤︎ Tools) */
@keyframes mqTickerRight {
  0% { transform: translateX(-50%); }
  100% { transform: translateX(0%); }
}
@keyframes mqTickerLeft {
  0% { transform: translateX(0%); }
  100% { transform: translateX(-50%); }
}
.framer-1rprd1x-container > section,
.framer-ic7242-container > section {
  opacity: 1 !important;
}
.framer-1rprd1x-container ul {
  width: max-content !important;
  animation: mqTickerRight 16s linear infinite !important;
}
.framer-ic7242-container ul {
  width: max-content !important;
  animation: mqTickerLeft 16s linear infinite !important;
}

/* 4. Smooth Entrance Animation for Page Sections */
@keyframes mqFadeSlideIn {
  0% { opacity: 0; transform: translateY(24px); }
  100% { opacity: 1; transform: translateY(0px); }
}
.framer-1w1ud9s,
.framer-1p80z27,
.framer-10o5h6g {
  animation: mqFadeSlideIn 0.85s cubic-bezier(0.16, 1, 0.3, 1) both;
}

/* 5. Smooth 3D Rolodex Transitions on /work */
#mq-work-stage {
  transition: background-color 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}
.framer-1c9ddo > div > div {
  will-change: transform, opacity;
}

/* 6. Mobile Phone Burger Drawer */
#mq-mobile-nav-overlay {
  position: fixed;
  inset: 0;
  background: rgba(5, 5, 8, 0.88);
  backdrop-filter: blur(28px);
  -webkit-backdrop-filter: blur(28px);
  z-index: 99998;
  display: none;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 24px;
}
#mq-mobile-nav-overlay.open {
  display: flex;
}
#mq-mobile-nav-overlay a {
  font-family: "Cravelo DEMO Regular", sans-serif;
  font-size: 36px;
  color: #ffffff;
  text-decoration: none;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

/* 7. Local Content Editor Toolbar (Top-Right Docked) */
#mq-admin-bar {
  position: fixed;
  top: 20px;
  right: 20px;
  z-index: 999999;
  display: none;
  align-items: center;
  gap: 8px;
  background: #191919;
  color: #fff;
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  font-size: 12px;
}
.mq-admin-badge {
  font-size: 10px;
  color: rgba(255, 255, 255, 0.6);
  padding: 0 6px 0 2px;
  border-right: 1px solid rgba(255, 255, 255, 0.15);
  letter-spacing: 0.03em;
  user-select: none;
  font-weight: 600;
}
#mq-admin-bar button {
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.18);
  padding: 6px 12px;
  border-radius: 999px;
  cursor: pointer;
  font-family: inherit;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  transition: all 0.2s ease;
}
#mq-admin-bar button:hover {
  background: rgba(255, 255, 255, 0.24);
}
#mq-admin-bar button#mq-btn-edit-img.active {
  background: #22c55e !important;
  color: #191919 !important;
  border-color: #22c55e !important;
}
#mq-admin-bar button#mq-btn-edit-text.active {
  background: #3b82f6 !important;
  color: #fff !important;
  border-color: #60a5fa !important;
}
#mq-img-helpers {
  display: none;
  gap: 6px;
  align-items: center;
}
body.mq-edit-img-on #mq-img-helpers {
  display: inline-flex !important;
}

/* Floating Text & Font Size Editor Panel (Docked Below Admin Bar) */
#mq-text-toolbar {
  position: fixed;
  top: 72px;
  right: 20px;
  z-index: 999999;
  width: 360px;
  max-width: calc(100vw - 32px);
  max-height: calc(100vh - 90px);
  overflow-y: auto;
  background: #191919;
  color: #fff;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  box-shadow: 0 20px 48px rgba(0, 0, 0, 0.55);
  padding: 16px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  display: none;
  flex-direction: column;
  gap: 12px;
  box-sizing: border-box;
}
#mq-text-toolbar.open {
  display: flex !important;
}
.mq-tt-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(255, 255, 255, 0.12);
  padding-bottom: 8px;
}
.mq-tt-title {
  font-size: 11px;
  font-weight: 700;
  color: #60a5fa;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.mq-tt-close {
  background: transparent;
  border: none;
  color: rgba(255, 255, 255, 0.7);
  cursor: pointer;
  font-size: 15px;
  padding: 2px 6px;
  border-radius: 4px;
  line-height: 1;
}
.mq-tt-close:hover {
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
}
.mq-tt-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mq-tt-label {
  font-size: 10px;
  color: rgba(255, 255, 255, 0.65);
  text-transform: uppercase;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
}
#mq-tt-textarea {
  width: 100%;
  min-height: 68px;
  max-height: 150px;
  resize: vertical;
  background: #111;
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 8px;
  padding: 8px 10px;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.45;
  box-sizing: border-box;
}
#mq-tt-textarea:focus {
  outline: none;
  border-color: #3b82f6;
}
.mq-tt-size-controls {
  display: flex;
  align-items: center;
  gap: 8px;
}
.mq-tt-btn {
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 6px;
  padding: 6px 10px;
  font-family: inherit;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease;
}
.mq-tt-btn:hover {
  background: #3b82f6;
  border-color: #3b82f6;
  color: #fff;
}
#mq-tt-size-slider {
  flex: 1;
  accent-color: #3b82f6;
  cursor: pointer;
}
#mq-tt-size-input {
  width: 48px;
  background: #111;
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 6px;
  padding: 5px 6px;
  font-family: inherit;
  font-size: 12px;
  text-align: center;
}
#mq-tt-link-input {
  width: 100%;
  box-sizing: border-box;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.25);
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
  font-size: 12px;
}
#mq-tt-link-input:focus {
  outline: none;
  border-color: #3b82f6;
}
#mq-tt-delete-btn {
  width: 100%;
  background: rgba(239, 68, 68, 0.2);
  border: 1px solid rgba(239, 68, 68, 0.5);
  color: #fca5a5;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  transition: background 0.15s ease;
}
#mq-tt-delete-btn:hover {
  background: rgba(239, 68, 68, 0.5);
  color: #fff;
}

/* Image editing & Text Outlines */
body.mq-edit-img-on img {
  outline: 2px dashed #22c55e !important;
  outline-offset: -2px !important;
  cursor: pointer !important;
  filter: brightness(0.92);
  transition: filter 0.2s ease, outline 0.2s ease;
}
body.mq-edit-img-on img:hover {
  filter: brightness(1.05);
  outline: 3px solid #22c55e !important;
}
body.mq-edit-text-on p.framer-text,
body.mq-edit-text-on h1,
body.mq-edit-text-on h2,
body.mq-edit-text-on h3 {
  outline: 1.5px dashed rgba(59, 130, 246, 0.7) !important;
  cursor: text !important;
}
.mq-text-selected {
  outline: 2px solid #3b82f6 !important;
  background: rgba(59, 130, 246, 0.15) !important;
}
</style>
"""


def build_common_runtime_js(page_key, extra_js=""):
    hero_btn_html = (
        '  <button type="button" id="mq-btn-hero-cutout" title="Upload foto & otomatis hapus background">✂️ Cutout Hero</button>\n'
        if page_key == "home" else ""
    )
    about_bg_btns = ""
    contact_bg_btns = ""
    back_btn_html = ""
    if page_key == "project":
        back_btn_html = (
            '<a id="mq-work-back-btn" href="/work" title="Kembali ke Work">'
            '<svg viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 12H5m0 0l7 7m-7-7l7-7"/></svg>'
            '<span>Back to Work</span></a>\n'
        )
    return f"""
{back_btn_html}<div id="mq-mobile-nav-overlay" onclick="this.classList.remove('open')">
  <a href="/">HOME</a>
  <a href="/work">WORK</a>
  <a href="/about">ABOUT</a>
  <a href="/contact">CONTACT</a>
</div>

<div id="mq-admin-bar" style="display:none">
  <span class="mq-admin-badge" title="Panel ini otomatis tersembunyi untuk pengunjung publik saat website di-deploy">🔒 Admin Local</span>
  <button type="button" id="mq-btn-edit-img" title="Klik untuk mengganti gambar / background di halaman ini">Upload Gambar: OFF</button>
  <button type="button" id="mq-btn-edit-text" title="Klik untuk mengedit teks &amp; mengubah ukuran huruf di halaman ini">Edit Text &amp; Ukuran: OFF</button>
  <div id="mq-img-helpers">
{hero_btn_html}{about_bg_btns}{contact_bg_btns}  </div>
  <span id="mq-save-status" style="display:none;color:#86efac;padding:0 6px;font-size:11px;font-weight:600">✓ Tersimpan Otomatis</span>
  <input type="file" id="mq-img-input" accept="image/*" style="display:none">
</div>

<div id="mq-text-toolbar" style="display:none">
  <div class="mq-tt-header">
    <span class="mq-tt-title">Edit Text &amp; Ukuran</span>
    <button type="button" class="mq-tt-close" id="mq-tt-close-btn" title="Tutup Panel">✕</button>
  </div>
  <div class="mq-tt-field">
    <div class="mq-tt-label">
      <span>Isi Teks (Bisa ketik langsung di halaman atau di sini)</span>
    </div>
    <textarea id="mq-tt-textarea" placeholder="Ketik teks di sini..."></textarea>
  </div>
  <div class="mq-tt-field">
    <div class="mq-tt-label">
      <span>Ukuran Text (Font Size)</span>
      <button type="button" class="mq-tt-btn" id="mq-tt-reset-size" style="padding:2px 8px;font-size:10px">Reset Ukuran</button>
    </div>
    <div class="mq-tt-size-controls">
      <button type="button" class="mq-tt-btn" id="mq-tt-size-dec" title="Perkecil Teks">A-</button>
      <input type="range" id="mq-tt-size-slider" min="8" max="180" step="1" value="14">
      <input type="number" id="mq-tt-size-input" min="8" max="240" value="14" title="Ukuran dalam px">
      <span style="font-size:11px;color:rgba(255,255,255,0.6)">px</span>
      <button type="button" class="mq-tt-btn" id="mq-tt-size-inc" title="Perbesar Teks">A+</button>
    </div>
  </div>
  <div class="mq-tt-field">
    <div class="mq-tt-label"><span>Tautkan Link pada Teks (URL)</span></div>
    <input type="text" id="mq-tt-link-input" placeholder="https://... atau #bagian">
    <div style="display:flex;gap:6px;margin-top:6px">
      <button type="button" class="mq-tt-btn" id="mq-tt-link-save" style="flex:1">Simpan Link</button>
      <button type="button" class="mq-tt-btn" id="mq-tt-link-remove" style="flex:1">Hapus Link</button>
    </div>
  </div>
  <div class="mq-tt-field">
    <button type="button" class="mq-tt-btn" id="mq-tt-delete-btn" style="width:100%">🗑 Hapus Teks Ini</button>
  </div>
</div>

<script>
(function() {{
  var PAGE_KEY = {json.dumps(page_key)};

  function makeCharSpansJS(txt) {{
    var words = String(txt || '').split(' ');
    var cIdx = 0;
    return words.filter(Boolean).map(function(w) {{
      var chars = '';
      for (var i = 0; i < w.length; i++) {{
        var d = (0.04 + cIdx * 0.024).toFixed(3);
        chars += '<span class="mq-char" style="--char-delay:' + d + 's">' + w[i] + '</span>';
        cIdx++;
      }}
      return '<span style="white-space:nowrap">' + chars + '</span>';
    }}).join(' ');
  }}

  /* Stagger character blur-reveal delays per paragraph */
  document.querySelectorAll('p').forEach(function(p) {{
    var spans = p.querySelectorAll('.mq-char');
    if (spans.length > 0) {{
      p.setAttribute('data-mq-animated', '1');
      spans.forEach(function(s, idx) {{
        s.style.setProperty('--char-delay', (0.04 + idx * 0.024).toFixed(3) + 's');
      }});
    }}
  }});

  /* Mobile Phone Hamburger Menu Toggle */
  document.querySelectorAll('.framer-v-1ww0pch').forEach(function(btn) {{
    btn.addEventListener('click', function(e) {{
      e.preventDefault();
      var ov = document.getElementById('mq-mobile-nav-overlay');
      if (ov) ov.classList.toggle('open');
    }});
  }});

  /* Duplicate About Ticker <li> items for seamless infinite loop */
  document.querySelectorAll('.framer-1rprd1x-container ul, .framer-ic7242-container ul').forEach(function(ul) {{
    ul.innerHTML = ul.innerHTML + ul.innerHTML + ul.innerHTML;
  }});

  /* Local Content Editor: Only visible on localhost / 127.0.0.1 */
  var isLocal = (location.hostname === 'localhost' || location.hostname === '127.0.0.1' || location.hostname === '0.0.0.0' || location.hostname.startsWith('192.168.') || location.hostname.startsWith('10.') || location.protocol === 'file:');
  var adminBar = document.getElementById('mq-admin-bar');
  if (isLocal && adminBar) {{
    adminBar.style.display = 'flex';
  }}

  var storagePrefix = 'shidy_mq_v2_edits_' + PAGE_KEY + '_';
  var STORAGE_KEY = storagePrefix + location.pathname;
  var legacyPath = '/v2' + (location.pathname === '/' ? '' : location.pathname);
  var savedState = {{ texts: {{}}, images: {{}}, socials: {{}}, fontSizes: {{}}, links: {{}} }};
  try {{
    var raw = localStorage.getItem(STORAGE_KEY) || localStorage.getItem(storagePrefix + legacyPath);
    if (raw) {{
      var parsed = JSON.parse(raw);
      savedState.texts = parsed.texts || {{}};
      savedState.images = parsed.images || {{}};
      savedState.socials = parsed.socials || {{}};
      savedState.fontSizes = parsed.fontSizes || {{}};
      savedState.links = parsed.links || {{}};
    }}
  }} catch (e) {{}}

  /* Merge server-embedded text edits & uploads so refresh is always 100% persistent */
  try {{
    var srvTxtEl = document.getElementById('mq-server-text-edits');
    if (srvTxtEl && srvTxtEl.textContent) {{
      var srvTexts = JSON.parse(srvTxtEl.textContent);
      var prefix = PAGE_KEY + '_';
      Object.keys(srvTexts).forEach(function(fullKey) {{
        if (fullKey.indexOf(prefix) === 0) {{
          var k = fullKey.slice(prefix.length);
          var item = srvTexts[fullKey];
          if (item && typeof item === 'object') {{
            if (item.text !== undefined) savedState.texts[k] = item.text;
            if (item.fontSize) savedState.fontSizes[k] = item.fontSize;
            if (item.href !== undefined) savedState.links[k] = item.href;
          }}
        }}
      }});
    }}
  }} catch (e) {{}}

  try {{
    var srvUpEl = document.getElementById('mq-server-uploads');
    if (srvUpEl && srvUpEl.textContent) {{
      var srvUps = JSON.parse(srvUpEl.textContent);
      Object.keys(srvUps).forEach(function(uk) {{
        if (srvUps[uk]) savedState.images[uk] = srvUps[uk];
      }});
    }}
  }} catch (e) {{}}

  function persistState() {{
    try {{
      localStorage.setItem(STORAGE_KEY, JSON.stringify(savedState));
    }} catch (e) {{}}
  }}

  /* Auto-clean stale accidental overrides from previous bug */
  if (savedState.texts && savedState.texts['p_0'] === 'home') {{
    delete savedState.texts['p_0'];
    if (savedState.fontSizes) delete savedState.fontSizes['p_0'];
    if (savedState.links) delete savedState.links['p_0'];
    persistState();
  }}
  if (PAGE_KEY === 'about') {{
    if (savedState.texts && savedState.texts['p_35'] === '') {{
      delete savedState.texts['p_35'];
    }}
    persistState();
  }}

  function showSaveIndicator(msg) {{
    var stat = document.getElementById('mq-save-status');
    if (stat) {{
      stat.textContent = msg || '💾 Tersimpan';
      stat.style.display = 'inline';
      clearTimeout(stat._to);
      stat._to = setTimeout(function() {{ stat.style.display = 'none'; }}, 2500);
    }}
  }}

  function applySavedTextsAndImages() {{
    document.querySelectorAll('p.framer-text').forEach(function(p) {{
      var key = p.getAttribute('data-mq-text-key');
      if (!key) return;
      var hasLink = savedState.links && savedState.links[key] !== undefined && savedState.links[key] !== null;
      var linkUrl = hasLink ? savedState.links[key] : null;
      var outerA = p.closest('a');
      var innerA = p.querySelector('a');
      if (savedState.texts && savedState.texts[key] !== undefined) {{
        var val = savedState.texts[key];
        var targetHref = (linkUrl !== null) ? linkUrl : (innerA ? innerA.getAttribute('href') : null);
        if (outerA && outerA !== innerA) {{
          if (targetHref && targetHref !== '#' && targetHref !== 'none' && targetHref !== 'hapus' && targetHref !== 'reset') {{
            outerA.setAttribute('href', targetHref);
          }}
          if (p.getAttribute('data-mq-animated') === '1' && !editTextOn) {{
            p.innerHTML = makeCharSpansJS(val);
          }} else {{
            p.textContent = val;
          }}
        }} else if (targetHref && targetHref !== '#' && targetHref !== 'none' && targetHref !== 'hapus' && targetHref !== 'reset') {{
          p.innerHTML = '<a href="' + targetHref + '" style="color:inherit;text-decoration:underline" target="_blank" rel="noopener">' + val + '</a>';
        }} else if (p.getAttribute('data-mq-animated') === '1' && !editTextOn) {{
          p.innerHTML = makeCharSpansJS(val);
        }} else {{
          p.textContent = val;
        }}
      }} else if (hasLink && linkUrl && linkUrl !== '#' && linkUrl !== 'none' && linkUrl !== 'hapus' && linkUrl !== 'reset') {{
        if (outerA && outerA !== innerA) {{
          outerA.setAttribute('href', linkUrl);
        }} else {{
          var curTxt = p.textContent.trim();
          p.innerHTML = '<a href="' + linkUrl + '" style="color:inherit;text-decoration:underline" target="_blank" rel="noopener">' + curTxt + '</a>';
        }}
      }}
      if (savedState.fontSizes && savedState.fontSizes[key]) {{
        var fs = String(savedState.fontSizes[key]).trim();
        if (fs && !fs.endsWith('px')) fs += 'px';
        p.style.setProperty('font-size', fs, 'important');
        p.style.setProperty('--framer-font-size', fs, 'important');
      }}
    }});

    document.querySelectorAll('img').forEach(function(img) {{
      var key = img.getAttribute('data-mq-img-key');
      var slot = img.getAttribute('data-upload-slot');
      var pageKey = key ? (PAGE_KEY + '_' + key) : '';
      if (slot && savedState.images && savedState.images[slot]) {{
        img.removeAttribute('srcset');
        img.src = savedState.images[slot];
      }} else if (pageKey && savedState.images && savedState.images[pageKey]) {{
        img.removeAttribute('srcset');
        img.src = savedState.images[pageKey];
      }} else if (key && savedState.images && savedState.images[key]) {{
        img.removeAttribute('srcset');
        img.src = savedState.images[key];
      }}
    }});
  }}
  applySavedTextsAndImages();

  /* -------------------------------------------------------------
   * 1. TEXT EDITING: v1-STYLE SIDE PANEL & DIRECT INLINE EDITING
   * ------------------------------------------------------------- */
  var editTextOn = false;
  var activeTextEl = null;
  var btnText = document.getElementById('mq-btn-edit-text');
  var textToolbar = document.getElementById('mq-text-toolbar');
  var ttCloseBtn = document.getElementById('mq-tt-close-btn');
  var ttTextarea = document.getElementById('mq-tt-textarea');
  var ttResetSize = document.getElementById('mq-tt-reset-size');
  var ttSizeDec = document.getElementById('mq-tt-size-dec');
  var ttSizeInc = document.getElementById('mq-tt-size-inc');
  var ttSizeSlider = document.getElementById('mq-tt-size-slider');
  var ttSizeInput = document.getElementById('mq-tt-size-input');
  var ttLinkInput = document.getElementById('mq-tt-link-input');
  var ttLinkSave = document.getElementById('mq-tt-link-save');
  var ttLinkRemove = document.getElementById('mq-tt-link-remove');
  var ttDeleteBtn = document.getElementById('mq-tt-delete-btn');
  var saveTextTimeout = null;

  function unwrapAnimatedTextForEdit(p) {{
    if (!p) return;
    var aTag = p.querySelector('a');
    var plain = p.textContent;
    if (aTag) {{
      var href = aTag.getAttribute('href') || '#';
      p.innerHTML = '<a href="' + href + '" target="_blank" rel="noopener">' + plain + '</a>';
    }} else if (p.querySelector('.mq-char')) {{
      p.textContent = plain;
    }}
  }}

  function getElementFontSize(el) {{
    var raw = window.getComputedStyle(el).fontSize;
    return parseInt(raw, 10) || 14;
  }}

  function selectTextElement(el) {{
    if (!el || !editTextOn) return;
    if (activeTextEl && activeTextEl !== el) {{
      activeTextEl.classList.remove('mq-text-selected');
    }}
    activeTextEl = el;
    activeTextEl.classList.add('mq-text-selected');
    unwrapAnimatedTextForEdit(activeTextEl);

    if (textToolbar) {{
      textToolbar.classList.add('open');
      textToolbar.style.display = 'flex';
    }}

    if (ttTextarea) {{
      ttTextarea.value = activeTextEl.textContent;
    }}

    var fs = getElementFontSize(activeTextEl);
    if (ttSizeSlider) ttSizeSlider.value = Math.min(180, Math.max(8, fs));
    if (ttSizeInput) ttSizeInput.value = fs;

    var innerA = activeTextEl.querySelector('a');
    var outerA = activeTextEl.closest('a');
    var key = activeTextEl.getAttribute('data-mq-text-key');
    var currentLink = '';
    if (innerA) currentLink = innerA.getAttribute('href') || '';
    else if (outerA && outerA !== innerA) currentLink = outerA.getAttribute('href') || '';
    else if (key && savedState.links && savedState.links[key]) currentLink = savedState.links[key];
    if (ttLinkInput) ttLinkInput.value = currentLink;
  }}

  function deselectTextElement() {{
    if (activeTextEl) {{
      activeTextEl.classList.remove('mq-text-selected');
      activeTextEl = null;
    }}
    if (textToolbar) {{
      textToolbar.classList.remove('open');
      textToolbar.style.display = 'none';
    }}
  }}

  function saveActiveTextNow(el, immediate) {{
    var targetEl = el || activeTextEl;
    if (!targetEl) return;
    var key = targetEl.getAttribute('data-mq-text-key');
    if (!key) return;

    var innerA = targetEl.querySelector('a');
    var outerA = targetEl.closest('a');
    var hrefVal = innerA ? innerA.getAttribute('href') : (outerA && outerA !== innerA ? outerA.getAttribute('href') : (savedState.links && savedState.links[key] ? savedState.links[key] : null));
    var txtVal = targetEl.textContent;
    var fsVal = targetEl.style.getPropertyValue('font-size') || '';

    savedState.texts[key] = txtVal;
    if (fsVal) savedState.fontSizes[key] = fsVal;
    if (hrefVal !== null) savedState.links[key] = hrefVal;
    persistState();

    function doPost() {{
      fetch('/api/save-text', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          page: PAGE_KEY,
          key: key,
          text: txtVal,
          fontSize: fsVal,
          href: hrefVal
        }})
      }}).then(function(r) {{ return r.json(); }})
        .then(function(res) {{
          if (res && res.ok) showSaveIndicator('✓ Tersimpan Otomatis');
        }}).catch(function(err) {{
          console.warn('Gagal simpan teks:', err);
        }});
    }}

    clearTimeout(saveTextTimeout);
    if (immediate) {{
      doPost();
    }} else {{
      saveTextTimeout = setTimeout(doPost, 300);
    }}
  }}

  if (btnText) {{
    btnText.addEventListener('click', function() {{
      editTextOn = !editTextOn;
      if (editTextOn && editImgOn && btnImg) {{
        btnImg.click();
      }}
      document.body.classList.toggle('mq-edit-text-on', editTextOn);
      btnText.classList.toggle('active', editTextOn);
      btnText.textContent = 'Edit Text & Ukuran: ' + (editTextOn ? 'ON' : 'OFF');

      document.querySelectorAll('p.framer-text, h1, h2, h3').forEach(function(el) {{
        if (editTextOn) {{
          unwrapAnimatedTextForEdit(el);
          el.contentEditable = 'true';
        }} else {{
          el.contentEditable = 'false';
          if (el.getAttribute('data-mq-animated') === '1' && !el.querySelector('a')) {{
            el.innerHTML = makeCharSpansJS(el.textContent);
          }}
        }}
      }});
      if (!editTextOn) {{
        deselectTextElement();
      }}
    }});
  }}

  /* Prevent link navigation when clicking text in Edit Mode, select element & open panel */
  document.addEventListener('click', function(e) {{
    if (!editTextOn) return;
    if (e.target.closest && (e.target.closest('#mq-admin-bar') || e.target.closest('#mq-text-toolbar'))) return;
    var p = e.target.closest && e.target.closest('p.framer-text, h1, h2, h3');
    if (p) {{
      if (e.target.closest('a')) {{
        e.preventDefault();
        e.stopPropagation();
      }}
      selectTextElement(p);
    }} else {{
      deselectTextElement();
    }}
  }}, true);

  /* Inline typing on the page -> syncs to textarea & auto-saves */
  document.addEventListener('input', function(e) {{
    if (!editTextOn) return;
    var p = e.target.closest && e.target.closest('p.framer-text, h1, h2, h3');
    if (p && !p.closest('#mq-text-toolbar')) {{
      if (activeTextEl === p && ttTextarea) {{
        ttTextarea.value = p.textContent;
      }}
      saveActiveTextNow(p, false);
    }}
  }});

  /* Typing inside toolbar textarea -> syncs to element & auto-saves */
  if (ttTextarea) {{
    ttTextarea.addEventListener('input', function() {{
      if (!activeTextEl) return;
      var newTxt = ttTextarea.value;
      var aTag = activeTextEl.querySelector('a');
      if (aTag) {{
        aTag.textContent = newTxt;
      }} else {{
        activeTextEl.textContent = newTxt;
      }}
      saveActiveTextNow(activeTextEl, false);
    }});
  }}

  /* Font size controls */
  function updateActiveFontSize(px) {{
    if (!activeTextEl) return;
    var clamped = Math.max(8, Math.min(180, Math.round(Number(px) || 14)));
    if (ttSizeSlider) ttSizeSlider.value = clamped;
    if (ttSizeInput) ttSizeInput.value = clamped;
    activeTextEl.style.setProperty('font-size', clamped + 'px', 'important');
    activeTextEl.style.setProperty('--framer-font-size', clamped + 'px', 'important');
    saveActiveTextNow(activeTextEl, true);
  }}

  if (ttSizeSlider) {{
    ttSizeSlider.addEventListener('input', function() {{
      updateActiveFontSize(ttSizeSlider.value);
    }});
  }}
  if (ttSizeInput) {{
    ttSizeInput.addEventListener('input', function() {{
      if (ttSizeInput.value) updateActiveFontSize(ttSizeInput.value);
    }});
  }}
  if (ttSizeDec) {{
    ttSizeDec.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      var cur = Number(ttSizeInput ? ttSizeInput.value : 14) || 14;
      var step = cur <= 20 ? 1 : 2;
      updateActiveFontSize(cur - step);
    }});
  }}
  if (ttSizeInc) {{
    ttSizeInc.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      var cur = Number(ttSizeInput ? ttSizeInput.value : 14) || 14;
      var step = cur < 20 ? 1 : 2;
      updateActiveFontSize(cur + step);
    }});
  }}
  if (ttResetSize) {{
    ttResetSize.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      if (!activeTextEl) return;
      var key = activeTextEl.getAttribute('data-mq-text-key');
      activeTextEl.style.removeProperty('font-size');
      activeTextEl.style.removeProperty('--framer-font-size');
      if (key && savedState.fontSizes) {{
        delete savedState.fontSizes[key];
        persistState();
      }}
      var resetPx = getElementFontSize(activeTextEl);
      if (ttSizeSlider) ttSizeSlider.value = Math.min(180, resetPx);
      if (ttSizeInput) ttSizeInput.value = resetPx;
      saveActiveTextNow(activeTextEl, true);
    }});
  }}

  /* Link controls */
  if (ttLinkSave) {{
    ttLinkSave.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      if (!activeTextEl || !ttLinkInput) return;
      var url = ttLinkInput.value.trim();
      if (!url) return;
      if (!/^(https?:\/\/|mailto:|tel:|#|\/)/i.test(url)) url = 'https://' + url;
      ttLinkInput.value = url;

      var innerA = activeTextEl.querySelector('a');
      var outerA = activeTextEl.closest('a');
      var key = activeTextEl.getAttribute('data-mq-text-key');

      if (outerA && outerA !== innerA) {{
        outerA.setAttribute('href', url);
        var pill = outerA.closest('.mq-social-pill');
        if (pill) {{
          var sid = pill.getAttribute('data-mq-social-id') || '';
          fetch('/api/save-socials', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ page: PAGE_KEY, key: sid, sid: sid, dx: 0, dy: 0, url: url }})
          }}).catch(function(){{}});
        }}
      }} else if (innerA) {{
        innerA.setAttribute('href', url);
      }} else {{
        var txt = activeTextEl.textContent;
        activeTextEl.innerHTML = '<a href="' + url + '" target="_blank" rel="noopener">' + txt + '</a>';
      }}
      if (key) savedState.links[key] = url;
      saveActiveTextNow(activeTextEl, true);
    }});
  }}

  if (ttLinkRemove) {{
    ttLinkRemove.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      if (!activeTextEl || !ttLinkInput) return;
      ttLinkInput.value = '';
      var innerA = activeTextEl.querySelector('a');
      var outerA = activeTextEl.closest('a');
      var key = activeTextEl.getAttribute('data-mq-text-key');
      if (innerA) {{
        activeTextEl.textContent = innerA.textContent;
      }}
      if (key && savedState.links) delete savedState.links[key];
      saveActiveTextNow(activeTextEl, true);
    }});
  }}

  /* Delete & Close buttons */
  if (ttDeleteBtn) {{
    ttDeleteBtn.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      if (!activeTextEl) return;
      activeTextEl.textContent = '';
      if (ttTextarea) ttTextarea.value = '';
      saveActiveTextNow(activeTextEl, true);
    }});
  }}

  if (ttCloseBtn) {{
    ttCloseBtn.addEventListener('click', function(e) {{
      e.preventDefault(); e.stopPropagation();
      deselectTextElement();
    }});
  }}

  /* -------------------------------------------------------------
   * 2. IMAGE & BACKGROUND EDITING (+ CUTOUT HERO ON HOMEPAGE ONLY)
   * ------------------------------------------------------------- */
  var editImgOn = false;
  var activeImgTarget = null;
  var forceHeroCutout = false;
  var btnImg = document.getElementById('mq-btn-edit-img');
  var btnHeroCutout = document.getElementById('mq-btn-hero-cutout');
  var fileInput = document.getElementById('mq-img-input');

  function applyHeroCutoutToDOM(cutoutUrl) {{
    var bustUrl = cutoutUrl + (cutoutUrl.indexOf('?') === -1 ? ('?t=' + Date.now()) : '');
    document.querySelectorAll('.framer-8u1f8n img, img[data-upload-slot="hero-cutout"]').forEach(function(hImg) {{
      hImg.removeAttribute('srcset');
      hImg.src = bustUrl;
      var hk = hImg.getAttribute('data-mq-img-key') || 'img_hero';
      savedState.images[hk] = bustUrl;
      savedState.images['hero-cutout'] = bustUrl;
    }});
    persistState();
    showSaveIndicator('✓ Cutout Hero Tersimpan!');
  }}

  function runAutoCutoutHero(originalDataUrl) {{
    if (btnHeroCutout) btnHeroCutout.textContent = '⏳ Memproses Cutout...';
    showSaveIndicator('⏳ Menghapus background foto...');

    fetch('/api/cutout-hero', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ dataUrl: originalDataUrl }})
    }})
      .then(function(r) {{ return r.json(); }})
      .then(function(res) {{
        var finalUrl = (res && (res.cutout || res.cutoutDataUrl)) || '';
        if (finalUrl) {{
          applyHeroCutoutToDOM(finalUrl);
        }} else {{
          throw new Error('No cutout');
        }}
        if (btnHeroCutout) btnHeroCutout.textContent = '✂️ Cutout Hero';
      }})
      .catch(function(err) {{
        console.warn('Cutout gagal:', err);
        if (btnHeroCutout) btnHeroCutout.textContent = '✂️ Cutout Hero';
        showSaveIndicator('⚠️ Gagal memproses cutout');
      }});
  }}

  function resetImageTarget(img) {{
    if (!img) return;
    var k = img.getAttribute('data-mq-img-key') || '';
    var slot = img.getAttribute('data-upload-slot') || '';
    var defSrc = img.getAttribute('data-default-src') || '';

    fetch('/api/delete-image', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{
        page: PAGE_KEY,
        slot: slot,
        imgKey: k,
        defaultSrc: defSrc
      }})
    }}).then(function(r) {{ return r.json(); }})
      .then(function() {{
        if (defSrc) {{
          img.src = defSrc;
          img.removeAttribute('srcset');
        }}
        if (k && savedState.images) {{
          delete savedState.images[k];
          delete savedState.images[PAGE_KEY + '_' + k];
        }}
        if (slot && savedState.images) delete savedState.images[slot];
        persistState();
        showSaveIndicator('↺ Gambar Direset');
      }}).catch(function(err) {{
        console.warn('Gagal reset gambar:', err);
      }});
  }}

  /* Dedicated Background Buttons */
  var btnBgHero = document.getElementById('mq-btn-bg-hero');
  if (btnBgHero) {{
    btnBgHero.addEventListener('click', function() {{
      var bgImg = document.querySelector('img[data-upload-slot="home-hero-bg"]') || document.querySelector('[data-framer-name="Hero Section"] > [data-framer-background-image-wrapper="true"] img');
      if (bgImg) {{
        activeImgTarget = bgImg;
        forceHeroCutout = false;
        fileInput.value = '';
        fileInput.click();
      }}
    }});
  }}

  var btnResetHeroBg = document.getElementById('mq-btn-reset-hero-bg');
  if (btnResetHeroBg) {{
    btnResetHeroBg.addEventListener('click', function() {{
      var bgImg = document.querySelector('img[data-upload-slot="home-hero-bg"]') || document.querySelector('[data-framer-name="Hero Section"] > [data-framer-background-image-wrapper="true"] img');
      if (bgImg) resetImageTarget(bgImg);
    }});
  }}

  var btnBgExp = document.getElementById('mq-btn-bg-exp');
  if (btnBgExp) {{
    btnBgExp.addEventListener('click', function() {{
      var expImg = document.querySelector('img[data-upload-slot="about-experience-bg"]');
      if (expImg) {{
        activeImgTarget = expImg;
        forceHeroCutout = false;
        fileInput.value = '';
        fileInput.click();
      }}
    }});
  }}

  var btnBgTools = document.getElementById('mq-btn-bg-tools');
  if (btnBgTools) {{
    btnBgTools.addEventListener('click', function() {{
      var toolsImg = document.querySelector('img[data-upload-slot="about-tools-bg"]');
      if (toolsImg) {{
        activeImgTarget = toolsImg;
        forceHeroCutout = false;
        fileInput.value = '';
        fileInput.click();
      }}
    }});
  }}

  var btnResetExp = document.getElementById('mq-btn-reset-exp');
  if (btnResetExp) {{
    btnResetExp.addEventListener('click', function() {{
      var expImg = document.querySelector('img[data-upload-slot="about-experience-bg"]');
      var toolsImg = document.querySelector('img[data-upload-slot="about-tools-bg"]');
      if (expImg) resetImageTarget(expImg);
      if (toolsImg) resetImageTarget(toolsImg);
    }});
  }}

  var btnBgContact = document.getElementById('mq-btn-bg-contact');
  if (btnBgContact) {{
    btnBgContact.addEventListener('click', function() {{
      var cBg = document.querySelector('img[data-upload-slot="contact-bg"]') || document.querySelector('[data-framer-name="contact section"] > [data-framer-background-image-wrapper="true"] img');
      if (cBg) {{
        activeImgTarget = cBg;
        forceHeroCutout = false;
        fileInput.value = '';
        fileInput.click();
      }}
    }});
  }}

  var btnResetContact = document.getElementById('mq-btn-reset-contact');
  if (btnResetContact) {{
    btnResetContact.addEventListener('click', function() {{
      var cBg = document.querySelector('img[data-upload-slot="contact-bg"]') || document.querySelector('[data-framer-name="contact section"] > [data-framer-background-image-wrapper="true"] img');
      if (cBg) resetImageTarget(cBg);
    }});
  }}

  if (btnHeroCutout) {{
    btnHeroCutout.addEventListener('click', function() {{
      forceHeroCutout = true;
      activeImgTarget = document.querySelector('img[data-upload-slot="hero-cutout"]') || document.querySelector('.framer-8u1f8n img');
      fileInput.value = '';
      fileInput.click();
    }});
  }}

  if (btnImg && fileInput) {{
    btnImg.addEventListener('click', function() {{
      editImgOn = !editImgOn;
      if (editImgOn && editTextOn && btnText) {{
        btnText.click();
      }}
      document.body.classList.toggle('mq-edit-img-on', editImgOn);
      btnImg.classList.toggle('active', editImgOn);
      btnImg.textContent = 'Upload Gambar: ' + (editImgOn ? 'ON' : 'OFF');
    }});

    /* Find the background <img> of the nearest section that owns one */
    function findSectionBgImg(el) {{
      var node = el;
      while (node && node !== document.body) {{
        if (node.children) {{
          for (var i = 0; i < node.children.length; i++) {{
            var ch = node.children[i];
            if (ch.getAttribute && ch.getAttribute('data-framer-background-image-wrapper') === 'true') {{
              var bg = ch.querySelector('img');
              if (bg) return bg;
            }}
          }}
        }}
        node = node.parentElement;
      }}
      return null;
    }}

    document.addEventListener('click', function(e) {{
      if (!editImgOn) return;
      var t = e.target;
      if (!t || !t.closest) return;
      if (t.closest('#mq-admin-bar') || t.closest('#mq-text-toolbar') || t.closest('#mq-mobile-nav-overlay')) return;

      var img = null;
      var grid2 = t.closest('[data-framer-name="Grid_2"]') || t.closest('.framer-yggjln');
      var contactCard = t.closest('.framer-xri6hp');

      if (t.tagName === 'IMG') {{
        /* Any image clicked directly: foreground OR section background */
        img = t;
      }} else if (grid2) {{
        img = grid2.querySelector('img[data-upload-slot="about-portrait"]') || grid2.querySelector('img');
      }} else if (contactCard) {{
        img = contactCard.querySelector('img[data-upload-slot="contact-photo"]') || contactCard.querySelector('img');
      }} else {{
        var linkEl = t.closest('a');
        if (linkEl) {{
          /* Card links: replace the card image; plain nav links keep working */
          img = linkEl.querySelector('img');
          if (!img) return;
        }} else {{
          /* Click on empty area / text of a section -> replace that section background */
          img = findSectionBgImg(t);
        }}
      }}

      if (img && !img.closest('#mq-admin-bar')) {{
        e.preventDefault();
        e.stopPropagation();
        activeImgTarget = img;
        forceHeroCutout = Boolean(PAGE_KEY === 'home' && (img.getAttribute('data-upload-slot') === 'hero-cutout' || (img.closest && img.closest('.framer-8u1f8n'))));
        fileInput.value = '';
        fileInput.click();
      }}
    }}, true);

    fileInput.addEventListener('change', function(e) {{
      var file = e.target.files && e.target.files[0];
      if (!file || !activeImgTarget) return;
      var isHeroImg = (PAGE_KEY === 'home') && (forceHeroCutout || activeImgTarget.getAttribute('data-upload-slot') === 'hero-cutout' || Boolean(activeImgTarget.closest && activeImgTarget.closest('.framer-8u1f8n')));
      forceHeroCutout = false;

      var reader = new FileReader();
      reader.onload = function(ev) {{
        var rawDataUrl = ev.target.result;
        if (isHeroImg) {{
          runAutoCutoutHero(rawDataUrl);
        }} else {{
          function sendToServer(finalDataUrl) {{
            activeImgTarget.removeAttribute('srcset');
            activeImgTarget.src = finalDataUrl;
            var k = activeImgTarget.getAttribute('data-mq-img-key') || 'img_1';
            var slot = activeImgTarget.getAttribute('data-upload-slot') || '';

            showSaveIndicator('⏳ Menyimpan gambar...');

            fetch('/api/save-image', {{
              method: 'POST',
              headers: {{ 'Content-Type': 'application/json' }},
              body: JSON.stringify({{
                page: PAGE_KEY,
                slot: slot,
                imgKey: k,
                dataUrl: finalDataUrl
              }})
            }})
              .then(function(r) {{ return r.json(); }})
              .then(function(res) {{
                if (res && res.ok) {{
                  var savedUrl = (res.url || finalDataUrl) + (res.url ? ('?t=' + Date.now()) : '');
                  activeImgTarget.src = savedUrl;
                  try {{
                    savedState.images[k] = savedUrl;
                    savedState.images[PAGE_KEY + '_' + k] = savedUrl;
                    if (slot) savedState.images[slot] = savedUrl;
                    persistState();
                  }} catch (err) {{}}
                  showSaveIndicator('✓ Gambar Tersimpan');
                }} else {{
                  throw new Error('Save failed');
                }}
              }})
              .catch(function(err) {{
                console.warn('Gagal simpan ke server:', err);
                showSaveIndicator('⚠️ Gagal simpan gambar');
              }});
          }}

          var testImg = new Image();
          testImg.onload = function() {{
            var maxDim = 2048;
            var w = testImg.naturalWidth || testImg.width;
            var h = testImg.naturalHeight || testImg.height;
            if (w > maxDim || h > maxDim) {{
              var scale = Math.min(maxDim / w, maxDim / h);
              var cvs = document.createElement('canvas');
              cvs.width = Math.round(w * scale);
              cvs.height = Math.round(h * scale);
              var ctx = cvs.getContext('2d');
              ctx.drawImage(testImg, 0, 0, cvs.width, cvs.height);
              sendToServer(cvs.toDataURL(file.type === 'image/png' ? 'image/png' : 'image/jpeg', 0.92));
            }} else {{
              sendToServer(rawDataUrl);
            }}
          }};
          testImg.onerror = function() {{
            sendToServer(rawDataUrl);
          }};
          testImg.src = rawDataUrl;
        }}
      }};
      reader.readAsDataURL(file);
    }});
  }}

{extra_js}

}})();
</script>
"""


# ==============================================================================
# 1. BUILD v2-home.html (from margot_raw.html)
# ==============================================================================
def build_home_page():
    with open(os.path.join(SCRATCH_DIR, "margot_raw.html"), "r", encoding="utf-8") as f:
        html = f.read()

    html = clean_common_framer_html(
        html,
        active_page="home",
        page_title="Shidy Nur Kholish — Digital Marketing & Creative Specialist"
    )

    # Replace PORTFOLIO giant title with clean .mq-char animated spans
    html = replace_div_p_inner(html, "framer-1hdwd6u", [make_char_spans("PORTFOLIO")])

    # Replace Margot's cutout portrait (nvzRiJxuaabq6G6x23s2hRxAyfc.png) with Shidy's cutout silhouette
    html = re.sub(
        r'<img[^>]+nvzRiJxuaabq6G6x23s2hRxAyfc\.png[^>]*>',
        f'<img data-upload-slot="hero-cutout" data-default-src="/assets/uploads/hero-cutout.png" data-mq-img-key="img_hero" decoding="async" src="{cutout_url}" alt="Shidy Nur Kholish Portfolio" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:bottom center;object-fit:contain">',
        html
    )

    # Replace Bio tagline (framer-ljvdu1 on Desktop, framer-1msb1te on Tablet/Mobile) WITH animated .mq-char spans!
    real_tagline = "Digital Marketing & Creative Specialist — Meta & Google Ads, Strategi Konten & Visual Design."
    html = replace_div_p_inner(html, "framer-ljvdu1", [make_char_spans(real_tagline)])
    html = replace_div_p_inner(html, "framer-1msb1te", [make_char_spans(real_tagline)])

    # Replace Location (framer-d6l0wz & framer-1ur66mr) WITH animated .mq-char spans!
    html = replace_div_p_inner(html, "framer-d6l0wz", [make_char_spans("Based in ✧ ✢ ✫ Kuta, Bali")])
    html = replace_div_p_inner(html, "framer-1ur66mr", [make_char_spans("Based in ✧ ✢ ✫ Kuta, Bali")])

    # Replace Name & Role (framer-1wj295d & framer-1px1lqw) WITH animated .mq-char spans!
    html = replace_div_p_inner(
        html,
        "framer-1wj295d",
        [make_char_spans("shidy ✻ kholish"), make_char_spans("Digital Marketing")]
    )
    html = replace_div_p_inner(
        html,
        "framer-1px1lqw",
        [make_char_spans("shidy ✻ kholish"), make_char_spans("Digital Marketing")]
    )

    # Hero Background slot
    default_home_bg = "https://framerusercontent.com/images/RJGpkgpTtSZw6m4HZgjoGDiAH98.png"
    home_hero_bg = uploads.get("home-hero-bg") or default_home_bg
    html = re.sub(
        r'<img[^>]+RJGpkgpTtSZw6m4HZgjoGDiAH98\.png[^>]*>',
        f'<img data-upload-slot="home-hero-bg" data-default-src="{default_home_bg}" data-mq-img-key="home_hero_bg" decoding="async" src="{home_hero_bg}" alt="Hero Background" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">',
        html
    )

    # Inject 4 Social Links (Instagram, LinkedIn, Threads, TikTok) with manual placement support
    html = inject_four_socials(html)

    # Inject CSS & Runtime JS
    html = html.replace("</head>", COMMON_ENHANCEMENTS_CSS + "\n</head>")
    html = html.replace("</body>", build_common_runtime_js("home") + "\n</body>")

    html = tag_static_keys(html, "home")
    for out_name in ("v2-home.html", "v2.html"):
        out_path = os.path.join(WORKSPACE_DIR, out_name)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"Built {out_name} ({len(html):,} bytes)")


# ==============================================================================
# 2. BUILD v2-work.html (from margot_work.html)
# ==============================================================================
def build_work_page():
    with open(os.path.join(SCRATCH_DIR, "margot_work.html"), "r", encoding="utf-8") as f:
        html = f.read()

    html = clean_common_framer_html(
        html,
        active_page="work",
        page_title="Work — Shidy Nur Kholish Portfolio"
    )

    # Main stage anchor
    html = html.replace(
        '<a as="a" class="framer-D4tq9 framer-16v1ena framer-v-16v1ena framer-ph0xho" data-framer-name="Figure-AI" href="./project-details/figure-ai"',
        '<a id="mq-work-stage" as="a" class="framer-D4tq9 framer-16v1ena framer-v-16v1ena framer-ph0xho" data-framer-name="Figure-AI" href="/project/performance-marketing"'
    )

    # 4 authentic project categories (Performance Marketing, Social Media, Photography, Graphic Design)
    # Tag each card image with data-upload-slot, data-default-src, data-mq-img-key
    work_cards = [
        ("framer-13q0nik", "https://framerusercontent.com/images/QBRWSy2I75Mr05BdrILRJlEPQ0.png?width=2006&height=1928", "project-1-thumb", "performance-marketing"),
        ("framer-y53e3o", "https://framerusercontent.com/images/puj414H595kzAhvt64oqA5ABww.png?width=1186&height=1430", "project-2-thumb", "social-media-marketing"),
        ("framer-1n55jnw", "https://framerusercontent.com/images/LTnOPpCgyRqaRh7fvSd4DPxOIE.jpg?width=1080&height=2418", "project-3-thumb", "photography"),
        ("framer-cj93o9", "https://framerusercontent.com/images/LhMDS3FVEOTl2C1W25A9eqXd8.png?width=1338&height=1740", "project-4-thumb", "graphic-design"),
    ]

    for card_cls, default_src, slot_id, p_slug in work_cards:
        cur_src = uploads.get(slot_id) or default_src
        pattern = re.compile(
            r'(<div class="' + re.escape(card_cls) + r'"[^>]*>.*?)(<img[^>]+>)(.*?</div>\s*</div>\s*</div>\s*</div>)',
            re.S
        )
        def repl_card_img(m, src_val=cur_src, def_s=default_src, s_id=slot_id, slg=p_slug):
            return (
                m.group(1)
                + f'<img data-upload-slot="{s_id}" data-default-src="{def_s}" data-mq-img-key="work_card_{slg}" decoding="async" src="{src_val}" alt="{slg}" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">'
                + m.group(3)
            )
        html = pattern.sub(repl_card_img, html, count=1)

    # Initial title
    html = replace_div_p_inner(html, "framer-y3ketf", [make_char_spans("performance marketing")])

    # Widen framer-y3ketf for centered titles
    html = html.replace(
        '.framer-D4tq9 .framer-y3ketf{white-space:pre-wrap;word-break:break-word;word-wrap:break-word;z-index:1;flex:none;width:348px;height:auto;position:absolute;top:50%;left:50%}',
        '.framer-D4tq9 .framer-y3ketf{white-space:pre-wrap;word-break:break-word;word-wrap:break-word;z-index:1;flex:none;width:92vw;max-width:1100px;height:auto;position:absolute;top:50%;left:50%}'
    )

    work_smooth_css = """
<style id="mq-work-smooth-css">
/* Give each of the 4 triggers a generous 75vh scroll height and hide unused triggers 5..7 & cards 4..6 */
.framer-EPAlv .framer-1pkji1h,
.framer-EPAlv .framer-co8cat,
.framer-EPAlv .framer-12frvba,
.framer-EPAlv .framer-n5ia0u {
  height: 75vh !important;
}
.framer-EPAlv .framer-1vcypof,
.framer-EPAlv .framer-1uz1o8a,
.framer-EPAlv .framer-1gk1fh7,
.framer-D4tq9 .framer-11ywm1l,
.framer-D4tq9 .framer-13h88pp,
.framer-D4tq9 .framer-rjpne7 {
  display: none !important;
}

/* Ensure sticky stage and 3D container handle wheel and touch fluidly */
.framer-1auh2b4,
#mq-work-stage,
.framer-1c9ddo,
.framer-1c9ddo * {
  touch-action: pan-y !important;
}
#mq-work-stage {
  cursor: pointer;
  transition: background-color 0.55s cubic-bezier(0.22, 1, 0.36, 1);
}
.framer-13q0nik,
.framer-y53e3o,
.framer-1n55jnw,
.framer-cj93o9 {
  will-change: transform, opacity;
  pointer-events: auto;
}
</style>
"""

    work_rolodex_js = """
  /* Smooth 3D Rolodex Physics for 4 Work Categories */
  var SLOTS = [
    { title: 'performance marketing', slug: 'performance-marketing', bg: 'rgba(0, 0, 0, 0)' },
    { title: 'social media marketing', slug: 'social-media-marketing', bg: 'rgb(116, 61, 255)' },
    { title: 'photography', slug: 'photography', bg: 'rgb(204, 29, 29)' },
    { title: 'graphic design', slug: 'graphic-design', bg: 'rgb(27, 204, 130)' }
  ];

  var midSelectors = [
    '.framer-13q0nik', /* slot 0: Performance Marketing */
    '.framer-y53e3o',  /* slot 1: Social Media Marketing */
    '.framer-1n55jnw', /* slot 2: Photography */
    '.framer-cj93o9'   /* slot 3: Graphic Design */
  ];
  var cardEls = midSelectors.map(function(sel) { return document.querySelector(sel); });

  var currentSlot = -1;
  var smoothProgress = 0;
  var targetProgress = 0;

  function updateActiveSlotMeta(slotIdx) {
    if (slotIdx < 0) slotIdx = 0;
    if (slotIdx >= SLOTS.length) slotIdx = SLOTS.length - 1;
    if (slotIdx === currentSlot) return;
    currentSlot = slotIdx;

    var info = SLOTS[slotIdx];
    var stage = document.getElementById('mq-work-stage');
    if (stage) {
      stage.style.backgroundColor = info.bg;
      stage.setAttribute('href', '/project/' + info.slug);
      var bgImgWrap = stage.querySelector('[data-framer-background-image-wrapper="true"]');
      if (bgImgWrap) {
        bgImgWrap.style.opacity = (slotIdx === 0) ? '1' : '0';
        bgImgWrap.style.transition = 'opacity 0.55s cubic-bezier(0.22, 1, 0.36, 1)';
      }
    }

    var titleP = document.querySelector('.framer-y3ketf p');
    if (titleP) {
      titleP.innerHTML = makeCharSpansJS(info.title);
    }
  }

  function computeTargetProgress() {
    var docEl = document.documentElement;
    var maxScroll = Math.max(1, docEl.scrollHeight - window.innerHeight);
    var raw = (window.scrollY / maxScroll) * (SLOTS.length - 1);
    if (raw < 0) raw = 0;
    if (raw > SLOTS.length - 1) raw = SLOTS.length - 1;
    targetProgress = raw;
  }

  function tickRolodex() {
    computeTargetProgress();
    smoothProgress += (targetProgress - smoothProgress) * 0.12;
    if (Math.abs(targetProgress - smoothProgress) < 0.0005) {
      smoothProgress = targetProgress;
    }

    cardEls.forEach(function(el, s) {
      if (!el) return;
      var diff = s - smoothProgress;
      var absDiff = Math.abs(diff);
      /* Smooth 3D rotation & depth interpolation */
      var rotX = Math.max(-90, Math.min(90, -diff * 90));
      var zOffset = (absDiff < 0.02) ? 1 : (-absDiff * 210);
      var yOffset = diff * 28;
      var opacity = Math.max(0, 1 - (absDiff * 0.85));
      el.style.transform = 'translate3d(0px, ' + yOffset.toFixed(2) + 'px, ' + zOffset.toFixed(2) + 'px) rotateX(' + rotX.toFixed(2) + 'deg)';
      el.style.opacity = opacity.toFixed(3);
    });

    var nearestSlot = Math.round(smoothProgress);
    updateActiveSlotMeta(nearestSlot);
    requestAnimationFrame(tickRolodex);
  }

  /* Listen to native window scroll immediately */
  window.addEventListener('scroll', computeTargetProgress, { passive: true });

  /* Make clicking a visible background card smoothly scroll directly to it */
  cardEls.forEach(function(el, idx) {
    if (!el) return;
    el.addEventListener('click', function(e) {
      if (idx !== currentSlot) {
        e.preventDefault();
        e.stopPropagation();
        var docEl = document.documentElement;
        var maxScroll = Math.max(1, docEl.scrollHeight - window.innerHeight);
        var targetY = (idx / (SLOTS.length - 1)) * maxScroll;
        window.scrollTo({ top: targetY, behavior: 'smooth' });
      }
    });
  });

  updateActiveSlotMeta(0);
  requestAnimationFrame(tickRolodex);
"""

    html = html.replace("</head>", COMMON_ENHANCEMENTS_CSS + work_smooth_css + "\n</head>")
    html = html.replace("</body>", build_common_runtime_js("work", work_rolodex_js) + "\n</body>")

    html = tag_static_keys(html, "work")
    out_path = os.path.join(WORKSPACE_DIR, "v2-work.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Built v2-work.html ({len(html):,} bytes)")


# ==============================================================================
# 3. BUILD v2-about.html (from margot_about.html)
# ==============================================================================
def build_about_page():
    with open(os.path.join(SCRATCH_DIR, "margot_about.html"), "r", encoding="utf-8") as f:
        html = f.read()

    html = clean_common_framer_html(
        html,
        active_page="about",
        page_title="About — Shidy Nur Kholish Portfolio"
    )

    # 1. Experience Counter -> 4+
    html = html.replace(
        '<span style="color:rgb(255, 255, 255)"></span><span>0</span>',
        '<span style="color:rgb(255, 255, 255)">4</span><span style="font-size:64px">+</span>'
    )

    # 2. Services tags (from index.html real skills)
    html = replace_div_p_inner(html, "framer-rnjhhn", ["META ✤ ADS"])
    html = replace_div_p_inner(html, "framer-10ooia5", ["BRAND ❊"])
    html = replace_div_p_inner(html, "framer-nis2xg", ["SOCIAL ✪"])
    html = replace_div_p_inner(html, "framer-wh4qbz", ["DESIGN ✦ PHOTO"])

    # 3. Grid_2 Center Portrait Card (replace x4iaytwYLu0SFEMa6vkHMao05fA.png with Shidy's about-portrait)
    default_portrait = "https://framerusercontent.com/images/x4iaytwYLu0SFEMa6vkHMao05fA.png"
    about_portrait_src = uploads.get("about-portrait") or default_portrait
    html = re.sub(
        r'<img[^>]+x4iaytwYLu0SFEMa6vkHMao05fA\.png[^>]*>',
        f'<img data-upload-slot="about-portrait" data-default-src="{default_portrait}" data-mq-img-key="about_portrait" decoding="async" src="{about_portrait_src}" alt="Shidy Nur Kholish" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center top;object-fit:cover">',
        html
    )

    # Top location label on Grid_2
    html = replace_div_p_inner(html, "framer-1mcwad5", ["Based in ❤︎ Kuta, Bali"])

    # Name & Role on Grid_2
    html = replace_div_p_inner(html, "framer-s438rz", [make_char_spans("shidy ✻")])
    html = replace_div_p_inner(
        html,
        "framer-1gc1v6m",
        [make_char_spans("kholish"), make_char_spans("Digital Marketing")]
    )

    # Bio paragraph on Grid_2 (exact bio from index.html)
    real_bio = (
        "Profesional pemasaran digital dan kreatif yang adaptif serta berorientasi pada hasil "
        "(growth-driven), dengan latar belakang kuat di bidang desain komunikasi visual dan produksi multimedia."
    )
    html = replace_div_p_inner(html, "framer-1p4rgh3", [real_bio])

    # Stacks ❤︎ Tools card background
    default_tools_bg = "https://framerusercontent.com/images/BST9oz3M3lAs0mvZBpXLaY5tNI.jpg?width=1200&height=2133"
    about_tools_bg = uploads.get("about-tools-bg") or default_tools_bg
    html = re.sub(
        r'<img[^>]+BST9oz3M3lAs0mvZBpXLaY5tNI\.jpg[^>]*>',
        f'<img data-upload-slot="about-tools-bg" data-default-src="{default_tools_bg}" data-mq-img-key="about_tools_bg" decoding="async" src="{about_tools_bg}" alt="about stack" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">',
        html
    )

    # Work experience card background
    default_exp_bg = "https://framerusercontent.com/images/lMwr2LV9A9DWfuFOPRLEvyqdPs.png"
    about_exp_bg = uploads.get("about-experience-bg") or default_exp_bg
    html = re.sub(
        r'<img[^>]+lMwr2LV9A9DWfuFOPRLEvyqdPs\.png[^>]*>',
        f'<img data-upload-slot="about-experience-bg" data-default-src="{default_exp_bg}" data-mq-img-key="about_exp_bg" decoding="async" src="{about_exp_bg}" alt="Work experience" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">',
        html
    )

    # 4. Weather Card (Kuta, Bali)
    html = replace_div_p_inner(html, "framer-a5qruy", [make_char_spans("29")])
    html = replace_div_p_inner(html, "framer-o2n3zm", [make_char_spans("Mostly")])
    html = replace_div_p_inner(html, "framer-ximhmy", [make_char_spans("Sunny")])
    html = replace_div_p_inner(html, "framer-pli3ly", [" ✧ BALI ✧ "])

    # 5. Work Experience Table (framer-1ylxbs7) — WITHOUT YEARS (hapus tahunnya)
    # Row 1: Digital Marketing | Pertama Property
    html = replace_div_p_inner(html, "framer-xbtf3", [""])
    html = replace_div_p_inner(html, "framer-183mx8g", ["Digital Marketing"])
    html = replace_div_p_inner(html, "framer-10me882", ["Pertama Property"])

    # Row 2: Creative Marketing | Urban Group
    html = replace_div_p_inner(html, "framer-xys3l3", [""])
    html = replace_div_p_inner(html, "framer-3qvprk", ["Creative Marketing"])
    html = replace_div_p_inner(html, "framer-6g5nmi", ["Urban Group"])

    # Row 3: Photography | Duty Free ID
    html = replace_div_p_inner(html, "framer-16k34yb", [""])
    html = replace_div_p_inner(html, "framer-18swahu", ["Photography"])
    html = replace_div_p_inner(html, "framer-zz2501", ["Duty Free ID"])

    # Add Row 4: Marketing & Design | Serenity Eco (without year!)
    row4_html = (
        '<div class="framer-12u1zzh" data-framer-name="Divider"></div>'
        '<div class="framer-5myopn" data-framer-name="21-22">'
        '<div class="framer-18swahu" data-framer-component-type="RichTextContainer" style="transform:none">'
        '<p class="framer-text" data-mq-text-key="p_35" style="--font-selector:Q1VTVE9NO05ldWUgTW9udHJlYWwgUmVndWxhcg==;--framer-font-family:&quot;Neue Montreal Regular&quot;, &quot;Neue Montreal Regular Placeholder&quot;, sans-serif;--framer-font-size:12px;--framer-text-alignment:left;--framer-text-color:rgb(255, 255, 255)">Marketing &amp; Design</p>'
        '</div>'
        '<div class="framer-zz2501" data-framer-component-type="RichTextContainer" style="transform:none">'
        '<p class="framer-text" data-mq-text-key="p_36" style="--font-selector:Q1VTVE9NO05ldWUgTW9udHJlYWwgUmVndWxhcg==;--framer-font-family:&quot;Neue Montreal Regular&quot;, &quot;Neue Montreal Regular Placeholder&quot;, sans-serif;--framer-font-size:12px;--framer-text-alignment:right;--framer-text-color:rgb(255, 255, 255)">Serenity Eco</p>'
        '</div>'
        '</div>'
        '<div class="framer-12u1zzh" data-framer-name="Divider"></div>'
    )
    html = html.replace('<div class="framer-12u1zzh" data-framer-name="Divider"></div>', row4_html, 1)

    about_noyear_css = """
<style id="mq-about-noyear-css">
/* 1. Hide removed year column */
.framer-xbtf3,
.framer-xys3l3,
.framer-16k34yb {
  display: none !important;
}

/* 2. Equalize Card Dimensions between Grid_2 (Portrait Card) and Work Experience Card (.framer-1ylxbs7) */
.framer-yggjln,
.framer-1ylxbs7 {
  border-radius: 8px !important;
  overflow: hidden !important;
  position: relative !important;
}

/* Desktop: Equal height (100% flex column) */
@media (min-width: 1024px) {
  .framer-yggjln,
  .framer-1ylxbs7 {
    height: 100% !important;
    min-height: 100% !important;
    max-height: 900px !important;
    flex: 1 0 0 !important;
    width: 1px !important;
  }
}

/* Tablet: Matched height */
@media (min-width: 810px) and (max-width: 1023.98px) {
  .framer-yggjln,
  .framer-1ylxbs7 {
    width: 100% !important;
    height: 480px !important;
    min-height: 480px !important;
    max-height: 480px !important;
    flex: none !important;
  }
}

/* Mobile: Matched height */
@media (max-width: 809.98px) {
  .framer-yggjln,
  .framer-1ylxbs7 {
    width: 100% !important;
    height: 492px !important;
    min-height: 492px !important;
    max-height: 492px !important;
    flex: none !important;
  }
}

/* 3. Work Experience card internal alignment */
.framer-1ylxbs7 {
  display: flex !important;
  flex-direction: column !important;
  justify-content: flex-end !important;
  align-items: center !important;
  padding: 0 16px 20px !important;
  box-sizing: border-box !important;
}
.framer-1ylxbs7 > [data-framer-background-image-wrapper="true"] {
  position: absolute !important;
  inset: 0 !important;
  width: 100% !important;
  height: 100% !important;
  border-radius: inherit !important;
  overflow: hidden !important;
}
.framer-1ylxbs7 > [data-framer-background-image-wrapper="true"] img {
  width: 100% !important;
  height: 100% !important;
  object-fit: cover !important;
  object-position: center !important;
  display: block !important;
}
.framer-1ylxbs7 .framer-1o3juo6 {
  width: 100% !important;
  max-width: 360px !important;
  position: relative !important;
  z-index: 2 !important;
  margin: 0 auto !important;
}

/* 4. Consistent Experience Rows */
.framer-19hp158,
.framer-1bf7ki5,
.framer-5myopn {
  display: flex !important;
  flex-direction: row !important;
  justify-content: space-between !important;
  align-items: center !important;
  width: 100% !important;
  padding: 8px 12px !important;
  border-radius: 18px !important;
  box-sizing: border-box !important;
}
.framer-183mx8g,
.framer-3qvprk,
.framer-18swahu {
  flex: 1 1 auto !important;
}
.framer-10me882,
.framer-6g5nmi,
.framer-zz2501 {
  flex: 0 0 auto !important;
}
.framer-183mx8g p,
.framer-3qvprk p,
.framer-18swahu p {
  text-align: left !important;
  --framer-text-alignment: left !important;
  font-size: 12px !important;
  --framer-font-size: 12px !important;
  margin: 0 !important;
}
.framer-10me882 p,
.framer-6g5nmi p,
.framer-zz2501 p {
  text-align: right !important;
  --framer-text-alignment: right !important;
  font-size: 12px !important;
  --framer-font-size: 12px !important;
  margin: 0 !important;
}
</style>
"""

    # Inject CSS & Runtime JS
    html = html.replace("</head>", COMMON_ENHANCEMENTS_CSS + about_noyear_css + "\n</head>")
    html = html.replace("</body>", build_common_runtime_js("about") + "\n</body>")

    html = tag_static_keys(html, "about")
    out_path = os.path.join(WORKSPACE_DIR, "v2-about.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Built v2-about.html ({len(html):,} bytes)")


# ==============================================================================
# 4. BUILD v2-contact.html (from margot_contact.html)
# ==============================================================================
def build_contact_page():
    with open(os.path.join(SCRATCH_DIR, "margot_contact.html"), "r", encoding="utf-8") as f:
        html = f.read()

    html = clean_common_framer_html(
        html,
        active_page="contact",
        page_title="Contact — Shidy Nur Kholish Portfolio"
    )

    # Contact Background slot
    default_contact_bg = "https://framerusercontent.com/images/yVaP7Gvi5kiXe2nrqUCEJVpdr7A.png?width=2172&height=1206"
    contact_bg_src = uploads.get("contact-bg") or default_contact_bg
    html = re.sub(
        r'<img[^>]+yVaP7Gvi5kiXe2nrqUCEJVpdr7A\.png[^>]*>',
        f'<img data-upload-slot="contact-bg" data-default-src="{default_contact_bg}" data-mq-img-key="contact_bg" decoding="async" src="{contact_bg_src}" alt="Contact Background" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">',
        html
    )

    # Contact photo card
    default_contact_photo = "https://framerusercontent.com/images/gmgt3uFPgUR0HMEPtrbEqnh8WuA.png?width=1262&height=1526"
    contact_photo_src = uploads.get("contact-photo") or default_contact_photo
    html = re.sub(
        r'<img[^>]+gmgt3uFPgUR0HMEPtrbEqnh8WuA\.png[^>]*>',
        f'<img data-upload-slot="contact-photo" data-default-src="{default_contact_photo}" data-mq-img-key="contact_photo" decoding="async" src="{contact_photo_src}" alt="Shidy Nur Kholish Contact" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">',
        html
    )

    # Replace email (hello@margot-quinn.com -> shidy354@gmail.com from index.html)
    html = re.sub(
        r'href="https://login\.microsoftonline\.com[^"]*"',
        'href="mailto:shidy354@gmail.com"',
        html
    )
    html = html.replace("hello@margot-quinn.com", "shidy354@gmail.com")

    # Replace phone (+212 455 563 -> +6282-22163-9534 from index.html)
    html = html.replace('href="tel:+1 988636474"', 'href="https://wa.me/6282221639534"')
    html = html.replace("+212 455 563", "+6282-22163-9534")

    # Replace form with static Personal Information cards in the exact same Framer visual format (without Submit button!)
    def make_info_row(label_text, value_text):
        return (
            f'<label class="framer-h0eon5" data-framer-name="{label_text}">'
            f'<div class="framer-9hlhfl" data-framer-component-type="RichTextContainer" style="transform:none">'
            f'<p style="--font-selector:SW50ZXItTWVkaXVt;--framer-font-family:&quot;Inter&quot;, &quot;Inter Placeholder&quot;, sans-serif;--framer-font-size:12px;--framer-font-weight:500;--framer-text-color:rgba(255, 255, 255, 0.72)" class="framer-text">{label_text}</p>'
            f'</div>'
            f'<div class="framer-form-text-input framer-form-input-wrapper framer-rza5ln framer-form-text-input-type" style="display:flex;align-items:center;padding:0 14px;height:42px;border-radius:4px;background:rgba(187, 187, 187, 0.12);border:1px solid rgba(255, 255, 255, 0.14)">'
            f'<p class="framer-text" style="--font-selector:Q1VTVE9NO05ldWUgTW9udHJlYWwgUmVndWxhcg==;--framer-font-family:&quot;Neue Montreal Regular&quot;, &quot;Neue Montreal Regular Placeholder&quot;, sans-serif;--framer-font-size:14px;--framer-text-color:rgb(255, 255, 255);margin:0;width:100%">{value_text}</p>'
            f'</div>'
            f'</label>'
        )

    personal_info_block = (
        '<div class="framer-1e0t9tn" data-framer-name="Personal Information">'
        + make_info_row("Full Name", "Shidy Nur Kholish")
        + make_info_row("Specialization", "Digital Marketing &amp; Creative Specialist")
        + make_info_row("Email Address", "shidy354@gmail.com")
        + make_info_row("Phone / WhatsApp", "+62 822-2163-9534")
        + make_info_row("Location", "Kuta, Bali — Indonesia")
        + '</div>'
    )

    html = re.sub(
        r'<form class="framer-1e0t9tn">.*?</form>',
        personal_info_block,
        html,
        flags=re.S
    )

        # Hero Background slot
    home_hero_bg = uploads.get("home-hero-bg", "https://framerusercontent.com/images/RJGpkgpTtSZw6m4HZgjoGDiAH98.png")
    html = re.sub(
        r'<img[^>]+RJGpkgpTtSZw6m4HZgjoGDiAH98\.png[^>]*>',
        f'<img data-upload-slot="home-hero-bg" decoding="async" src="{home_hero_bg}" alt="Hero Background" style="display:block;width:100%;height:100%;border-radius:inherit;corner-shape:inherit;object-position:center;object-fit:cover">',
        html
    )

    # Inject 4 Social Links (Instagram, LinkedIn, Threads, TikTok) with manual placement support
    html = inject_four_socials(html)

    html = html.replace("</head>", COMMON_ENHANCEMENTS_CSS + "\n</head>")
    html = html.replace("</body>", build_common_runtime_js("contact") + "\n</body>")

    html = tag_static_keys(html, "contact")
    out_path = os.path.join(WORKSPACE_DIR, "v2-contact.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Built v2-contact.html ({len(html):,} bytes)")


# ==============================================================================
# 5. BUILD v2-project.html (from margot_project.html)
# ==============================================================================
def build_project_page():
    with open(os.path.join(SCRATCH_DIR, "margot_project.html"), "r", encoding="utf-8") as f:
        html = f.read()

    html = clean_common_framer_html(
        html,
        active_page="project",
        page_title="Project Details — Shidy Nur Kholish Portfolio"
    )

    p1_modals = modal_images.get("#project-1", [])
    p1_cover = uploads.get("project-1-thumb", "")
    p2_cover = uploads.get("project-2-thumb", "")
    p4_cover = uploads.get("project-4-thumb", "")
    p5_cover = uploads.get("project-5-thumb", "")

    margot_img_1 = "https://framerusercontent.com/images/QBRWSy2I75Mr05BdrILRJlEPQ0.png"
    margot_img_2 = "https://framerusercontent.com/images/jQ2yL9asf5zfbA0uXGqxBaayB1I.png"
    margot_img_3 = "https://framerusercontent.com/images/ZWTyXvcmnpCuRu1lLR90YmK3K8I.png"
    margot_img_4 = "https://framerusercontent.com/images/sBKu6ex2qgnGWdIGBGSlqEx4E.png"
    margot_img_5 = "https://framerusercontent.com/images/DiOickccrMLZB76F5aGM3pXo74I.png"
    margot_img_6 = "https://framerusercontent.com/images/VYfZg2TkGtsL9TRfcHR7ZyFpv2o.png"

    perf_mkt_entry = {
        "year": "Performance Marketing",
        "client": "Beraban Luxury Loft, Casaverde, Abadi, dan Elle Villas Seminyak (Pertama Property)",
        "title": "PERFORMANCE MARKETING",
        "intro": (
            "Merancang, mengeksekusi, dan mengoptimasi strategi paid traffic/ads (Meta Ads & Google Ads) "
            "berfokus pada lead generation berkualitas tinggi untuk penjualan unit villa, loft, dan proyek properti premium."
        ),
        "details": (
            "Memantau dan menganalisis performa kampanye iklan secara berkala (CPL, ROAS, CTR, conversion rate), "
            "menyusun strategi creative marketing & copywriting persuasif, serta berkolaborasi erat dengan tim sales/in-house agent "
            "hingga tahap site visit dan transaksi (closing)."
        ),
        "next_slug": "social-media-marketing",
        "images": [
            p1_cover,
            p1_modals[0] if len(p1_modals) > 0 else p1_cover,
            p1_modals[1] if len(p1_modals) > 1 else p1_cover,
            p1_modals[2] if len(p1_modals) > 2 else p1_cover,
            p1_modals[3] if len(p1_modals) > 3 else p1_cover,
            p1_cover,
        ]
    }

    social_mkt_entry = {
        "year": "Social Media Marketing",
        "client": "Urban Group Indonesia (Mandatory, Mooiz, MS Kids) & Circle Vape",
        "title": "SOCIAL MEDIA MARKETING",
        "intro": (
            "Bertanggung jawab atas strategi creative marketing, manajemen media sosial, perencanaan konten digital, "
            "serta manajemen Key Opinion Leader (KOL)."
        ),
        "details": (
            "Merancang materi visual terintegrasi: konten feed/story/reels media sosial, kampanye digital interaktif, "
            "hingga penguatan identitas visual promosi brand."
        ),
        "next_slug": "photography",
        "images": [
            p2_cover,
            margot_img_2,
            margot_img_3,
            margot_img_4,
            margot_img_5,
            p2_cover,
        ]
    }

    photo_entry = {
        "year": "Photography",
        "client": "Duty Free Indonesia",
        "title": "PHOTOGRAPHY",
        "intro": "Photography & Visual Documentation — Duty Free Indonesia.",
        "details": "Dokumentasi fotografi komersial, produk, dan lifestyle untuk kebutuhan kampanye visual brand.",
        "next_slug": "graphic-design",
        "images": [
            margot_img_1,
            margot_img_2,
            margot_img_3,
            margot_img_4,
            margot_img_5,
            margot_img_6,
        ]
    }

    graphic_design_entry = {
        "year": "Graphic Design",
        "client": "Serenity Eco Guesthouse, Urban Group POSM & Visual Branding",
        "title": "GRAPHIC DESIGN",
        "intro": (
            "Merancang aset komunikasi visual digital dan cetak untuk kebutuhan promosi hospitality, wellness, "
            "retail POSM, booth event, flyer, brosur, dan rak display produk."
        ),
        "details": (
            "Mengembangkan materi desain grafis terpadu guna meningkatkan eksposur brand dan daya tarik visual "
            "di berbagai touchpoint online maupun offline."
        ),
        "next_slug": "performance-marketing",
        "images": [
            p4_cover,
            p5_cover,
            margot_img_3,
            margot_img_4,
            margot_img_5,
            p4_cover,
        ]
    }

    projects_db = {
        "performance-marketing": perf_mkt_entry,
        "social-media-marketing": social_mkt_entry,
        "photography": photo_entry,
        "graphic-design": graphic_design_entry,
        # Margot slug aliases
        "figure-ai": perf_mkt_entry,
        "skyline": social_mkt_entry,
        "metropolis": photo_entry,
        "broadway": graphic_design_entry,
        "vortex": perf_mkt_entry,
        "streetlight": social_mkt_entry,
        "soundscapes": photo_entry,
        # Keep compatibility aliases for old slugs
        "pertama-property": perf_mkt_entry,
        "urban-group-indonesia": social_mkt_entry,
        "duty-free-indonesia": photo_entry,
        "serenity-eco-guesthouse": graphic_design_entry,
        "other-projects": graphic_design_entry,
    }

    # Widen project title container (.framer-1pje7xa) so longer titles fit cleanly
    html = html.replace(
        '.framer-UEmye .framer-1pje7xa{white-space:pre;',
        '.framer-UEmye .framer-1pje7xa{white-space:normal;text-align:center;'
    )

    project_runtime_js = f"""
  var PROJECTS_DB = {json.dumps(projects_db, ensure_ascii=False)};
  var pathParts = location.pathname.replace(/\\/+$/, '').split('/');
  var slug = pathParts[pathParts.length - 1] || 'performance-marketing';
  if (!PROJECTS_DB[slug]) {{
    slug = 'performance-marketing';
  }}
  var data = PROJECTS_DB[slug];

  function setDivText(cls, fieldName, txt, asChars) {{
    var p = document.querySelector('.' + cls + ' p');
    if (!p) return;
    var scopedKey = 'proj_' + slug + '_' + fieldName;
    p.setAttribute('data-mq-text-key', scopedKey);
    if (savedState.texts && savedState.texts[scopedKey] !== undefined) {{
      txt = savedState.texts[scopedKey];
    }}
    if (asChars) {{
      p.setAttribute('data-mq-animated', '1');
      p.innerHTML = makeCharSpansJS(txt);
    }} else {{
      p.textContent = txt;
    }}
    if (savedState.fontSizes && savedState.fontSizes[scopedKey]) {{
      var fs = String(savedState.fontSizes[scopedKey]).trim();
      if (fs && !fs.endsWith('px')) fs += 'px';
      p.style.setProperty('font-size', fs, 'important');
      p.style.setProperty('--framer-font-size', fs, 'important');
    }}
    if (savedState.links && savedState.links[scopedKey]) {{
      var l = savedState.links[scopedKey];
      if (l && l !== '#' && l !== 'none' && l !== 'hapus') {{
        p.innerHTML = '<a href="' + l + '" target="_blank" rel="noopener">' + txt + '</a>';
      }}
    }}
  }}

  setDivText('framer-eoykxn', 'year', data.year, false);
  setDivText('framer-z4fsce', 'client', data.client, false);
  setDivText('framer-1pje7xa', 'title', data.title, true);
  setDivText('framer-1vl3u0n', 'intro', data.intro, false);
  setDivText('framer-5tvt6s', 'details', data.details, false);
  setDivText('framer-1d2pe5t', 'footer_title', data.title, false);
  setDivText('framer-1ky2vjr', 'footer_year', data.year, false);

  /* Update Next Project link if present */
  document.querySelectorAll('a[href*="project-details"], a[href*="/project/"]').forEach(function(a) {{
    if (data.next_slug) {{
      a.setAttribute('href', '/project/' + data.next_slug);
    }}
  }});

  /* Populate the 6 project showcase image slots with slug-scoped slots */
  var imgContainers = [
    '.framer-101kc94 img',
    '.framer-1ibbx4h img',
    '.framer-vdepma img',
    '.framer-4u0u0e img',
    '.framer-3lfilt img',
    '.framer-euzgch img'
  ];
  imgContainers.forEach(function(sel, idx) {{
    var img = document.querySelector(sel);
    if (!img) return;
    var slotName = 'proj-' + slug + '-img-' + idx;
    var imgKeyName = 'proj_' + slug + '_img_' + idx;
    var defImg = (data.images && data.images[idx]) ? data.images[idx] : '';
    img.setAttribute('data-upload-slot', slotName);
    img.setAttribute('data-mq-img-key', imgKeyName);
    if (defImg) img.setAttribute('data-default-src', defImg);
    var customSrc = (savedState.images && (savedState.images[slotName] || savedState.images[imgKeyName] || savedState.images['project_' + imgKeyName])) || defImg;
    if (customSrc) {{
      img.removeAttribute('srcset');
      img.src = customSrc;
    }}
  }});
"""

    html = html.replace("</head>", COMMON_ENHANCEMENTS_CSS + "\n</head>")
    html = html.replace("</body>", build_common_runtime_js("project", project_runtime_js) + "\n</body>")

    html = tag_static_keys(html, "project")
    out_path = os.path.join(WORKSPACE_DIR, "v2-project.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Built v2-project.html ({len(html):,} bytes)")


if __name__ == "__main__":
    build_home_page()
    build_work_page()
    build_about_page()
    build_contact_page()
    build_project_page()
