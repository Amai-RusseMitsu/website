"""Builds the website from the small source files in content/.

    python build.py                          rebuild every page
    python build.py new post "My title"      start a new blog post
    python build.py new book "Book title"    start a new book review

WHERE THINGS LIVE
    content/pages/*.html   Home, Research and CV. Plain HTML for the middle of the page only.
    content/posts/*.md     One file per blog post.
    content/books/*.md     One file per book review. _intro.md is the text above the list.
    templates/base.html    The header, navigation and footer shared by every page.
    css/site.css           All styling.
    scholar.py             Weekly Google Scholar numbers and their charts (data/scholar.json).

The .html files in the site root and in posts/ are generated. Do not edit them by
hand: change the source file, run "python build.py", then commit and push.

WRITING AN ARTICLE
    Each .md file starts with a few "key: value" lines, then a line with just ---,
    then the text. Leave a blank line between paragraphs.

        title: Atomic Habits
        author: James Clear
        date: 2023-08-30
        cover: bookclub/books/atomic_habits.jpg
        ---
        First paragraph.

        ## A sub-heading
        1. A numbered point        (or "- " for a bullet)
        **bold**, *italic*, [a link](https://example.com), `code`

    Any block that starts with "<" is kept as raw HTML, so images and embeds work.
    Posts may also set "summary:" (shown in the list) and "label:".

Needs only Python 3; no packages to install.
"""

import datetime
import html
import re
import sys
from pathlib import Path

import scholar

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
MARKER = "<!-- GENERATED FILE."

SITE_NAME = "Russell YANG Qi Xun"       # shown in the banner
TAB_NAME = "Russell Yang"               # shown in the browser tab, after the page name
FOOTER_NAME = "Russell YANG Qi Xun"      # shown in the copyright line
TAGLINE = "Physicist"
NAV = [("Home", "index.html"), ("Research", "research.html"), ("CV", "cv.html"),
       ("Blog", "blog.html"), ("Book Club", "bookclub.html")]

# How many articles go on one list page. A page takes up to "most" articles, but
# stops early (never below "least") once it would pass "words" words of text.
BLOG_PAGE = {"most": 4, "least": 3, "words": 150}     # counts the summaries shown
BOOK_PAGE = {"most": 5, "least": 3, "words": 1100}    # counts the full reviews

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


# ---------------------------------------------------------------- reading

def read_source(path):
    """Split a source file into its "key: value" header and its body."""
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    meta = {}
    if "\n---\n" in text:
        head, text = text.split("\n---\n", 1)
        for line in head.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip().lower()] = value.strip()
    return meta, text.strip()


def parse_date(meta, path):
    try:
        return datetime.date.fromisoformat(meta["date"])
    except (KeyError, ValueError):
        sys.exit(f"{path.relative_to(ROOT)}: needs a line like 'date: 2026-12-31'")


def nice_date(d):
    return f"{d.day} {MONTHS[d.month - 1][:3]} {d.year}"


# ---------------------------------------------------------------- markdown

def esc(text):
    return html.escape(text, quote=True)


def inline(text):
    text = re.sub(r"&(?!#?\w+;)", "&amp;", text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)

    def link(m):
        external = m.group(2).startswith("http")
        extra = ' target="_blank" rel="noopener"' if external else ""
        return f'<a href="{m.group(2)}"{extra}>{m.group(1)}</a>'

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"<em>\1</em>", text)
    return text


def markdown(text):
    """A small Markdown subset: paragraphs, ## headings, lists, raw HTML blocks."""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.rstrip() for l in block.strip().splitlines()]
        if not lines:
            continue
        first = lines[0].lstrip()
        if first.startswith("<"):
            out.append("\n".join(lines))
        elif first.startswith("### "):
            out.append(f"<h3>{inline(first[4:])}</h3>")
        elif first.startswith("## "):
            out.append(f"<h2>{inline(first[3:])}</h2>")
        elif re.match(r"(\d+\.|[-*])\s+", first):
            tag = "ol" if first[0].isdigit() else "ul"
            items = []
            for line in lines:
                m = re.match(r"\s*(?:\d+\.|[-*])\s+(.*)", line)
                if m:
                    items.append(m.group(1))
                elif items:
                    items[-1] += " " + line.strip()
            body = "\n".join(f"  <li>{inline(i)}</li>" for i in items)
            out.append(f"<{tag}>\n{body}\n</{tag}>")
        else:
            out.append(f"<p>{inline(' '.join(l.strip() for l in lines))}</p>")
    return "\n".join(out)


def word_count(markup):
    return len(re.sub(r"<[^>]+>", " ", markup).split())


def indent(markup, spaces):
    pad = " " * spaces
    return "\n".join(pad + line if line else line for line in markup.split("\n"))


# ---------------------------------------------------------------- pages

def render(out_path, source, content, title="", description="", active=""):
    """Wrap content in the shared template and write it to out_path."""
    out = ROOT / out_path
    root = "../" * (len(Path(out_path).parts) - 1)
    nav = "\n".join(
        '      <a href="{}{}"{}>{}</a>'.format(root, href, ' aria-current="page"' if name == active else "", name)
        for name, href in NAV)
    footer = " &middot; ".join(f'<a href="{root}{href}">{name}</a>' for name, href in NAV if name != active)
    values = {
        "source": source,
        "page_title": f"{esc(title)} | {TAB_NAME}" if title else TAB_NAME,
        "description": esc(description),
        "nav": nav,
        "site_name": SITE_NAME,
        "footer_name": FOOTER_NAME,
        "tagline": TAGLINE,
        "content": indent(content.strip("\n"), 4),
        "footer_links": footer,
        "year": str(datetime.date.today().year),
        "root": root,
    }
    page = (ROOT / "templates" / "base.html").read_text(encoding="utf-8")
    for key, value in values.items():
        page = page.replace("{{" + key + "}}", value)
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    return out


def split_pages(items, most, least, words):
    """Group articles into list pages; see BLOG_PAGE / BOOK_PAGE above."""
    pages, current, total = [], [], 0
    for item in items:
        full = len(current) >= most or (len(current) >= least and total + item["words"] > words)
        if current and full:
            pages.append(current)
            current, total = [], 0
        current.append(item)
        total += item["words"]
    if current:
        pages.append(current)
    return pages or [[]]


def page_name(stem, number):
    return f"{stem}.html" if number == 1 else f"{stem}-{number}.html"


def pager(stem, number, count):
    if count < 2:
        return ""
    newer = f'<a href="{page_name(stem, number - 1)}">&larr; Newer</a>' if number > 1 else "<span></span>"
    older = f'<a href="{page_name(stem, number + 1)}">Older &rarr;</a>' if number < count else "<span></span>"
    links = " ".join(
        f'<span aria-current="page">{n}</span>' if n == number else f'<a href="{page_name(stem, n)}">{n}</a>'
        for n in range(1, count + 1))
    return (f'<nav class="pager" aria-label="Pages">\n  {newer}\n'
            f'  <span class="pager-pages">{links}</span>\n  {older}\n</nav>')


def archive(posts, root="", current=None):
    """Blogspot-style tree: year (count) > month (count) > post titles."""
    if not posts:
        return ""
    years = {}
    for p in posts:
        years.setdefault(p["date"].year, {}).setdefault(p["date"].month, []).append(p)
    open_year, open_month = (current or posts[0])["date"].year, (current or posts[0])["date"].month
    out = ['<aside class="sidebar" aria-label="Blog archive">', "  <h2>Blog Archive</h2>"]
    for year, months in years.items():
        count = sum(len(v) for v in months.values())
        is_open = " open" if year == open_year else ""
        out.append(f'  <details class="archive-year"{is_open}>')
        out.append(f'    <summary><span class="archive-name">{year}</span>'
                   f'<span class="archive-count"> ({count})</span></summary>')
        for month, entries in months.items():
            is_open = " open" if (year, month) == (open_year, open_month) else ""
            out.append(f'    <details class="archive-month"{is_open}>')
            out.append(f'      <summary><span class="archive-name">{MONTHS[month - 1]}</span>'
                       f'<span class="archive-count"> ({len(entries)})</span></summary>')
            out.append("      <ul>")
            for p in entries:
                here = ' aria-current="page"' if p is current else ""
                out.append(f'        <li><a href="{root}posts/{p["slug"]}.html"{here}>{esc(p["title"])}</a></li>')
            out.append("      </ul>")
            out.append("    </details>")
        out.append("  </details>")
    out.append("</aside>")
    return "\n".join(out)


def build_static():
    written = []
    for path in sorted((CONTENT / "pages").glob("*.html")):
        meta, body = read_source(path)
        if "{{bibliometrics}}" in body:      # the Google Scholar section, see scholar.py
            body = body.replace("{{bibliometrics}}", scholar.render())
        written.append(render(path.name, f"content/pages/{path.name}", body, meta.get("title", ""),
                              meta.get("description", ""), meta.get("nav", "")))
    return written


def build_blog():
    posts = []
    for path in (CONTENT / "posts").glob("*.md"):
        if path.name.startswith("_"):
            continue
        meta, body = read_source(path)
        body_html = markdown(body)
        first = re.search(r"<p>(.*?)</p>", body_html, re.S)
        summary = meta.get("summary") or (re.sub(r"<[^>]+>", "", first.group(1)) if first else "")
        posts.append({"slug": path.stem, "title": meta.get("title", path.stem), "date": parse_date(meta, path),
                      "label": meta.get("label", ""), "summary": summary, "html": body_html,
                      "words": word_count(summary)})
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    written = []
    for p in posts:
        content = "\n".join([
            '<div class="with-sidebar">',
            '  <article class="post">',
            f'    <h1>{esc(p["title"])}</h1>',
            f'    <p class="muted">{nice_date(p["date"])}</p>',
            indent(p["html"], 4),
            "  </article>",
            indent(archive(posts, "../", p), 2),
            "</div>",
            "",
            "<hr>",
            '<p><a href="../blog.html">&larr; All posts</a></p>',
        ])
        written.append(render(f"posts/{p['slug']}.html", f"content/posts/{p['slug']}.md", content,
                              p["title"], p["summary"], "Blog"))

    pages = split_pages(posts, **BLOG_PAGE)
    for number, group in enumerate(pages, 1):
        entries = []
        for p in group:
            label = f'{esc(p["label"])} &middot; ' if p["label"] else ""
            entries.append("\n".join([
                '<article class="entry">',
                f'  <h3><a href="posts/{p["slug"]}.html">{esc(p["title"])}</a></h3>',
                f'  <p class="meta">{label}{nice_date(p["date"])}</p>',
                f'  <p class="summary">{inline(p["summary"])}</p>',
                "</article>",
            ]))
        if not entries:
            written.append(render("blog.html", "the files in content/posts/",
                                  '<h1>Blog</h1>\n\n<p class="lead">Coming soon!</p>',
                                  "Blog", f"Blog posts by {TAB_NAME} on physics and research life.", "Blog"))
            continue
        content = "\n".join([
            "<h1>Blog</h1>",
            "",
            '<div class="with-sidebar">',
            "  <div>",
            indent("\n".join(entries), 4),
            indent(pager("blog", number, len(pages)), 4),
            "  </div>",
            indent(archive(posts), 2),
            "</div>",
        ])
        written.append(render(page_name("blog", number), "the files in content/posts/", content,
                              "Blog", f"Blog posts by {TAB_NAME} on physics and research life.", "Blog"))
    return written, len(posts), len(pages)


def build_books():
    books = []
    for path in (CONTENT / "books").glob("*.md"):
        if path.name.startswith("_"):
            continue
        meta, body = read_source(path)
        body_html = markdown(body)
        books.append({"slug": path.stem, "title": meta.get("title", path.stem), "author": meta.get("author", ""),
                      "date": parse_date(meta, path), "cover": meta.get("cover", ""), "html": body_html,
                      "words": word_count(body_html)})
    books.sort(key=lambda b: (b["date"], b["slug"]), reverse=True)

    intro_path = CONTENT / "books" / "_intro.md"
    intro = markdown(intro_path.read_text(encoding="utf-8")) if intro_path.exists() else ""
    intro = intro.replace("<p>", '<p class="lead">', 1)

    written = []
    pages = split_pages(books, **BOOK_PAGE)
    for number, group in enumerate(pages, 1):
        articles = []
        for b in group:
            cover = (f'  <img src="{esc(b["cover"])}" alt="Cover of {esc(b["title"])}" loading="lazy">'
                     if b["cover"] else "  <span></span>")
            author = f'{esc(b["author"])} &middot; ' if b["author"] else ""
            articles.append("\n".join([
                f'<article class="book" id="{b["slug"]}">',
                cover,
                f'  <h2>{esc(b["title"])}</h2>',
                f'  <p class="meta">{author}Completed {nice_date(b["date"])}</p>',
                indent(b["html"], 2),
                "</article>",
            ]))
        content = "\n".join(filter(None, [
            "<h1>Book Club</h1>",
            "",
            intro if number == 1 else "",
            "<hr>" if number == 1 and intro else "",
            "\n\n".join(articles),
            pager("bookclub", number, len(pages)),
        ]))
        written.append(render(page_name("bookclub", number), "the files in content/books/", content,
                              "Book Club", f"Short book reviews by {TAB_NAME}.", "Book Club"))
    return written, len(books), len(pages)


def remove_stale(written):
    """Delete generated pages whose source is gone (e.g. a list page no longer needed)."""
    keep = {p.resolve() for p in written}
    for path in list(ROOT.glob("*.html")) + list((ROOT / "posts").glob("*.html")):
        if path.resolve() in keep:
            continue
        if path.read_text(encoding="utf-8", errors="ignore")[:200].find(MARKER) != -1:
            path.unlink()
            print("removed", path.relative_to(ROOT))


def build():
    written = build_static()
    blog, n_posts, blog_pages = build_blog()
    books, n_books, book_pages = build_books()
    remove_stale(written + blog + books)
    print(f"Built {len(written)} pages, {n_posts} posts on {blog_pages} blog page(s), "
          f"{n_books} books on {book_pages} Book Club page(s).")


def new(kind, title):
    folder = {"post": "posts", "book": "books"}.get(kind)
    if not folder or not title:
        sys.exit('Usage: python build.py new post "My title"   or   python build.py new book "Book title"')
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-")
    path = CONTENT / folder / f"{slug}.md"
    if path.exists():
        sys.exit(f"{path.relative_to(ROOT)} already exists")
    today = datetime.date.today().isoformat()
    if kind == "post":
        head = f"title: {title}\ndate: {today}\nsummary: One or two sentences shown in the blog list.\n"
    else:
        head = f"title: {title}\nauthor: \ndate: {today}\ncover: bookclub/books/your-cover.jpg\n"
    path.write_text(head + "---\nWrite here.\n", encoding="utf-8", newline="\n")
    print("Created", path.relative_to(ROOT), "- edit it, then run: python build.py")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "new":
        new(sys.argv[2] if len(sys.argv) > 2 else "", " ".join(sys.argv[3:]))
    else:
        build()
