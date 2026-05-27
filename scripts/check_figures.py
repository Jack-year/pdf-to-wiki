#!/usr/bin/env python3
"""
Figure consistency checker for PDF-to-wiki output.
Scans all chapters for "Figure X.Y" text references without ![]() image references.
Usage: python check_figures.py <book_dir> [--fix]
"""
import os, re, shutil, sys

book_dir = sys.argv[1] if len(sys.argv) > 1 else r'F:\ObsidianData\llm-wiki\raw\books\FundamentalOpticalDesign'
do_fix = '--fix' in sys.argv

def check_chapter(ch_path, label, ch_num, img_index=None):
    """Check figure-image consistency for one chapter. Returns (issues, img_index)."""
    if img_index is None:
        img_index = {}  # "X.Y" -> {"section": name, "img_file": filename, "ch_path": path}

    # Phase 1: build image index for this chapter
    for sec in os.listdir(ch_path):
        sec_path = os.path.join(ch_path, sec)
        if not os.path.isdir(sec_path) or sec in ('References', 'INDEX'):
            continue
        md_files = [f for f in os.listdir(sec_path) if f.endswith('.md')]
        if not md_files:
            continue
        with open(os.path.join(sec_path, md_files[0]), 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()

        lines = content.split('\n')
        for i, line in enumerate(lines):
            m = re.search(r'!\[.*?\]\(images/([^)]+)\)', line)
            if m:
                img_file = m.group(1)
                for j in range(max(0, i-2), min(len(lines), i+3)):
                    fm = re.search(r'Figure\s+(\d+)\.(\d+)', lines[j])
                    if fm:
                        key = f'{fm.group(1)}.{fm.group(2)}'
                        img_index[key] = {'section': sec, 'img_file': img_file}

    # Phase 2: check each section for gaps
    issues = []
    for sec in sorted(os.listdir(ch_path)):
        sec_path = os.path.join(ch_path, sec)
        if not os.path.isdir(sec_path) or sec in ('References', 'INDEX'):
            continue
        md_files = [f for f in os.listdir(sec_path) if f.endswith('.md')]
        if not md_files:
            continue

        with open(os.path.join(sec_path, md_files[0]), 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()

        lines = content.split('\n')
        fig_mentions = set()
        for m in re.finditer(r'Figure\s+(\d+)\.(\d+)', content):
            fig_mentions.add(f'{m.group(1)}.{m.group(2)}')

        figs_with_imgs = set()
        for i, line in enumerate(lines):
            if '![' in line and 'images/' in line:
                for j in range(max(0, i-2), min(len(lines), i+3)):
                    fm = re.search(r'Figure\s+(\d+)\.(\d+)', lines[j])
                    if fm:
                        figs_with_imgs.add(f'{fm.group(1)}.{fm.group(2)}')

        missing = fig_mentions - figs_with_imgs
        if missing:
            img_dir = os.path.join(sec_path, 'images')
            img_count = len([f for f in os.listdir(img_dir) if f.endswith('.jpg')]) if os.path.isdir(img_dir) else 0
            issues.append((sec, missing, img_count))

    return issues, img_index


# Run check
total_issues = 0
img_index = {}

for ch_num in range(1, 14):
    ch_dir_name = None
    for d in os.listdir(book_dir):
        if re.match(rf'Chapter{ch_num:02d}_[^_]+$', d) and not d.endswith('_zh'):
            ch_dir_name = d
            break
    if not ch_dir_name:
        continue

    en_path = os.path.join(book_dir, ch_dir_name)
    issues, img_index = check_chapter(en_path, 'EN', ch_num, img_index)

    # Also check ZH version
    zh_name = ch_dir_name + '_zh'
    zh_path = os.path.join(book_dir, zh_name)
    if os.path.isdir(zh_path):
        issues_zh, _ = check_chapter(zh_path, 'ZH', ch_num, img_index)
        issues += issues_zh

    for sec, missing, img_count in issues:
        print(f'  Ch{ch_num}/{sec}: {img_count}img, missing: {sorted(missing)}')
        total_issues += 1

if total_issues == 0:
    print('All figures OK')
else:
    print(f'\n{total_issues} section(s) with possible missing figures.')
    if not do_fix:
        print('Run with --fix to attempt automatic repair (copies images from index)')

    if do_fix:
        # Phase 3: fix each missing figure
        fixed = 0
        for ch_num in range(1, 14):
            for variant, suffix in [('', ''), ('_zh', '_zh')]:
                ch_dir_name = None
                for d in os.listdir(book_dir):
                    if d.startswith(f'Chapter{ch_num:02d}_') and d.endswith(suffix):
                        if (variant == '' and not d.endswith('_zh')) or (variant == '_zh' and d.endswith('_zh')):
                            ch_dir_name = d
                            break
                if not ch_dir_name:
                    continue

                ch_path = os.path.join(book_dir, ch_dir_name)
                for sec in sorted(os.listdir(ch_path)):
                    sec_path = os.path.join(ch_path, sec)
                    if not os.path.isdir(sec_path) or sec in ('References', 'INDEX'):
                        continue
                    md_files = [f for f in os.listdir(sec_path) if f.endswith('.md')]
                    if not md_files:
                        continue

                    md_file = os.path.join(sec_path, md_files[0])
                    with open(md_file, 'r', encoding='utf-8', errors='replace') as f:
                        content = f.read()

                    lines = content.split('\n')
                    fig_mentions = set()
                    for m in re.finditer(r'Figure\s+(\d+)\.(\d+)', content):
                        fig_mentions.add(f'{m.group(1)}.{m.group(2)}')

                    figs_with_imgs = set()
                    for i, line in enumerate(lines):
                        if '![' in line and 'images/' in line:
                            for j in range(max(0, i-2), min(len(lines), i+3)):
                                fm = re.search(r'Figure\s+(\d+)\.(\d+)', lines[j])
                                if fm:
                                    figs_with_imgs.add(f'{fm.group(1)}.{fm.group(2)}')

                    missing = fig_mentions - figs_with_imgs
                    if not missing:
                        continue

                    img_dir = os.path.join(sec_path, 'images')
                    os.makedirs(img_dir, exist_ok=True)

                    for fig_key in sorted(missing):
                        if fig_key in img_index:
                            src_info = img_index[fig_key]
                            # Search in all chapter directories for the source image
                            src_img = None
                            for search_dir in [ch_path]:
                                candidate = os.path.join(search_dir, src_info['section'], 'images', src_info['img_file'])
                                if os.path.exists(candidate):
                                    src_img = candidate
                                    break

                            if src_img:
                                shutil.copy2(src_img, os.path.join(img_dir, src_info['img_file']))
                                # Insert image reference (find "Figure X.Y" text and add ![] before it)
                                insert_marker = f'Figure {fig_key}'
                                insert_pos = content.find(insert_marker)
                                if insert_pos == -1:
                                    content += f'\n![](images/{src_info["img_file"]})\n{insert_marker}\n'
                                else:
                                    before = content[:insert_pos]
                                    after = content[insert_pos:]
                                    content = before + f'![](images/{src_info["img_file"]})\n{insert_marker}\n\n' + after
                                fixed += 1
                                print(f'  Fixed: {ch_dir_name}/{sec}: added {fig_key}')

                    with open(md_file, 'w', encoding='utf-8') as f:
                        f.write(content)
        print(f'\nFixed {fixed} missing figures')
