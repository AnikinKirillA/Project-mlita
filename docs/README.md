# Project-mlita

## Как установить верификатор

1. Создать виртуальное окружение Python (cм. раздел **Разработка Модуля**)
2. Установить проект:
```
pip install .
```

## Использование верификатора
- Запуск программы:
```bash
app [-h] - Вывод справочной информации
app -i INPUT_FILE - Верификация программы в режиме CLI
app -g - Запуск графической версии
```

- Прогнать тесты:
```bash
python -m pytest
```

## Архитектура проекта
```
             [Парсер] → AST + аннотации
                ↓
     [Семантика wp / VC-генератор] → набор формул (VC)
                ↓
        ┌───────┴───────┐
        ↓               ↓
[Z3-адаптер]   [Пропозициональный решатель DPLL]
        ↓               ↓
        └───────┬───────┘
                ↓
            [Вердикт]
                ↓
[Доказано / опровергнуто (контрпример) / неизвестно]
```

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
- Модули добавлять в `src/verifier/`
- Тесты добавлять в `tests/`
- Примеры программ в `examples/`

