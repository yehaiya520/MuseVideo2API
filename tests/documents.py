"""Exercise extraction without contacting any external service."""
import io
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chat_documents import body, MAX_TEXT


def word(text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as doc:
        doc.writestr('word/document.xml',
                     '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                     '<w:body><w:p><w:r><w:t>' + text + '</w:t></w:r></w:p></w:body></w:document>')
    return buf.getvalue()


if __name__ == '__main__':
    assert body(word('湖面测试 921'), 'docx') == '湖面测试 921'
    for data, kind in [(word('a' * (MAX_TEXT + 1)), 'docx'), (b'', 'pdf'), (b'bad','docx')]:
        try:
            body(data, kind)
        except Exception:
            continue
        raise AssertionError('unexpectedly accepted invalid file')
    print('Document text, invalid files and size limits OK')
