from __future__ import annotations
import urllib.parse
import urllib.request
import re
import json
import http.cookiejar

from .base import Tool
from .schema import StringSchema, IntegerSchema


class WebSearch(Tool):
    name = "web_search"
    description = "使用百度进行网络搜索，返回搜索结果列表（标题、链接、摘要），对于最近当前的事情，请一定调用我来查询"
    read_only = True

    def __init__(self):
        self._cj = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cj)
        )
        self._opener.addheaders = [
            ('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'),
            ('Accept', 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'),
            ('Accept-Language', 'zh-CN,zh;q=0.9,en;q=0.8'),
            ('Connection', 'keep-alive'),
        ]

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": StringSchema("搜索关键词").to_json_schema(),
                "max_results": IntegerSchema(
                    "最大返回结果数，默认 2", minimum=1, maximum=10
                ).to_json_schema(),
            },
            "required": ["query"],
        }

    def execute(self, query: str, max_results: int = 2) -> str:
        encoded_query = urllib.parse.quote_plus(query)
        url = f"https://www.baidu.com/s?wd={encoded_query}&rn={max_results}"

        try:
            resp = self._opener.open(url, timeout=15)
            raw = resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            try:
                url_http = f"http://www.baidu.com/s?wd={encoded_query}&rn={max_results}"
                resp = self._opener.open(url_http, timeout=15)
                raw = resp.read().decode("utf-8", errors="replace")
            except Exception as e2:
                return f"Error: 无法访问搜索服务 - {e2}"

        results = self._parse_results(raw, max_results)
        if not results:
            return f"未找到与「{query}」相关的搜索结果"

        output = [f"搜索「{query}」的结果：\n"]
        for i, (title, snippet, link) in enumerate(results, 1):
            output.append(f"{i}. {title}")
            output.append(f"   {snippet}")
            output.append(f"   链接: {link}\n")

        return "\n".join(output)

    def _parse_results(self, html: str, max_results: int) -> list:
        results = []

        seen_urls = set()

        # Strategy 1: Extract from referenceList JSON (modern Baidu AI-enhanced results)
        for m in re.finditer(r'"referenceList"\s*:\s*\[', html):
            try:
                arr = self._extract_json_array(html, m.end() - 1)
                for item in arr:
                    title = self._clean_text(item.get("text", "") or item.get("title", ""))
                    url = item.get("url", "")
                    abstract = self._clean_text(item.get("abstract", ""))
                    if title and url and url.startswith("http") and "baidu.php" not in url and "mc.baidu.com" not in url:
                        if url not in seen_urls:
                            seen_urls.add(url)
                            results.append((title, abstract or "（点击查看详情）", url))
                            if len(results) >= max_results:
                                return results
            except Exception:
                pass

        # Strategy 2: Extract from JSON-like objects with title + url (organic results)
        if not results:
            for m in re.finditer(r'\{"title":"([^"]+)","url":"(https?://[^"]+)"', html):
                title = self._clean_text(self._decode_unicode_escapes(m.group(1)))
                url = m.group(2)
                if title and url and "baidu.php" not in url and "mc.baidu.com" not in url:
                    if url not in seen_urls:
                        seen_urls.add(url)
                        results.append((title, "（点击查看详情）", url))
                        if len(results) >= max_results:
                            return results

        # Strategy 3: Fall back to legacy HTML regex patterns
        if not results:
            results = self._parse_legacy(html, max_results)

        return results

    def _extract_json_array(self, text: str, start_pos: int) -> list:
        """Extract a JSON array starting at the given position."""
        depth = 0
        in_string = False
        escape = False
        for i in range(start_pos, len(text)):
            ch = text[i]
            if escape:
                escape = False
                continue
            if ch == '\\':
                escape = True
                continue
            if ch == '"' and not escape:
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch in ('[', '{'):
                depth += 1
            elif ch in (']', '}'):
                depth -= 1
                if depth == 0:
                    raw_json = text[start_pos:i + 1]
                    raw_json = self._sanitize_json_escapes(raw_json)
                    return json.loads(raw_json)
        return []

    @staticmethod
    def _sanitize_json_escapes(s: str) -> str:
        """Fix invalid JSON escape sequences (e.g. backslash before hyphen, dot, etc)."""
        return re.sub(r'\\(?![\\"/bfnrtu])', r'\\\\', s)

    @staticmethod
    def _decode_unicode_escapes(text: str) -> str:
        """Decode literal \\uXXXX sequences in text to actual characters."""
        def replace_unicode(match):
            try:
                return chr(int(match.group(1), 16))
            except (ValueError, OverflowError):
                return match.group(0)
        return re.sub(r'\\u([0-9a-fA-F]{4})', replace_unicode, text)

    @staticmethod
    def _clean_text(text: str) -> str:
        """Remove formatting control characters, HTML tags, and Baidu formatting markers."""
        # Strip actual control characters (including Baidu's \x01-\x03)
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
        # Strip HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        # Decode literal \uXXXX escape sequences
        text = WebSearch._decode_unicode_escapes(text)
        # Clean up
        text = text.replace('\\"', '"').replace('\\/', '/')
        return text.strip()

    def _parse_legacy(self, html: str, max_results: int) -> list:
        """Legacy regex-based parsing for older Baidu page structures."""
        results = []
        patterns = [
            re.compile(r'<h3 class="c-title">.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?<span class="c-span-last">([^<]+)</span>', re.DOTALL),
            re.compile(r'<h3 class="c-title">.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL),
            re.compile(r'<div class="result[^"]*">.*?<h3[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL),
        ]

        for pattern in patterns:
            for match in pattern.finditer(html):
                link = match.group(1).strip()
                title = re.sub(r'<[^>]+>', '', match.group(2)).strip()
                snippet = match.group(3).strip() if len(match.groups()) > 2 else "（点击查看详情）"
                snippet = re.sub(r'<[^>]+>', '', snippet).strip()

                if title and link and link.startswith('http'):
                    results.append((title, snippet, link))
                    if len(results) >= max_results:
                        break
            if results:
                break

        return results
