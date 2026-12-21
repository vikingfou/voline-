@echo off
rem ============================================================
rem  Demarre STELLA en un double-clic.
rem
rem  1. Lance le cerveau (llama-server, carte graphique) dans
rem     sa propre fenetre : elle doit rester OUVERTE.
rem  2. Attend quelques secondes, puis ouvre STELLA.
rem ============================================================
echo Demarrage du cerveau de VOLINE (carte graphique)...
start "Cerveau de VOLINE" cmd /k "llama\llama-server.exe -m data\modeles\voline.gguf -c 4096 -ngl 99 --port 8080"
echo Attente du cerveau (3 secondes)...
timeout /t 3 /nobreak >nul
echo Ouverture de STELLA...
python stella.py
echo.
echo STELLA est fermee. Tu peux fermer aussi la fenetre du cerveau.
pause
