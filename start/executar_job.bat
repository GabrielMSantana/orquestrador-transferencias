@echo off
rem Uso no Agendador de Tarefas: executar_job.bat credor_a
rem Roda a partir da raiz do projeto, com a venv do projeto.

set "PROJECT_DIR=%~dp0.."
cd /d "%PROJECT_DIR%"

call "%PROJECT_DIR%\.venv\Scripts\activate.bat"

python -m scripts.busca_arquivo_%1
