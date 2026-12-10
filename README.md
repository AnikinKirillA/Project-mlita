# Project-mlita

## Разработка модуля

1. Создать виртуальное окружение Python:

- Linux:

    ```bash
    python -m venv .venv
    source .venv/bin/activate
    ```

- Windows (PowerShell):

    ```powershell
    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    ```

- Windows (cmd.exe):

    ```cmd
    py -m venv .venv
    .venv\Scripts\activate.bat
    ```

2. Установить проект:

   ```text
   python -m pip install -e ".[dev]"
   ```

3. Разработка:
- Создать модуль в `src/<module_name>`
- Создать `__init__.py` в `src/<module_name>/` (можно пустым, см. src/verifier/)

## Команды для запуска:
- Запуск программы
```bash
python -m main / mlita
```

- Прогнать тесты:
```bash
python -m pytest
```
