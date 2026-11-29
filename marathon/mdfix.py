"""마크다운으로 잘못 쓰인 글 본문을 HTML 로 바꾼다. 이미 HTML 인 덩어리는 그대로 둔다."""
import re


def _inline(s):
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


def looks_markdown(body):
    return bool(re.search(r"(?m)^(#{2,3} |- |\d+\. |\*\*Q\.)", body))


def md_to_html(body):
    out = []
    for block in re.split(r"\n\s*\n", body.strip()):
        b = block.strip()
        if not b:
            continue
        if b.startswith("<"):
            out.append(b)
            continue
        lines = b.splitlines()
        if len(lines) == 1 and re.match(r"#{2,3} ", b):
            n = 2 if b.startswith("## ") else 3
            out.append(f"<h{n}>{_inline(b[n + 1:].strip())}</h{n}>")
        elif all(l.startswith("- ") for l in lines):
            out.append("<ul>" + "".join(f"<li>{_inline(l[2:].strip())}</li>" for l in lines) + "</ul>")
        elif all(re.match(r"\d+\. ", l) for l in lines):
            out.append("<ol>" + "".join(f"<li>{_inline(re.sub(r'^\d+\. ', '', l).strip())}</li>" for l in lines) + "</ol>")
        elif re.match(r"\*\*Q\.", b):
            out.append("<p>" + "<br>".join(_inline(l) for l in lines) + "</p>")
        else:
            # '- ' 목록이 문단 뒤에 바로 붙은 경우도 나눠 준다
            para = [l for l in lines if not l.startswith("- ")]
            items = [l for l in lines if l.startswith("- ")]
            if para:
                out.append("<p>" + _inline(" ".join(para)) + "</p>")
            if items:
                out.append("<ul>" + "".join(f"<li>{_inline(l[2:].strip())}</li>" for l in items) + "</ul>")
    return "\n\n".join(out)


def fix_faq(html):
    """'**Q. …**\n\nA. …' 두 문단을 한 문단(<strong>Q…</strong><br>A…)으로 합친다."""
    return re.sub(r"<p><strong>(Q\.[^<]*)</strong></p>\s*<p>(A\.[^<]*)</p>", r"<p><strong>\1</strong><br>\2</p>", html)
