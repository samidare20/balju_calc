import os
import sys
from calculate_pdf_inspector import process_inspector_path as process_path, inspect_and_calculate_pdf

def get_pdf_files_in_dir(directory="."):
    """지정된 디렉토리 내의 모든 PDF 파일 목록을 정렬하여 반환합니다."""
    if not os.path.exists(directory) or not os.path.isdir(directory):
        return []
    return [f for f in sorted(os.listdir(directory)) if f.lower().endswith('.pdf')]

def run_interactive_menu():
    """인자 없이 실행 시 제공되는 대화형 콘솔 메뉴"""
    while True:
        print("\n" + "=" * 65)
        print("       📄 PDF 발주서 매입금액 자동 계산 프로그램 (Runner)")
        print("=" * 65)
        print("  1. 현재 폴더의 모든 PDF 파일 한꺼번에 계산하기")
        print("  2. 특정 PDF 파일 1개 골라서 계산하기")
        print("  3. 직접 파일 또는 폴더 경로 입력하여 계산하기")
        print("  4. 프로그램 종료")
        print("=" * 65)

        choice = input("선택 (1~4): ").strip()

        if choice == '1':
            print("\n현재 폴더의 모든 PDF 파일 계산을 시작합니다...")
            process_path(".")
            input("\n계속하려면 [Enter] 키를 누르세요...")

        elif choice == '2':
            pdf_files = get_pdf_files_in_dir(".")
            if not pdf_files:
                print("\n현재 폴더에 PDF 파일이 없습니다.")
                continue

            print("\n[ 현재 폴더의 PDF 파일 목록 ]")
            for idx, file_name in enumerate(pdf_files, 1):
                print(f"  {idx}. {file_name}")

            sel = input("\n계산할 파일 번호 또는 파일명 입력 (취소: 0): ").strip()
            if sel == '0' or not sel:
                continue

            target_file = None
            if sel.isdigit():
                idx = int(sel) - 1
                if 0 <= idx < len(pdf_files):
                    target_file = pdf_files[idx]
            elif sel in pdf_files or os.path.exists(sel):
                target_file = sel

            if target_file and os.path.exists(target_file):
                print(f"\n[{target_file}] 파일 계산을 시작합니다...")
                process_path(target_file)
            else:
                print(f"\n파일을 찾을 수 없습니다: '{sel}'")

            input("\n계속하려면 [Enter] 키를 누르세요...")

        elif choice == '3':
            path_input = input("\n대상 파일 또는 폴더 경로 입력 (취소: 빈칸): ").strip()
            # 따옴표 제거 (경로 드래그 앤 드롭 시 붙는 따옴표 처리)
            path_input = path_input.strip("\"'")
            if not path_input:
                continue

            if os.path.exists(path_input):
                print(f"\n[{path_input}] 대상 계산을 시작합니다...")
                process_path(path_input)
            else:
                print(f"\n경로가 존재하지 않습니다: '{path_input}'")

            input("\n계속하려면 [Enter] 키를 누르세요...")

        elif choice == '4' or choice.lower() in ['q', 'quit', 'exit']:
            print("\n프로그램을 종료합니다. 이용해 주셔서 감사합니다!")
            break
        else:
            print("\n올바른 번호(1~4)를 입력해 주세요.")

def main():
    if len(sys.argv) > 1:
        # CLI 인자가 주어진 경우 바로 실행 (예: python main.py 11.pdf 또는 python main.py .)
        target = sys.argv[1]
        process_path(target)
    else:
        # 인자가 없는 경우 대화형 메뉴 진입
        run_interactive_menu()

if __name__ == '__main__':
    main()
