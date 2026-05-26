"""
PDF-to-wiki book splitter. Supports both Chinese (第X章) and English (CHAPTER X) formats.
Usage: python split_book.py <full_md> <images_dir> <output_dir> <book_title> [chapter_names_json]
"""
import re, os, shutil, sys, json

if len(sys.argv) < 5:
    print("Usage: python split_book.py <full_md> <images_dir> <output_dir> <book_title> [chapter_names_json]")
    print("  chapter_names_json: optional, e.g. '{\"1\":\"几何光学\",\"2\":\"近轴光学\"}'")
    sys.exit(1)

src_md = sys.argv[1]
src_img = sys.argv[2]
book_dir = sys.argv[3]
book_title = sys.argv[4]
chapter_names = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}


def clean_dir_name(name):
    """Remove LaTeX math and invalid Windows filename chars"""
    name = re.sub(r'\$\$.*?\$\$', '', name)
    name = re.sub(r'\$[^$]*?\$', '', name)
    name = re.sub(r'\\[a-zA-Z]+(\{[^}]*\})*', '', name)
    name = name.replace('{', '').replace('}', '')
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, '_')
    name = re.sub(r'\s+', ' ', name).strip('. ')
    return name[:80].strip() if len(name) > 80 else (name if name else 'section')


with open(src_md, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f"Lines: {len(lines)}")

headings = []
for i, line in enumerate(lines):
    m = re.match(r'^#+\s+(.+)$', line.strip())
    if m:
        level = len(re.match(r'^#+', line).group())
        headings.append((i, level, m.group(1).strip()))

print(f"Headings: {len(headings)}")

# Find TOC region end (skip all entries between CONTENTS and PREFACE / first real heading)
toc_end = 0
for (line_no, level, title) in headings:
    if title in ('PREFACE', '序言', '前言'):
        toc_end = line_no
        break
    # Also check for chapter start as TOC boundary
    m = re.match(r'^(?:CHAPTER\s+\d+|第[一二三四五六七八九十\d]+章)', title)
    if m and toc_end == 0:
        toc_end = max(0, line_no)

print(f"TOC region ends: line {toc_end}")

# Build structure
chapters, cur_ch, cur_sec = [], None, None


def save_sec():
    global cur_sec
    if cur_sec and cur_ch:
        cur_sec['end'] = len(lines)
        cur_ch['sections'].append(cur_sec)
        cur_sec = None


def add_ch(num, name, start):
    global cur_ch, cur_sec
    save_sec()
    save_ch()
    cur_ch = {
        'num': num, 'name': name,
        'dir': f'Chapter{num:02d}_{clean_dir_name(name)}',
        'start': start, 'end': len(lines), 'sections': []
    }
    cur_sec = {
        'name': f'Chapter {num} - {name}',
        'dir': f'Ch{num:02d}_intro',
        'start': start, 'end': len(lines)
    }


def save_ch():
    global cur_ch
    if cur_ch:
        save_sec()
        cur_ch['end'] = len(lines)
        chapters.append(cur_ch)
        cur_ch = None


# Chinese number mapping
cn_nums = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7,
           '八': 8, '九': 9, '十': 10, '十一': 11, '十二': 12, '十三': 13,
           '十四': 14, '十五': 15, '十六': 16, '十七': 17, '十八': 18, '十九': 19, '二十': 20}

# Front matter markers (also match their Chinese equivalents)
FRONT_MATTER = ('PREFACE', 'LIST OF SYMBOLS', 'CONTENTS', 'ACKNOWLEDGMENTS',
                '序言', '前言', '符号表', '目录', '致谢')


def parse_cn_num(s):
    """Parse Chinese numerals to int: 一→1, 十二→12, also 1→1"""
    if s.isdigit():
        return int(s)
    return cn_nums.get(s.strip(), None)


for (line_no, level, title) in headings:
    if line_no < toc_end and title not in FRONT_MATTER:
        continue

    # Chapter: English "CHAPTER X ..." or Chinese "第X章 ..."
    m_ch = re.match(r'^(?:CHAPTER|Chapter)\s+(\d+)\s+(.+)$', title)
    m_cn = re.match(r'^第([一二三四五六七八九十\d]+)章\s*(.*)$', title) if not m_ch else None

    if m_ch:
        add_ch(int(m_ch.group(1)), m_ch.group(2).strip(), line_no)
        continue
    if m_cn:
        num = parse_cn_num(m_cn.group(1))
        name = m_cn.group(2).strip()
        if not name and str(num) in chapter_names:
            name = chapter_names[str(num)]
        add_ch(num, name or f'Chapter {num}', line_no)
        continue

    # Front matter
    if title in FRONT_MATTER:
        save_ch()
        cur_ch = {
            'num': 0, 'name': title, 'dir': clean_dir_name(title),
            'start': line_no, 'end': len(lines),
            'sections': [{
                'name': title, 'dir': clean_dir_name(title),
                'start': line_no, 'end': len(lines)
            }]
        }
        continue

    # Section: "X.Y ...", "X.Y.Z ...", "第X.Y节 ...", "X.Y 中文描述"
    m_sec = re.match(r'^(\d+)\.(\d+(?:\.\d+)?)\s+(.+)$', title)

    if m_sec:
        chap_num = int(m_sec.group(1))
        sec_num = m_sec.group(2)
        sec_name = m_sec.group(3).strip()

        if not cur_ch or cur_ch['num'] < chap_num:
            ch_name = chapter_names.get(str(chap_num), f'Chapter {chap_num}')
            add_ch(chap_num, ch_name, line_no)

        save_sec()
        cur_sec = {
            'name': f'{chap_num}.{sec_num} {sec_name}',
            'dir': clean_dir_name(f'{chap_num}.{sec_num}_{sec_name}'),
            'start': line_no, 'end': len(lines)
        }
        continue

    # Other heading
    if cur_ch:
        save_sec()
        cur_sec = {
            'name': title, 'dir': clean_dir_name(title),
            'start': line_no, 'end': len(lines)
        }

save_ch()

# Set end boundaries
for i, ch in enumerate(chapters):
    for j, sec in enumerate(ch['sections']):
        if j + 1 < len(ch['sections']):
            sec['end'] = ch['sections'][j + 1]['start']
        else:
            sec['end'] = ch['end']
    if i + 1 < len(chapters):
        ch['end'] = chapters[i + 1]['start']

print(f"\nChapters: {len(chapters)}")
for ch in chapters:
    print(f"  Ch{ch['num']:2d} {ch['name'][:50]:50s} | {len(ch['sections']):3d}s | L{ch['start']}-{ch['end']}")

# Write output
os.makedirs(os.path.join(book_dir, '目录'), exist_ok=True)
toc_lines = [f'# {book_title}', '', '## 目录', '']
total_sec, total_img = 0, 0

for ch in chapters:
    ch_dir = os.path.join(book_dir, ch['dir'])
    os.makedirs(ch_dir, exist_ok=True)

    for sec in ch['sections']:
        content = ''.join(lines[sec['start']:sec['end']])

        sec_dir = os.path.join(ch_dir, sec['dir'])
        img_dir = os.path.join(sec_dir, 'images')
        os.makedirs(sec_dir, exist_ok=True)
        os.makedirs(img_dir, exist_ok=True)

        for img_name in re.findall(r'!\[.*?\]\(images/([^)]+)\)', content):
            src, dst = os.path.join(src_img, img_name), os.path.join(img_dir, img_name)
            if os.path.exists(src):
                shutil.copy2(src, dst)
                total_img += 1

        out_file = os.path.join(sec_dir, f"{sec['dir']}.md")
        with open(out_file, 'w', encoding='utf-8') as f:
            f.write(content)

        toc_lines.append(f"- [{sec['name']}]({ch['dir']}/{sec['dir']}/{sec['dir']}.md)")
        total_sec += 1

toc_path = os.path.join(book_dir, '目录', f'{book_title}目录.md')
with open(toc_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(toc_lines))

print(f"\nDone: {len(chapters)} ch, {total_sec} sec, {total_img} img")
print(f"Output: {book_dir}")
