@echo off
setlocal
chcp 65001 > nul

rem 引数が指定されていない場合は使い方を案内して終了する
if "%~1"=="" goto :usage

set "HAS_ERROR=0"

rem ドロップされた各ファイルを順に処理する
for %%F in (%*) do call :process "%%~F"

if "%HAS_ERROR%"=="1" (
    echo 一部のファイルでエラーが発生しました。
) else (
    echo すべての処理が完了しました。
)
pause
exit /b %HAS_ERROR%

:process
echo ==========================================
echo 処理対象: "%~1"
echo ==========================================
uv run --project "%~dp0." chord-voicer "%~1"
if errorlevel 1 set "HAS_ERROR=1"
echo.
exit /b 0

:usage
echo [使い方]
echo   コード進行テキストファイル .txt をこのファイルにドラッグアンドドロップしてください。
echo   複数ファイルをまとめてドロップすることもできます。
echo.
pause
exit /b 1
