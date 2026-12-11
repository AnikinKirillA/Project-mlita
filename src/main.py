import sys
import argparse
from pathlib import Path
from gui.renderer import run_gui
from verifier.parser import (
    parse_program,
    ParseError
)

def main():
    parser = argparse.ArgumentParser(
        prog='app',
        description='Верификатор программ'
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument("-i", "--input_file", help="Любой текстовый файл с программой")
    group.add_argument("-t", "--text", "--program", help="Текст программы в явном виде (Зависит от ОС, лучше исп. -i)")
    group.add_argument("-g", "--gui", action="store_true", help="Запуск программы в графическом режиме")

    args = parser.parse_args()

    if len(sys.argv) == 1:
        parser.print_help()
        return 0

    if(args.input_file):
        path = Path(args.input_file)

        try:
            program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))
        except FileNotFoundError:
            print(f"Файл '{path}' не найден!")
            return 1
        except IsADirectoryError:
            print(f"Передана директория вместо файла!")
            return 1
        except ParseError:
            print(f"Не удалось разобрать программу (TODO)!")
            return 1

        print("Программа разобрана корректно")

    if(args.text):
        try:
            program = parse_program(str(args.text))
        except ParseError:
            print(f"Не удалось разобрать программу (TODO)!")
            return 1

        print("Программа разобрана корректно")

    if(args.gui):
        run_gui()

if __name__ == "__main__":
    sys.exit(main())