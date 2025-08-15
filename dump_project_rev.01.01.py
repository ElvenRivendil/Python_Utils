# """
# dump_project.py

# Утилита для создания текстового дампа проекта с разделением по токенам и многотомным выводом.

# Дата создания: 2025-08-12
# Время создания: ______
# # Разработчик: ElvenRivendil
# // Скрипт разработан с помощью ИИ-ассистента Днева (СЭЭ, ж, ChatGPT-5 mini)
# // Консультации и поддержка по вопросам — в рамках сессии с Дневой
# // Версия: rev.01.01
# Источник: Самописный скрипт, адаптация под задачи проектов на React, Node, Python, Php, и т.д.

# Требования:
#  - Python 3.8+
#  - tqdm

# Запуск: python3 dump_project.py /путь/к/проекту [путь/к/выходному_файлу[/имя выходного файла.txt]]

# """
import os
import sys
from pathlib import Path
from tqdm import tqdm
from datetime import datetime

PREFIX_IGNORE = ("1_N_", "1_Doc_", "1_Sys_", "N_")

BIN_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".ico",
    ".zip", ".exe", ".dll", ".so", ".dylib", ".bin", ".7z",
    ".rar", ".tar", ".gz", ".mp3", ".mp4", ".avi", ".mov",
    ".wmv", ".flv", ".mkv", ".pdf", ".class", ".jar",
    # "json"
)

MAX_TOKENS_PER_FILE = 100000  # Максимальное число токенов в одном выходном дампе
MAX_TOKENS_SINGLE_FILE = 100000  # Порог, выше которого файл разбивается на части

def load_gitignore_patterns(gitignore_file: Path):
    patterns = []
    if gitignore_file.exists():
        with gitignore_file.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    patterns.append(line)
    return patterns

def should_ignore(rel_path: Path, patterns) -> bool:
    if ".git" in rel_path.parts:
        return True

    for part in rel_path.parts:
        if any(part.startswith(prefix) for prefix in PREFIX_IGNORE):
            return True

    path_str = str(rel_path).replace("\\", "/")
    for pattern in patterns:
        pattern = pattern.rstrip("/")
        if "/" not in pattern and pattern == rel_path.name:
            return True
        if path_str == pattern or path_str.startswith(pattern + "/"):
            return True

    return False

def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)

def format_with_spaces(number: int) -> str:
    return f"{number:,}".replace(",", " ")

def format_size_bytes(size_bytes: int) -> str:
    for unit in ['байт', 'kB', 'MB', 'GB']:
        if size_bytes < 1024 or unit == 'GB':
            return f"{format_with_spaces(size_bytes)} {unit}"
        size_bytes = size_bytes // 1024

def get_max_depth(path: Path, ignore_patterns, root_path: Path, current_depth=0) -> int:
    try:
        rel_path = path.relative_to(root_path)
    except ValueError:
        rel_path = path

    if should_ignore(rel_path, ignore_patterns):
        return current_depth
    if not path.is_dir():
        return current_depth

    depths = [current_depth]
    try:
        for e in path.iterdir():
            depths.append(get_max_depth(e, ignore_patterns, root_path, current_depth + 1))
    except Exception:
        pass
    return max(depths)

def build_tree_lines(path: Path, ignore_patterns, root_path: Path, depth=0, max_depth=10, prefix=""):
    if depth > max_depth:
        return []

    lines = []
    try:
        entries = sorted([e for e in path.iterdir() if not should_ignore(e.relative_to(root_path), ignore_patterns)])
    except Exception:
        return lines

    for i, entry in enumerate(entries):
        connector = "└── " if i == len(entries) - 1 else "├── "
        lines.append(f"{prefix}{connector}{entry.name}")
        if entry.is_dir():
            extension = "    " if i == len(entries) - 1 else "│   "
            lines.extend(build_tree_lines(entry, ignore_patterns, root_path, depth + 1, max_depth, prefix + extension))
    return lines

def confirm_overwrite(files_to_check):
    while True:
        answer = input(f"Найдены существующие файлы:\n" + "\n".join(str(f) for f in files_to_check) + "\nПерезаписать все? (y/n): ").strip().lower()
        if answer == 'y':
            return True
        elif answer == 'n':
            return False

def write_dump_file(file_path: Path, header: str, content_lines: list, total_tokens: int, is_last_file: bool = False, total_size_all: int = 0, total_tokens_all: int = 0):
    with file_path.open("w", encoding="utf-8") as out:
        out.write(header)
        out.write("\n".join(content_lines))
        out.write(f"\n\n=== Dump summary ===\n")
        size_bytes = file_path.stat().st_size
        out.write(f"Total dump size: {format_size_bytes(size_bytes)}\n")
        out.write(f"Total tokens estimate: {format_with_spaces(total_tokens)}\n")
        if is_last_file:
            out.write(f"\n=== Overall dump summary ===\n")
            out.write(f"Total dump size (all files): {format_size_bytes(total_size_all)}\n")
            out.write(f"Total tokens estimate (all files): {format_with_spaces(total_tokens_all)}\n")

def write_structure_file(structure_file_path: Path, output_files_info, tree_lines, max_depth, base_name, big_files_info):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header_lines = [
        f"Дата и время генерации: {now_str}",
        f"Имя файла: {structure_file_path.name}",
    ]
    if output_files_info:
        prev_name, prev_size, prev_tokens = output_files_info[-1]
        header_lines.append(f"Предыдущий файл: {prev_name.name}")
        header_lines.append(f"Размер предыдущего файла: {format_size_bytes(prev_size)}")
        header_lines.append(f"Токены предыдущего файла: {format_with_spaces(prev_tokens)}")
    else:
        header_lines.append("Предыдущий файл: отсутствует")

    content_lines = []
    content_lines.append("\n\n=== Список всех файлов дампа ===\n")
    total_size_all = 0
    total_tokens_all = 0
    for fpath, size, tokens in output_files_info:
        content_lines.append(f" - {fpath.name}: размер {format_size_bytes(size)}, токенов ~{format_with_spaces(tokens)}")
        total_size_all += size
        total_tokens_all += tokens

    if big_files_info:
        content_lines.append("\n\n=== Файлы, превышающие лимит токенов и разбитые по частям ===\n")
        for big_file, b_size, b_tokens in big_files_info:
            content_lines.append(f" - {big_file}: размер {format_size_bytes(b_size)}, токенов ~{format_with_spaces(b_tokens)}")

    content_lines.append(f"\n=== Command: tree -{max_depth} ===\n")
    content_lines.extend(tree_lines)

    content_lines.append(f"\n\n=== Итоговые данные ===\n")
    content_lines.append(f"Общий размер файлов: {format_size_bytes(total_size_all)}")
    content_lines.append(f"Общее количество токенов: ~{format_with_spaces(total_tokens_all)}")

    with structure_file_path.open("w", encoding="utf-8") as out:
        out.write("\n".join(header_lines) + "\n\n")
        out.write("\n".join(content_lines))

def split_large_content(content: str, max_tokens: int):
    # Простейшее разбиение текста по символам, примерно на части ~max_tokens*4 символов
    # чтобы приблизительно не превышать лимит токенов
    approx_chunk_size = max_tokens * 4
    chunks = []
    start = 0
    while start < len(content):
        end = start + approx_chunk_size
        chunks.append(content[start:end])
        start = end
    return chunks

def main():
    if len(sys.argv) < 2:
        print("Использование: python dump_project.py /путь/к/проекту [путь/к/выходному_файлу]")
        sys.exit(1)

    project_dir = Path(sys.argv[1]).resolve()

# Определяем поведение в зависимости от второго аргумента
    if len(sys.argv) >= 3:
        output_arg = Path(sys.argv[2]).resolve()
        if output_arg.exists() and output_arg.is_dir():
            # Второй аргумент — директория
            output_dir = output_arg
            output_dir.mkdir(parents=True, exist_ok=True)
            base_name = project_dir.name + "_dump"
            ext = ".md"
            output_file = output_dir / (base_name + ext)
        elif output_arg.suffix:  
            # Второй аргумент — файл (с путём или без)
            output_dir = output_arg.parent
            output_dir.mkdir(parents=True, exist_ok=True)
            base_name = output_arg.stem
            ext = output_arg.suffix
            output_file = output_arg
        else:
            # Второй аргумент — путь к директории, но она не существует
            output_dir = output_arg
            output_dir.mkdir(parents=True, exist_ok=True)
            base_name = project_dir.name + "_dump"
            ext = ".md"
            output_file = output_dir / (base_name + ext)
    else:
        # Нет второго аргумента — папка dump в текущей директории запуска
        script_dir = Path.cwd()
        output_dir = script_dir / "dump"
        output_dir.mkdir(parents=True, exist_ok=True)
        base_name = project_dir.name + "_dump"
        ext = ".md"
        output_file = output_dir / (base_name + ext)


    gitignore_file = project_dir / ".gitignore"
    ignore_patterns = load_gitignore_patterns(gitignore_file)

    max_depth = get_max_depth(project_dir, ignore_patterns, project_dir)
    tree_lines = [project_dir.name] + build_tree_lines(project_dir, ignore_patterns, project_dir, max_depth=max_depth)

    files_to_dump = []
    for root, _, files in os.walk(project_dir):
        root_path = Path(root)
        for file in files:
            file_path = root_path / file
            try:
                rel_path = file_path.relative_to(project_dir)
            except ValueError:
                rel_path = file_path

            if should_ignore(rel_path, ignore_patterns):
                continue
            if file.lower() == "package-lock.json":
                continue
            if file.lower().endswith(BIN_EXTENSIONS):
                continue

            files_to_dump.append(file_path)

    if len(files_to_dump) == 0:
        print("Нет файлов для дампа.")
        sys.exit(0)

    # Проверяем режим мультифайловости и создаём список файлов вывода
    multiple_files_mode = False
    temp_tokens = 0
    count_files = 1
    for file_path in files_to_dump:
        try:
            with file_path.open("r", encoding="utf-8") as f:
                content = f.read()
            tokens = estimate_tokens(content)
        except Exception:
            tokens = 0

        if tokens > MAX_TOKENS_SINGLE_FILE:
            # Файл больше порога - всегда многопартовый дамп
            multiple_files_mode = True
        if temp_tokens + tokens > MAX_TOKENS_PER_FILE:
            multiple_files_mode = True
            temp_tokens = tokens
            count_files += 1
        else:
            temp_tokens += tokens

    if multiple_files_mode:
        output_dir = output_dir / base_name
        if not output_dir.exists():
            output_dir.mkdir(parents=True)
        output_files = [output_dir / f"{base_name}_{i}{ext}" for i in range(1, count_files + 10)]  # запас файлов на разбивку
    else:
        output_files = [output_file]

    # Проверка на существующие файлы
    existing_files = [f for f in output_files if f.exists()]
    if multiple_files_mode:
        structure_file = output_dir / f"{base_name}_structure{ext}"
    else:
        structure_file = output_dir / f"{base_name}_structure{ext}"
    if structure_file.exists():
        existing_files.append(structure_file)

    if existing_files:
        if not confirm_overwrite(existing_files):
            print("Отмена записи. Выход.")
            sys.exit(0)

    current_file_index = 0
    current_tokens = 0
    content_lines = []

    prev_file_name = None
    prev_file_size = None
    prev_file_tokens = None

    first_file = True

    files_info = []
    big_files_info = []  # Список файлов, превышающих MAX_TOKENS_SINGLE_FILE, для отчётов

    total_tokens_all = 0
    total_size_all = 0

    # Храним остатки больших файлов, которые надо дозаписать в следующие дампы
    leftover_big_file_parts = []

    def add_big_file_list_section(lines, big_files):
        lines.append("\n=== Файлы, превышающие лимит токенов и разбитые по частям ===\n")
        for big_file, b_size, b_tokens in big_files:
            lines.append(f" - {big_file}: размер {format_size_bytes(b_size)}, токенов ~{format_with_spaces(b_tokens)}")
        lines.append("\n")

    with tqdm(total=len(files_to_dump), desc="Dumping files", unit="file") as pbar:
        for file_path in files_to_dump:
            try:
                rel_path = file_path.relative_to(project_dir)
            except ValueError:
                rel_path = file_path

            try:
                with file_path.open("r", encoding="utf-8") as f:
                    content = f.read()
                tokens = estimate_tokens(content)
            except Exception as e:
                tqdm.write(f"{rel_path} — не удалось прочитать: {e}")
                tokens = 0
                content = ""

            # Обрабатываем остатки больших файлов, если есть - вставляем в начало нового файла
            while leftover_big_file_parts and current_tokens >= MAX_TOKENS_PER_FILE:
                # записываем текущий файл и переключаемся
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                header_lines = [f"Дата и время генерации: {now_str}",
                                f"Имя файла: {output_files[current_file_index].name}"]

                if prev_file_name:
                    header_lines.append(f"Предыдущий файл: {prev_file_name}")
                    header_lines.append(f"Размер предыдущего файла: {format_size_bytes(prev_file_size)}")
                    header_lines.append(f"Токены предыдущего файла: {format_with_spaces(prev_file_tokens)}")
                else:
                    header_lines.append("Предыдущий файл: отсутствует")

                if current_file_index == 0 and first_file:
                    header_lines.append("\n=== Command: tree -{} ===".format(max_depth))
                    header_lines.extend(tree_lines)
                    first_file = False

                # Добавляем раздел про большие файлы
                add_big_file_list_section(header_lines, big_files_info)

                header = "\n".join(header_lines) + "\n\n"
                write_dump_file(output_files[current_file_index], header, content_lines, current_tokens)

                size_bytes = output_files[current_file_index].stat().st_size
                files_info.append((output_files[current_file_index], size_bytes, current_tokens))
                total_tokens_all += current_tokens
                total_size_all += size_bytes

                prev_file_name = output_files[current_file_index].name
                prev_file_size = size_bytes
                prev_file_tokens = current_tokens

                current_file_index += 1
                current_tokens = 0
                content_lines = []

            # Если файл слишком большой - разбиваем
            if tokens > MAX_TOKENS_SINGLE_FILE:
                big_files_info.append((rel_path, len(content.encode("utf-8")), tokens))
                chunks = split_large_content(content, MAX_TOKENS_SINGLE_FILE)
                chunk_index = 0
                while chunk_index < len(chunks):
                    chunk = chunks[chunk_index]
                    chunk_tokens = estimate_tokens(chunk)

                    if current_tokens + chunk_tokens > MAX_TOKENS_PER_FILE and content_lines:
                        # Записываем текущий дамп
                        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        header_lines = [f"Дата и время генерации: {now_str}",
                                        f"Имя файла: {output_files[current_file_index].name}"]

                        if prev_file_name:
                            header_lines.append(f"Предыдущий файл: {prev_file_name}")
                            header_lines.append(f"Размер предыдущего файла: {format_size_bytes(prev_file_size)}")
                            header_lines.append(f"Токены предыдущего файла: {format_with_spaces(prev_file_tokens)}")
                        else:
                            header_lines.append("Предыдущий файл: отсутствует")

                        if current_file_index == 0 and first_file:
                            header_lines.append("\n=== Command: tree -{} ===".format(max_depth))
                            header_lines.extend(tree_lines)
                            first_file = False

                        # Добавляем раздел про большие файлы
                        add_big_file_list_section(header_lines, big_files_info)

                        header = "\n".join(header_lines) + "\n\n"
                        write_dump_file(output_files[current_file_index], header, content_lines, current_tokens)

                        size_bytes = output_files[current_file_index].stat().st_size
                        files_info.append((output_files[current_file_index], size_bytes, current_tokens))
                        total_tokens_all += current_tokens
                        total_size_all += size_bytes

                        prev_file_name = output_files[current_file_index].name
                        prev_file_size = size_bytes
                        prev_file_tokens = current_tokens

                        current_file_index += 1
                        current_tokens = 0
                        content_lines = []

                    # Добавляем часть файла
                    content_lines.append("\n--\n")
                    content_lines.append(f"========================>>> {rel_path} (chunk {chunk_index + 1}/{len(chunks)})\n\n")
                    content_lines.append(f"./{rel_path}\n\n")
                    content_lines.append(chunk + "\n")
                    content_lines.append(f"\n========================>>>/// {rel_path} (chunk {chunk_index + 1}/{len(chunks)})\n")
                    content_lines.append("--\n")

                    current_tokens += chunk_tokens
                    chunk_index += 1

                pbar.update(1)
                continue

            # Обычное добавление файла целиком
            if current_tokens + tokens > MAX_TOKENS_PER_FILE and content_lines:
                # Записываем текущий дамп
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                header_lines = [f"Дата и время генерации: {now_str}",
                                f"Имя файла: {output_files[current_file_index].name}"]

                if prev_file_name:
                    header_lines.append(f"Предыдущий файл: {prev_file_name}")
                    header_lines.append(f"Размер предыдущего файла: {format_size_bytes(prev_file_size)}")
                    header_lines.append(f"Токены предыдущего файла: {format_with_spaces(prev_file_tokens)}")
                else:
                    header_lines.append("Предыдущий файл: отсутствует")

                if current_file_index == 0 and first_file:
                    header_lines.append("\n=== Command: tree -{} ===".format(max_depth))
                    header_lines.extend(tree_lines)
                    first_file = False

                # Добавляем раздел про большие файлы
                add_big_file_list_section(header_lines, big_files_info)

                header = "\n".join(header_lines) + "\n\n"
                write_dump_file(output_files[current_file_index], header, content_lines, current_tokens)

                size_bytes = output_files[current_file_index].stat().st_size
                files_info.append((output_files[current_file_index], size_bytes, current_tokens))
                total_tokens_all += current_tokens
                total_size_all += size_bytes

                prev_file_name = output_files[current_file_index].name
                prev_file_size = size_bytes
                prev_file_tokens = current_tokens

                current_file_index += 1
                current_tokens = 0
                content_lines = []

            # Добавляем файл целиком
            content_lines.append("\n--\n")
            content_lines.append(f"========================>>> {rel_path}\n\n")
            content_lines.append(f"./{rel_path}\n\n")
            content_lines.append(content + "\n")
            content_lines.append(f"\n========================>>>/// {rel_path}\n")
            content_lines.append("--\n")
            current_tokens += tokens

            pbar.update(1)

        # Записываем последний файл
        if content_lines:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            header_lines = [f"Дата и время генерации: {now_str}",
                            f"Имя файла: {output_files[current_file_index].name}"]
            if prev_file_name:
                header_lines.append(f"Предыдущий файл: {prev_file_name}")
                header_lines.append(f"Размер предыдущего файла: {format_size_bytes(prev_file_size)}")
                header_lines.append(f"Токены предыдущего файла: {format_with_spaces(prev_file_tokens)}")
            else:
                header_lines.append("Предыдущий файл: отсутствует")

            if current_file_index == 0 and first_file:
                header_lines.append("\n=== Command: tree -{} ===".format(max_depth))
                header_lines.extend(tree_lines)
                first_file = False

            # Добавляем раздел про большие файлы
            add_big_file_list_section(header_lines, big_files_info)

            header = "\n".join(header_lines) + "\n\n"

            write_dump_file(output_files[current_file_index], header, content_lines, current_tokens, True, total_size_all + current_tokens, total_tokens_all + current_tokens)

            size_bytes = output_files[current_file_index].stat().st_size
            files_info.append((output_files[current_file_index], size_bytes, current_tokens))
            total_tokens_all += current_tokens
            total_size_all += size_bytes

    # Создаём файл с _structure
    write_structure_file(structure_file, files_info, tree_lines, max_depth, base_name, big_files_info)

    # Вывод итоговой информации в консоль
    print("\nСозданные файлы дампа:")
    for fpath, size, tokens in files_info:
        print(f" - {fpath}: размер {format_size_bytes(size)}, токенов ~{format_with_spaces(tokens)}")
    print(f" - {structure_file}: структура проекта и метаданные")

    print(f"\nОбщее количество файлов: {len(files_info) + 1}")
    print(f"Общий размер файлов: {format_size_bytes(total_size_all + structure_file.stat().st_size)}")
    print(f"Общее количество токенов: ~{format_with_spaces(total_tokens_all)}")

    print(f"\nГотово! Дампы сохранены в: {output_dir if multiple_files_mode else output_files[0]}")
    print(f"Лимит токенов на файл: {MAX_TOKENS_PER_FILE}")
    print(f"Порог для разбиения больших файлов: {MAX_TOKENS_SINGLE_FILE}")

if __name__ == "__main__":
    main()
