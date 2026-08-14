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
                    for it in items:
                        if it['x'] > 450:
                            cleaned = re.sub(r'[^\d]', '', it['text'])
                            if cleaned:
                                val = int(cleaned)
                                if val > 0:
                                    page_amt += val
                                    found_in_page = True
            else: # mode == "상품계"
                # 명시적 '상품계' 키워드가 있거나, 바코드 없는 요약행(x > 1000 영역에 최종 금액만 존재)을 탐색
                is_target = False

                # 조건 1: 명시적 상품계 텍스트 인식
                if '상품계' in row_text or ('상품' in row_text and '계' in row_text):
                    is_target = True
                else:
                    # 조건 2: OCR에서 '상품계' 글자가 뭉그러졌더라도 바코드가 없는 행에서 우측 끝(x > 1000)에 합계 금액이 위치한 경우
                    has_barcode = any(it['x'] < 250 and len(re.sub(r'[^\d]', '', it['text'])) >= 10 for it in items)
                    has_end_report = 'END OF' in row_text or 'REPORT' in row_text
                    
                    if not has_barcode and not has_end_report:
                        # y > 350 이고 x > 1000 위치에 금액이 있는 행인지 확인
                        for it in items:
                            if it['x'] > 1000 and it['y'] > 350:
                                cleaned = re.sub(r'[^\d]', '', it['text'])
                                if cleaned:
                                    val = int(cleaned)
                                    # 단가(10,000 내외)가 아닌 상품계 합계액 식별
                                    if val > 100:
                                        is_target = True
                                        break

                if is_target:
                    # 해당 행 오른쪽 금액 추출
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

def process_pdf_folder(folder_path):
    engine = RapidOCR()
    pdf_files = [f for f in sorted(os.listdir(folder_path)) if f.lower().endswith('.pdf')]

    if not pdf_files:
        print(f"[{folder_path}] 폴더 내에 PDF 파일이 없습니다.")
        return

    print("=" * 65)
    print(" PDF 합계 금액 자동 추출 및 계산 프로그램 (총계 / 상품계 구분)")
    print(f" 대상 폴더: {os.path.abspath(folder_path)}")
    print("=" * 65)

    grand_total = 0
    results = {}

    for pdf_file in pdf_files:
        file_path = os.path.join(folder_path, pdf_file)
        mode, file_total, page_details = parse_pdf_file(engine, file_path)

        results[pdf_file] = {
            'mode': mode,
            'file_total': file_total,
            'pages': page_details
        }
        grand_total += file_total

    for pdf_file, info in results.items():
        print(f"\n📄 파일명: {pdf_file} (적용 항목: {info['mode']})")
        if info['pages']:
            for page_num, amt in info['pages']:
                print(f"   - {page_num}페이지: {info['mode']} 발견 (매입금액: {amt:,} 원)")
            print(f"   => 파일 합계 ({info['mode']}): {info['file_total']:,} 원")
        else:
            print(f"   - {info['mode']} 항목 없음")

    print("\n" + "=" * 65)
    print(f" TOTAL GRAND SUM (모든 파일의 합산 총액): {grand_total:,} 원")
    print("=" * 65)

if __name__ == '__main__':
    target_dir = sys.argv[1] if len(sys.argv) > 1 else '.'
    process_pdf_folder(target_dir)
