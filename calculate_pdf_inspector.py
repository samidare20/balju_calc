import os
import re
import sys
import time
import pdf_inspector
from rapidocr_onnxruntime import RapidOCR

# 기존 OCR 파싱 로직 불러오기
from calculate_totals import parse_pdf_file as parse_pdf_with_ocr

def parse_text_based_markdown(markdown_text):
    """
    pdf-inspector에서 추출된 마크다운 텍스트에서 '총계' 또는 '상품계' 금액을 파싱합니다.
    """
    lines = markdown_text.split('\n')
    
    # 1. '총계' 행 우선 탐색
    chonggyae_pattern = re.compile(r'(?:총\s*계|총합계|합\s*계)')
    number_pattern = re.compile(r'[\d,]{4,}')
    
    chonggyae_amt = 0
    found_chonggyae = False
    
    for line in lines:
        if chonggyae_pattern.search(line) and ('전표' not in line) and ('상품' not in line):
            numbers = number_pattern.findall(line)
            valid_nums = []
            for num_str in numbers:
                val = int(num_str.replace(',', ''))
                if val >= 1000:
                    valid_nums.append(val)
            
            if valid_nums:
                chonggyae_amt = valid_nums[0]
                found_chonggyae = True
                break
                
    if found_chonggyae:
        return "총계", chonggyae_amt

    # 2. '상품계' 탐색
    sangpum_pattern = re.compile(r'(?:상품\s*계)')
    sangpum_amt = 0
    found_sangpum = False
    
    for line in lines:
        if sangpum_pattern.search(line):
            numbers = number_pattern.findall(line)
            valid_nums = [int(n.replace(',', '')) for n in numbers if int(n.replace(',', '')) >= 1000]
            if valid_nums:
                sangpum_amt += valid_nums[-1]
                found_sangpum = True
                
    if found_sangpum:
        return "상품계", sangpum_amt

    return "미확인", 0

def inspect_and_calculate_pdf(file_path, ocr_engine=None):
    """
    pdf-inspector를 사용하여 문서 타입을 판별하고 최적의 방식으로 금액을 계산합니다.
    """
    start_time = time.time()
    
    # 1. pdf-inspector로 PDF 검사 및 파싱
    inspector_result = pdf_inspector.process_pdf(file_path)
    pdf_type = inspector_result.pdf_type
    markdown = inspector_result.markdown
    
    elapsed_inspector = (time.time() - start_time) * 1000
    
    # 2. 텍스트 기반 PDF이고 마크다운이 정상 추출된 경우 -> 초고속 텍스트 파싱
    if pdf_type == 'text_based' and markdown and len(markdown.strip()) > 0:
        mode, total_amt = parse_text_based_markdown(markdown)
        elapsed_total = (time.time() - start_time) * 1000
        return {
            'file_path': file_path,
            'pdf_type': pdf_type,
            'method': f'pdf-inspector ({elapsed_inspector:.1f}ms)',
            'mode': mode,
            'file_total': total_amt,
            'pages': [],
            'elapsed_ms': elapsed_total
        }
    
    # 3. 이미지/스캔본(image_based / scanned)이거나 텍스트가 없는 경우 -> RapidOCR로 라우팅
    if ocr_engine is None:
        ocr_engine = RapidOCR()
        
    ocr_start_time = time.time()
    mode, total_amt, page_details = parse_pdf_with_ocr(ocr_engine, file_path)
    elapsed_ocr = (time.time() - ocr_start_time) * 1000
    elapsed_total = (time.time() - start_time) * 1000
    
    return {
        'file_path': file_path,
        'pdf_type': pdf_type,
        'method': f'RapidOCR (문서타입: {pdf_type}, OCR소요: {elapsed_ocr:.1f}ms)',
        'mode': mode,
        'file_total': total_amt,
        'pages': page_details,
        'elapsed_ms': elapsed_total
    }

def process_inspector_path(target_path):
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

    print("=" * 70)
    print(" 🚀 pdf-inspector 기반 하이브리드 발주서 금액 계산기")
    print(f" 대상 경로: {target_path} (총 {len(pdf_files)}개 파일)")
    print("=" * 70)

    ocr_engine = RapidOCR()
    grand_total = 0

    for file_path in pdf_files:
        info = inspect_and_calculate_pdf(file_path, ocr_engine)
        grand_total += info['file_total']
        
        print(f"\n📄 파일: {info['file_path']}")
        print(f"   - 감지된 PDF 유형: {info['pdf_type']}")
        print(f"   - 처리 방식: {info['method']}")
        print(f"   - 적용 항목: {info['mode']}")
        if info['pages']:
            for page_num, amt in info['pages']:
                print(f"     * {page_num}페이지: {info['mode']} (매입금액: {amt:,} 원)")
        print(f"   👉 파일 합계: {info['file_total']:,} 원 (전체 소요: {info['elapsed_ms']:.1f}ms)")

    print("\n" + "=" * 70)
    print(f" 💰 TOTAL GRAND SUM: {grand_total:,} 원")
    print("=" * 70)

if __name__ == '__main__':
    target = sys.argv[1] if len(sys.argv) > 1 else '.'
    process_inspector_path(target)
