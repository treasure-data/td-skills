#!/usr/bin/env python3
"""Check a static site folder against Engage Studio Landing Page package rules.

Usage: python3 -I check_site.py <site_dir>
Exit 1 on errors; warnings are printed but do not fail.
"""
import os
import re
import sys

MAX_FILES, MAX_FILE, MAX_TOTAL = 1000, 20 * 1024 ** 2, 100 * 1024 ** 2
# Docs: HTML, CSS, JavaScript, common image/font files, JSON, text, XML, web manifests
ALLOWED = {
    ".html", ".htm", ".css", ".js", ".mjs", ".json", ".txt", ".xml", ".webmanifest",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".ico",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
}
ROOT_ABS = re.compile(r"""(?:src|href|action)\s*=\s*["'](/(?!/)[^"']*)["']|url\(\s*["']?(/(?!/)[^)"']*)""", re.I)
# Only loaded resources (src=, <link href=>, CSS url()) are mixed content; plain <a href="http://"> links are fine
HTTP_ASSET = re.compile(r"""(?:\bsrc\s*=\s*|<link\b[^>]*?\bhref\s*=\s*)["'](http://[^"']+)["']|url\(\s*["']?(http://[^)"']+)""", re.I)


def main(site):
    errors, warnings = [], []
    if not os.path.isfile(os.path.join(site, "index.html")):
        errors.append("index.html is missing at the site root (ZIP root must hold index.html)")

    files, total = [], 0
    for root, dirs, names in os.walk(site):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        rel_dir = os.path.relpath(root, site)
        htmls = [n for n in names if n.lower().endswith((".html", ".htm"))]
        if rel_dir != "." and htmls and "index.html" not in names:
            warnings.append(f"{rel_dir}/ has HTML but no index.html; the URL {rel_dir}/ will return 404")
        for n in names:
            if n.startswith("."):
                warnings.append(f"hidden file skipped from the ZIP: {os.path.join(rel_dir, n)}")
                continue
            path = os.path.join(root, n)
            rel = os.path.normpath(os.path.join(rel_dir, n))
            size = os.path.getsize(path)
            files.append(rel)
            total += size
            ext = os.path.splitext(n)[1].lower()
            if ext not in ALLOWED:
                warnings.append(f"{rel}: '{ext or 'no extension'}' may not be on the upload allowlist")
            if size > MAX_FILE:
                errors.append(f"{rel}: {size / 1024 ** 2:.1f} MB exceeds 20 MB per file")
            if ext in (".html", ".htm", ".css", ".js"):
                text = open(path, encoding="utf-8", errors="replace").read()
                for m in ROOT_ABS.finditer(text):
                    p = m.group(1) or m.group(2)
                    warnings.append(f"{rel}: root-absolute path '{p}' resolves to the domain root, not this slug; use a relative path")
                for m in HTTP_ASSET.finditer(text):
                    warnings.append(f"{rel}: http:// asset '{m.group(1) or m.group(2)}' is mixed content on the HTTPS page; use https:// or bundle it")
                if n == "config.js":
                    if "REPLACE_" in text:
                        warnings.append(f"{rel}: still contains a REPLACE_ placeholder")
                    if re.search(r"""write_key\s*:\s*["']TD1\s""", text, re.I):
                        warnings.append(f"{rel}: write_key starts with 'TD1 '; paste the key only")

    if len(files) > MAX_FILES:
        errors.append(f"{len(files)} files exceeds the 1,000-file limit")
    if total > MAX_TOTAL:
        errors.append(f"{total / 1024 ** 2:.1f} MB total exceeds 100 MB")

    print(f"{len(files)} files, {total / 1024:.1f} KB total")
    for w in warnings:
        print("WARN  " + w)
    for e in errors:
        print("ERROR " + e)
    print("OK" if not errors else "FAILED")
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage: check_site.py <site_dir>")
    sys.exit(main(sys.argv[1]))
