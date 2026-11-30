@echo off
title ComunicaSertao - Demonstracao
cd /d "%~dp0"

echo ========================================================
echo           INICIANDO SISTEMA COMUNICASERTAO
echo ========================================================
echo.

rem --- Confere se os programas necessarios estao instalados ---
where node >nul 2>nul
if errorlevel 1 (
    echo ERRO: instale o Node.js em https://nodejs.org e abra este arquivo de novo.
    goto falha
)

rem --- Parte em Python: instala somente na primeira vez ---
if not exist "venv\Scripts\python.exe" goto criar_python
"venv\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy, multipart" >nul 2>nul
if errorlevel 1 goto criar_python
goto painel

:criar_python
set PY=
py -3 --version >nul 2>nul
if not errorlevel 1 set PY=py -3
if not defined PY (
    python --version >nul 2>nul
    if not errorlevel 1 set PY=python
)
if not defined PY (
    echo ERRO: instale o Python em https://www.python.org/downloads
    echo Na instalacao, marque a opcao "Add python.exe to PATH".
    goto falha
)
echo Primeira vez: preparando o Python. Aguarde, precisa de internet...
%PY% -m venv --clear venv
if errorlevel 1 goto erro_instalacao
"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto erro_instalacao

:painel
if exist "painel-prefeitura\node_modules\vite\bin\vite.js" goto iniciar
echo Primeira vez: preparando o painel. Aguarde, precisa de internet...
pushd painel-prefeitura
call npm ci
if errorlevel 1 (
    popd
    goto erro_instalacao
)
popd

:iniciar
echo 1. Iniciando o servidor e o simulador...
curl.exe -s -f -m 2 -o nul http://127.0.0.1:8000/chat
if errorlevel 1 start "Servidor ComunicaSertao - nao fechar" /min /d "%~dp0." cmd /k "venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo 2. Iniciando o painel da prefeitura...
curl.exe -s -f -m 2 -o nul http://127.0.0.1:5173/
if errorlevel 1 start "Painel ComunicaSertao - nao fechar" /min /d "%~dp0painel-prefeitura" cmd /k "node node_modules\vite\bin\vite.js --host 127.0.0.1 --port 5173 --strictPort"

echo 3. Aguardando ficar pronto...
set TENTATIVAS=0

:esperar
set /a TENTATIVAS+=1
if %TENTATIVAS% GTR 60 (
    echo ERRO: o sistema nao respondeu. Veja as mensagens nas janelas minimizadas.
    goto falha
)
ping -n 2 127.0.0.1 >nul
curl.exe -s -f -m 2 -o nul http://127.0.0.1:8000/chat
if errorlevel 1 goto esperar
curl.exe -s -f -m 2 -o nul http://127.0.0.1:5173/
if errorlevel 1 goto esperar

echo 4. Abrindo o navegador...
start "" "http://127.0.0.1:5173/"
ping -n 2 127.0.0.1 >nul
start "" "http://127.0.0.1:8000/chat"

echo.
echo ========================================================
echo   Sistema pronto!
echo   Painel da Prefeitura:  http://127.0.0.1:5173/
echo   Simulador de conversa: http://127.0.0.1:8000/chat
echo.
echo   Para encerrar, feche as duas janelas minimizadas.
echo ========================================================
pause
exit /b 0

:erro_instalacao
echo.
echo ERRO na instalacao. Confira a internet e tente de novo.

:falha
echo.
pause
exit /b 1
