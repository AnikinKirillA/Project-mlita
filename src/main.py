import sys
import argparse
from pathlib import Path
from verifier.parser import (
    parse_program,
    ParseError
)

CLI_BUILD = True


def main():
    if (CLI_BUILD):
        parser = argparse.ArgumentParser(
            prog='app',
            description='Верификатор программ'
        )

        group = parser.add_mutually_exclusive_group()
        group.add_argument("-i", "--input_file", help="Любой текстовый файл с программой")
        group.add_argument("-t", "--text", "--program", help="Текст программы в явном виде (Зависит от ОС, лучше исп. -i)")

        args = parser.parse_args()

        if len(sys.argv) == 1:
            parser.print_help()
            sys.exit(0)

        if(args.input_file):
            path = Path(args.input_file)

            try:
                program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))
            except FileNotFoundError:
                print(f"Файл '{path}' не найден!")
                sys.exit(0)
            except IsADirectoryError:
                print(f"Передана директория вместо файла!")
                sys.exit(0)
            except ParseError:
                print(f"Не удалось разобрать программу (TODO)!")
                sys.exit(0)

            print("Программа разобрана корректно")

        if(args.text):
            try:
                program = parse_program(str(args.text))
            except ParseError:
                print(f"Не удалось разобрать программу (TODO)!")
                sys.exit(0)

            print("Программа разобрана корректно")

if __name__ == "__main__":
    main()