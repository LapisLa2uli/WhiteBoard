"""Readable assignment instructions and links from the cached content records."""
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit


def safe_link(base, value):
    value = str(value or '').strip()
    marker = '@x@embeddedfile.requesturlstub@x@'
    if value.lower().startswith(marker):
        value = '/' + value[len(marker):].lstrip('/')
    try:
        url = urljoin(base, value)
        parsed = urlsplit(url)
        if (not value or parsed.scheme not in {'https', 'http'} or not parsed.hostname
                or parsed.username or parsed.password or '\\' in url
                or any(ord(c) < 32 for c in url)):
            return ''
        return url
    except ValueError:
        return ''


class Instructions(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.parts, self.links = base, [], []
        self.hidden = []
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag in {'script', 'style', 'template', 'noscript'}:
            self.hidden.append(tag)
        if self.hidden:
            return
        attrs = dict(attrs)
        if tag in {'p', 'div', 'br', 'li', 'tr', 'h1', 'h2', 'h3', 'h4'}:
            self.parts.append('\n')
        if tag == 'li':
            self.parts.append('• ')
        if tag == 'a':
            self.anchor = [safe_link(self.base, attrs.get('href')), []]
        if tag in {'iframe', 'embed', 'object', 'source', 'video', 'audio', 'img'}:
            url = safe_link(self.base, attrs.get('src') or attrs.get('data'))
            if url:
                self.links.append({'url': url, 'name': attrs.get('title') or attrs.get('alt') or urlsplit(url).path.rsplit('/', 1)[-1] or 'Embedded resource'})

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == 'a' and self.anchor:
            url, parts = self.anchor
            if url:
                self.links.append({'url': url, 'name': ''.join(parts).strip() or 'Open resource'})
            self.anchor = None
        if tag in {'p', 'div', 'li', 'tr', 'h1', 'h2', 'h3', 'h4'}:
            self.parts.append('\n')

    def handle_data(self, value):
        if not self.hidden:
            self.parts.append(value)
            if self.anchor:
                self.anchor[1].append(value)

    def read(self, value):
        if isinstance(value, dict):
            value = value.get('rawText') or value.get('displayText') or value.get('text') or ''
        self.feed(str(value or ''))
        self.close()
        text = '\n'.join(' '.join(line.split()) for line in ''.join(self.parts).splitlines())
        return re.sub(r'\n{3,}', '\n\n', text).strip(), self.links


def assignment_details(snapshot, assignment, base):
    """Match within a course, preferring explicit content IDs over titles."""
    from accounts import school_origin
    from blackboard.api import _titles_equal
    cache = snapshot.content_cache
    try:
        valid = (snapshot.user_id and cache.get('user_id') == snapshot.user_id
                 and cache.get('origin') == school_origin(base))
    except ValueError:
        valid = False
    records = cache.get('courses', {}).get(assignment.course_id, {}).get('records', {}) if valid else {}
    record = records.get(assignment.content_id)
    if not record and not assignment.content_id:
        matches = [r for r in records.values() if _titles_equal(assignment.title, str(r.get('raw', {}).get('title', '')))]
        if len(matches) == 1:
            record = matches[0]
    raw = (record or {}).get('raw', {})
    body = raw.get('body') if 'body' in raw else raw.get('description', assignment.description)
    description, links = Instructions(base).read(body)
    for node in (record or {}).get('nodes', []):
        if node.get('kind') != 'file':
            continue
        url = safe_link(base, node.get('open_url') or node.get('download_path'))
        if url:
            links.append({'url': url, 'name': node.get('filename') or node.get('title') or 'Attachment'})
    unique = {}
    for link in links:
        unique.setdefault(link['url'], link)
    return {'description': description, 'attachments': list(unique.values()),
            'details_available': bool(record or assignment.description)}
