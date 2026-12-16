@echo off
rem ============================================================
rem  Le cerveau de VOLINE sur ta carte graphique (llama.cpp)
rem
rem  Avant de lancer ce fichier :
rem    1. Telecharge la version CUDA de llama.cpp (voir README,
rem       section Le cerveau GGUF)
rem    2. Cree un sous-dossier « llama » et place llama-server.exe
rem       et tous les fichiers .dll de l'archive DEDANS
rem       (tout ensemble : l'exe a besoin des dll a cote de lui)
rem
rem  Cette fenetre doit rester OUVERTE pendant que VOLINE tourne.
rem ============================================================
echo Le cerveau de VOLINE demarre sur la carte graphique...
llama\llama-server.exe -m data\modeles\voline.gguf -c 4096 -ngl 99 --port 8080
pause
