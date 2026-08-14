import os
import re
import sys
import pymupdf
from rapidocr_onnxruntime import RapidOCR

def get_page_rows(engine, pix_bytes):
    """
    RapidOCR로 페이지 이미지에서 텍스트 상자를 추출하고 Y좌표 기준으로 행(Row)으로 그룹화합니다.
    """
    result, _ = engine(pix_bytes)
    if not result:
        return []

    rows = []
    sorted_items = sorted(result, key=lambda item: min(pt[1] for pt in item[0]))

    for item in sorted_items:
        box, text, score = item
        y_center = sum(pt[1] for pt in box) / 4.0
        x_center = sum(pt[0] for pt in box) / 4.0

        placed = False
        for row in rows:
            if abs(row['y'] - y_center) < 15.0:
                row['items'].append({'x': x_center, 'y': y_center, 'text': text.strip(), 'score': score})
                row['y'] = sum(it['y'] for it in row['items']) / len(row['items'])
                placed = True
                break

        if not placed:
            rows.append({
                'y': y_center,
                'items': [{'x': x_center, 'y': y_center, 'text': text.strip(), 'score': score}]
            })

    for row in rows:
        row['items'] = sorted(row['items'], key=lambda it: it['x'])
        row['text'] = ' '.join(it['text'] for it in row['items'])

    return rows

def parse_pdf_file(engine, file_path):
    doc = pymupdf.open(file_path)
    all_pages_rows = []

    for page in doc:
        pix = page.get_pixmap(dpi=150)
        pix_bytes = pix.tobytes("png")
        rows = get_page_rows(engine, pix_bytes)
        all_pages_rows.append(rows)

    # 1. 파일 전체에서 '총계' 키워드가 있는지 확인
    has_chonggyae = False
    for rows in all_pages_rows:
        for row in rows:
            row_text = row['text']
            for it in row['items']:
                if it['x'] < 350:
                    t = it['text']
                    if ('총계' in t or ('총' in t and '계' in t) or t == '善' or t == '총' or t == '계') and \
                       ('전표' not in row_text and '상품' not in row_text and '吾' not in t):
                        has_chonggyae = True
                        break
            if has_chonggyae:
                break
        if has_chonggyae:
            break

    mode = "총계" if has_chonggyae else "상품계"
    file_total_amount = 0
    page_results = []

    for page_idx, rows in enumerate(all_pages_rows):
        page_num = page_idx + 1
        page_amt = 0
        found_in_page = False

        for row in rows:
            row_text = row['text']
            items = row['items']

            if mode == "총계":
                is_target = False
                for it in items:
                    if it['x'] < 350:
                        t = it['text']
                        if ('총계' in t or ('총' in t and '계' in t) or t == '善' or t == '총' or t == '계') and \
                           ('전표' not in row_text and '상품' not in row_text and '吾' not in t):
                            is_target = True
                            break
                if is_target:
                    # 매입금액 전용 X축 범위 지정 (450 <= x <= 850) -> 우측의 부가세(x > 900) 완벽 제외
                    for it in items:
                        if 450 <= it['x'] <= 850:
                            cleaned = re.sub(r'[^\d]', '', it['text'])
                            if cleaned:
                                val = int(cleaned)
                                if val > 0:
                                    page_amt += val
                                    found_in_page = True
            else: # mode == "상품계"
                is_target = False
                if '상품계' in row_text or ('상품' in row_text and '계' in row_text):
                    is_target = True
                else:
                    has_barcode = any(it['x'] < 250 and len(re.sub(r'[^\d]', '', it['text'])) >= 10 for it in items)
                    has_end_report = 'END OF' in row_text or 'REPORT' in row_text

                    if not has_barcode and not has_end_report:
                        for it in items:
                            if it['x'] > 1000 and it['y'] > 350:
                                cleaned = re.sub(r'[^\d]', '', it['text'])
                                if cleaned:
                                    val = int(cleaned)
                                    if val > 100:
                                        is_target = True
                                        break

                if is_target:
                    for it in reversed(items):
                        if it['x'] > 1000:
                            cleaned = re.sub(r'[^\d]', '', it['text'])
                            if cleaned:
                                val = int(cleaned)
                                if val > 0:
                                    page_amt += val
                                    found_in_page = True
                                    break

        if found_in_page:
            page_results.append((page_num, page_amt))
            file_total_amount += page_amt

    return mode, file_total_amount, page_results

def process_path(target_path):
    if not os.path.exists(target_path):
        print(f"❌ 오류: 경로가 존재하지 않습니다 -> {target_path}")
        return

    if os.path.isfile(target_path):
        if not target_path.lower().endswith('.pdf'):
            print(f"❌ 오류: PDF 파일이 아닙니다 -> {target_path}")
            return
        pdf_files = [target_path]
    elif os.path.isdir(target_path):
        pdf_files = [os.path.join(target_path, f) for f in sorted(os.listdir(target_path)) if f.lower().endswith('.pdf')]
        if not pdf_files:
            print(f"[{target_path}] 폴더 내에 PDF 파일이 없습니다.")
            return
    else:
        print(f"❌ 오류: 유효한 파일 또는 폴더 경로가 아닙니다 -> {target_path}")
        return

    engine = RapidOCR()

    print("=" * 65)
    print(" PDF 합계 금액 자동 추출 및 계산 프로그램 (총계 / 상품계 구분)")
    print(f" 대상 경로: {target_path} (절대경로: {os.path.abspath(target_path)})")
    print("=" * 65)

    grand_total = 0
    results = {}

    for file_path in pdf_files:
        file_name = os.path.basename(file_path)
        mode, file_total, page_details = parse_pdf_file(engine, file_path)

        results[file_name] = {
            'path': file_path,
            'mode': mode,
            'file_total': file_total,
            'pages': page_details
        }
        grand_total += file_total

    for file_name, info in results.items():
        print(f"\n📄 파일: {info['path']} (적용 항목: {info['mode']})")
        if info['pages']:
            for page_num, amt in info['pages']:
                print(f"   - {page_num}페이지: {info['mode']} 발견 (매입금액: {amt:,} 원)")
            print(f"   => 파일 합계 ({info['mode']}): {info['file_total']:,} 원")
        else:
            print(f"   - {info['mode']} 항목 없음")

    print("\n" + "=" * 65)
    print(f" TOTAL GRAND SUM (선택 대상의 합산 총액): {grand_total:,} 원")
    print("=" * 65)

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else '.'
    process_path(target)
