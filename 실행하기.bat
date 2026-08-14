@echo off
chcp 65001 > nul
title PDF 발주서 매입금액 자동 계산기

:START
cls
echo ============================================================
echo       📄 PDF 발주서 매입금액 자동 계산 프로그램
echo ============================================================
echo  [1단계] 필수 필요 라이브러리 검사 및 준비 중...
echo.

python -m pip install -q -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo ❌ [오류] Python이 설치되어 있지 않거나 경로 설정에 문제가 있습니다.
    echo    https://www.python.org 에서 Python을 설치하실 때
    echo    'Add python.exe to PATH'를 체크했는지 확인해 주세요.
    echo.
    pause
    exit /b
)

echo  ✅ [성공] 모든 준비가 완료되었습니다!
echo.

:MENU
echo ============================================================
echo   원하시는 작업의 번호를 입력하신 후 [Enter]키를 누르세요.
echo ============================================================
echo   1. 현재 폴더의 모든 PDF 파일 한꺼번에 계산하기
echo   2. 특정 PDF 파일 1개만 골라서 계산하기
echo   3. 프로그램 종료
echo ============================================================
echo.

set /p CHOICE="👉 선택 (1, 2, 3): "

if "%CHOICE%"=="1" goto ALL_FILES
if "%CHOICE%"=="2" goto SELECT_FILE
if "%CHOICE%"=="3" goto QUIT

echo.
echo ⚠️  잘못 입력하셨습니다. 1, 2, 3 중에서 선택해 주세요.
echo.
timeout /t 2 > nul
cls
goto MENU

:ALL_FILES
cls
echo ============================================================
echo  📊 모든 PDF 파일 합산 계산을 시작합니다...
echo ============================================================
echo.
python calculate_totals.py .
echo.
echo ============================================================
echo  계산이 완료되었습니다!
echo ============================================================
echo.
pause
goto START

:SELECT_FILE
cls
echo ============================================================
echo  📄 특정 PDF 파일 선택 계산
echo ============================================================
echo  현재 폴더의 PDF 파일 목록:
echo.

python -c "import os; files=[f for f in sorted(os.listdir('.')) if f.lower().endswith('.pdf')]; [print(f'   {i+1}. {f}') for i, f in enumerate(files)] if files else print('   (PDF 파일이 없습니다)')"

echo.
echo  계산하고 싶은 PDF 파일의 이름이나 번호를 입력하세요.
echo  (예: 1.pdf 또는 파일 번호 1 입력, 취소하시려면 0 입력)
echo.

set /p TARGET_INPUT="👉 입력: "

if "%TARGET_INPUT%"=="0" goto START
if "%TARGET_INPUT%"=="" goto SELECT_FILE

python -c "import sys, os; files=[f for f in sorted(os.listdir('.')) if f.lower().endswith('.pdf')]; inp=sys.argv[1].strip(); idx=int(inp)-1 if inp.isdigit() and 1<=int(inp)<=len(files) else -1; print(files[idx] if idx!=-1 else (inp if os.path.exists(inp) else 'ERR'))" "%TARGET_INPUT%" > temp_sel.txt

set /p SELECTED_FILE=<temp_sel.txt
del temp_sel.txt > nul 2>&1

if "%SELECTED_FILE%"=="ERR" (
    echo.
    echo ❌ 선택하신 파일이나 번호를 찾을 수 없습니다. 다시 시도해 주세요.
    echo.
    pause
    goto SELECT_FILE
)

cls
echo ============================================================
echo  📊 [%SELECTED_FILE%] 파일 계산을 시작합니다...
echo ============================================================
echo.
python calculate_totals.py "%SELECTED_FILE%"
echo.
echo ============================================================
echo  계산이 완료되었습니다!
echo ============================================================
echo.
pause
goto START

:QUIT
echo.
echo 프로그램을 종료합니다. 이용해 주셔서 감사합니다!
timeout /t 2 > nul
exit /b
