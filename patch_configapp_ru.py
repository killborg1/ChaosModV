#!/usr/bin/env python3
from pathlib import Path
import argparse
import json
import re
import shutil
import sys
from datetime import datetime


def backup(path: Path):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = path.with_suffix(path.suffix + f".configapp_ru_backup_{stamp}")
    shutil.copy2(path, dst)
    return dst


def _flex_pattern(value: str) -> str:
    parts = re.split(r"\s+", value.strip())
    return r"\s+".join(re.escape(part) for part in parts if part)


def replace_idempotent(text: str, old: str, new: str, label: str, required: bool = True) -> str:
    if old in text:
        return text.replace(old, new)
    if new in text:
        return text

    old_pattern = _flex_pattern(old)
    match = re.search(old_pattern, text, flags=re.S)
    if match:
        return text[:match.start()] + new + text[match.end():]

    new_pattern = _flex_pattern(new)
    if re.search(new_pattern, text, flags=re.S):
        return text

    if required:
        raise RuntimeError(
            f"Не найден ожидаемый фрагмент ({label}). "
            "Патчер остановлен, чтобы не оставить интерфейс переведённым частично."
        )
    return text

def patch_file(repo: Path, rel: str, replacements: list[tuple[str, str, str, bool]]):
    path = repo / rel
    if not path.exists():
        raise RuntimeError(f"Не найден файл: {rel}")

    # Исходники ConfigApp 2.2.1 в основном сохранены с Windows CRLF.
    # Старый патчер сравнивал многострочные фрагменты только с LF,
    # поэтому часть корректных файлов ошибочно считалась несовместимой.
    original_raw = path.read_text(encoding="utf-8-sig")
    original = original_raw.replace("\r\n", "\n").replace("\r", "\n")
    text = original

    for old, new, label, required in replacements:
        old = old.replace("\r\n", "\n").replace("\r", "\n")
        new = new.replace("\r\n", "\n").replace("\r", "\n")
        text = replace_idempotent(text, old, new, f"{rel}: {label}", required)

    if text != original:
        backup(path)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"{rel}: OK")
    else:
        print(f"{rel}: уже переведён")


def cs_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def generate_russian_effect_names(repo: Path, names: dict[str, str]):
    target = repo / "ConfigApp/RussianEffectNames.cs"
    lines = [
        "using System.Collections.Generic;",
        "",
        "namespace ConfigApp",
        "{",
        "    internal static class RussianEffectNames",
        "    {",
        "        private static readonly IReadOnlyDictionary<string, string> Names =",
        "            new Dictionary<string, string>",
        "            {",
    ]
    for effect_id, name in sorted(names.items()):
        lines.append(f'                ["{cs_escape(effect_id)}"] = "{cs_escape(name)}",')
    lines += [
        "            };",
        "",
        "        public static string Get(string effectId, string? fallback = null)",
        "        {",
        "            return Names.TryGetValue(effectId, out var name) ? name : (fallback ?? effectId);",
        "        }",
        "",
        "        public static bool TryGet(string effectId, out string name)",
        "        {",
        "            return Names.TryGetValue(effectId, out name!);",
        "        }",
        "    }",
        "}",
        "",
    ]
    content = "\n".join(lines)
    if target.exists() and target.read_text(encoding="utf-8-sig") == content:
        print("ConfigApp/RussianEffectNames.cs: уже актуален")
        return
    if target.exists():
        backup(target)
    target.write_text(content, encoding="utf-8", newline="\n")
    print(f"ConfigApp/RussianEffectNames.cs: OK ({len(names)} эффектов)")



def ensure_builtin_russian_effect_names(repo: Path):
    path = repo / "ConfigApp/MainWindow.xaml.cs"
    if not path.exists():
        raise RuntimeError("Не найден ConfigApp/MainWindow.xaml.cs")

    original = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")

    if "RussianEffectNames.Get(effectId, builtInInfo.Name)" in original:
        print("ConfigApp/MainWindow.xaml.cs: русский CustomName уже подключён")
        return

    start_match = re.search(
        r"private\s+EffectData\s+GetEffectData\s*\(\s*string\s+effectId\s*\)\s*\{",
        original,
        flags=re.S,
    )
    if not start_match:
        raise RuntimeError("Не удалось найти GetEffectData(string effectId)")

    next_method = re.search(
        r"\n\s*private\s+void\s+ParseConfigFile\s*\(\s*\)",
        original[start_match.end():],
        flags=re.S,
    )
    if not next_method:
        raise RuntimeError("Не удалось найти ParseConfigFile() после GetEffectData()")

    method_end = start_match.end() + next_method.start()
    method_text = original[start_match.start():method_end]

    returns = list(re.finditer(r"return\s+effectData\s*;", method_text))
    if not returns:
        raise RuntimeError("В GetEffectData() не найден return effectData;")

    ret = returns[-1]
    abs_ret_start = start_match.start() + ret.start()

    # Preserve indentation of return statement.
    line_start = original.rfind("\n", 0, abs_ret_start) + 1
    indent_match = re.match(r"[ \t]*", original[line_start:abs_ret_start])
    indent = indent_match.group(0) if indent_match else "            "

    injection = (
        f"{indent}if (EffectsMap.TryGetValue(effectId, out var builtInInfo) && "
        "string.IsNullOrWhiteSpace(effectData.CustomName))\n"
        f"{indent}    effectData.CustomName = RussianEffectNames.Get(effectId, builtInInfo.Name);\n\n"
    )

    new_text = original[:abs_ret_start] + injection + original[abs_ret_start:]

    backup(path)
    path.write_text(new_text, encoding="utf-8", newline="\n")
    print("ConfigApp/MainWindow.xaml.cs: русский CustomName подключён")


def main():
    ap = argparse.ArgumentParser(description="Полная русификация ConfigApp ChaosModV 2.2.1")
    ap.add_argument("repo", nargs="?", default=".", help="Корень репозитория ChaosModV")
    args = ap.parse_args()

    repo = Path(args.repo).expanduser().resolve()
    version = repo / "version.txt"
    if not version.exists():
        sys.exit("Не найден version.txt. Запусти скрипт из репозитория ChaosModV или передай путь к нему.")
    version_text = version.read_text(encoding="utf-8-sig").strip()
    if version_text != "2.2.1":
        sys.exit(f"Этот патч сделан для ChaosModV 2.2.1, а version.txt содержит: {version_text}")

    effects_path = Path(__file__).with_name("effects.json")
    if not effects_path.exists():
        sys.exit("Рядом с patch_configapp_ru.py должен лежать effects.json")

    raw = json.loads(effects_path.read_text(encoding="utf-8"))
    names = {}
    for effect_id, data in raw.items():
        if not isinstance(data, dict) or not isinstance(data.get("customName"), str) or not data["customName"].strip():
            sys.exit(f"Некорректная запись effects.json: {effect_id}")
        names[effect_id] = data["customName"]

    if len(names) != 369:
        sys.exit(f"Ожидалось 369 встроенных эффектов, найдено {len(names)}")

    generate_russian_effect_names(repo, names)

    # Main window + built-in effect names.
    patch_file(repo, "ConfigApp/MainWindow.xaml", [
        ('Title="ChaosModV Configuration"', 'Title="ChaosModV — Настройки"', "заголовок окна", True),
        ('Header="Effects"', 'Header="Эффекты"', "вкладка Эффекты", True),
        ('Watermark="Search for effect..."', 'Watermark="Поиск эффекта..."', "поиск эффектов", True),
        ('Header="Meta"', 'Header="Мета"', "вкладка Мета", True),
        (
            'Text="Meta effects modify various aspects of mod itself on a regular basis to add more variety.&#xA;They are not a part of the normal effects pool; instead, they are automatically dispatched by the mod on a fixed interval (configurable below)."',
            'Text="Мета-эффекты регулярно изменяют различные аспекты мода, добавляя разнообразие.&#xA;Они не входят в обычный пул эффектов: мод запускает их автоматически через заданный интервал (настраивается ниже)."',
            "описание мета-эффектов", True
        ),
        ('Text="How often should a new meta start (in seconds)?"', 'Text="Как часто запускать новый мета-эффект (сек.)?"', "интервал мета", True),
        ('Text="How long should meta effects last (in seconds)?"', 'Text="Сколько должны длиться мета-эффекты (сек.)?"', "длительность мета", True),
        ('Text="How long should short timed meta effects last (in seconds)?"', 'Text="Сколько должны длиться короткие мета-эффекты (сек.)?"', "короткие мета", True),
        (
            'Text="A new version is available! Visit the GTA5-Mods thread for a download and changelogs."',
            'Text="Доступна новая версия! Откройте GTA5-Mods, чтобы скачать её и посмотреть список изменений."',
            "обновление", True
        ),
        ('Content="Reset"', 'Content="Сбросить"', "кнопка сброса", True),
        ('Content="Save"', 'Content="Сохранить"', "кнопка сохранения", True),
    ])

    patch_file(repo, "ConfigApp/MainWindow.xaml.cs", [
        ('{ "Settings", new SettingsTab() }', '{ "Настройки", new SettingsTab() }', "вкладка Настройки", True),
        ('{ "Voting", new VotingTab() }', '{ "Голосование", new VotingTab() }', "вкладка Голосование", True),
        ('{ "Workshop", new WorkshopTab() }', '{ "Мастерская", new WorkshopTab() }', "вкладка Мастерская", True),
        ('{ "More", new MoreTab() }', '{ "Ещё", new MoreTab() }', "вкладка Ещё", True),
        (
            'MessageBox.Show("No permissions to write in the current directory. Try to either run the program with admin privileges or allow write access to the current directory.",\n'
            '                    "No Write Access", MessageBoxButton.OK, MessageBoxImage.Error);',
            'MessageBox.Show("Нет прав на запись в текущую папку. Запустите программу с правами администратора или разрешите запись в эту папку.",\n'
            '                    "Нет доступа на запись", MessageBoxButton.OK, MessageBoxImage.Error);',
            "ошибка прав записи", True
        ),
        ('update_available_label.Text = "You are on the newest version of the mod!";',
         'update_available_label.Text = "У вас установлена последняя версия мода!";',
         "последняя версия", True),
        ('update_available_label.Text = "Unable to check for new updates!";',
         'update_available_label.Text = "Не удалось проверить наличие обновлений!";',
         "ошибка проверки обновлений", True),

        # Apply Russian baseline to every built-in effect that has no explicit custom name.
        (
            '            return effectData;\n        }\n        private void ParseConfigFile()',
            '            if (EffectsMap.TryGetValue(effectId, out var builtInInfo) && string.IsNullOrWhiteSpace(effectData.CustomName))\n'
            '                effectData.CustomName = RussianEffectNames.Get(effectId, builtInInfo.Name);\n\n'
            '            return effectData;\n        }\n        private void ParseConfigFile()',
            "русское имя по умолчанию", False
        ),

        ('new TreeMenuItem("Player")', 'new TreeMenuItem("Игрок")', "категория Игрок", True),
        ('new TreeMenuItem("Vehicle")', 'new TreeMenuItem("Транспорт")', "категория Транспорт", True),
        ('new TreeMenuItem("Peds")', 'new TreeMenuItem("Персонажи")', "категория Персонажи", True),
        ('new TreeMenuItem("Screen")', 'new TreeMenuItem("Экран")', "категория Экран", True),
        ('new TreeMenuItem("Time")', 'new TreeMenuItem("Время")', "категория Время", True),
        ('new TreeMenuItem("Weather")', 'new TreeMenuItem("Погода")', "категория Погода", True),
        ('new TreeMenuItem("Misc")', 'new TreeMenuItem("Разное")', "категория Разное", True),
        ('new TreeMenuItem("Meta")', 'new TreeMenuItem("Мета")', "категория Мета", True),
        (
            'sortedEffects.Add(pair.Value.Name, (EffectId: pair.Key, pair.Value.EffectCategory));',
            'sortedEffects.Add(RussianEffectNames.Get(pair.Key, pair.Value.Name) + "\\u0001" + pair.Key, (EffectId: pair.Key, pair.Value.EffectCategory));',
            "сортировка по русскому имени", True
        ),
        ('var effectName = effect.Key;',
         "var effectName = effect.Key.Split('\\u0001')[0];",
         "отображаемое русское имя", True),

        (
            '"Config files reside inside the configs/ subdirectory now. Clicking OK will move the config files there. " +\n'
            '                    "If you want to play older versions of the mod you will have to move them back. Continue?"',
            '"Теперь файлы настроек находятся в подпапке configs/. Нажмите OK, чтобы переместить их туда. " +\n'
            '                    "Если захотите запускать старые версии мода, файлы придётся вернуть обратно. Продолжить?"',
            "перенос конфигов", True
        ),
        (
            '"WARNING: Starting with mod version 2.2 config files are automatically migrated to the new JSON format. Clicking OK will migrate your config files. " +\n'
            '                    "This will prevent you from using earlier mod versions with your existing config. Your old config files will be backed up to the configs/old/ directory. Continue?"',
            '"ВНИМАНИЕ: начиная с версии 2.2 файлы настроек автоматически переводятся в новый формат JSON. Нажмите OK, чтобы выполнить перенос. " +\n'
            '                    "После этого текущие настройки нельзя будет использовать в старых версиях мода. Старые файлы будут сохранены в configs/old/. Продолжить?"',
            "миграция JSON", True
        ),
        (
            'MessageBox.Show("Saved config!\\nMake sure to press CTRL + L in-game twice if mod is already running to reload the config.", "ChaosModV", MessageBoxButton.OK, MessageBoxImage.Information);',
            'MessageBox.Show("Настройки сохранены!\\nЕсли мод уже запущен, нажмите CTRL + L в игре два раза, чтобы перезагрузить конфигурацию.", "ChaosModV", MessageBoxButton.OK, MessageBoxImage.Information);',
            "сохранено", True
        ),
        ('MessageBox.Show("Are you sure you want to reset your config?", "ChaosModV",',
         'MessageBox.Show("Точно сбросить все настройки?", "ChaosModV",',
         "подтверждение сброса", True),
        ('MessageBox.Show("Do you want to reset your voting settings too?", "ChaosModV",',
         'MessageBox.Show("Сбросить также настройки голосования?", "ChaosModV",',
         "сброс голосования", True),
        ('MessageBox.Show("Config has been reverted to default settings!", "ChaosModV",',
         'MessageBox.Show("Настройки возвращены к значениям по умолчанию!", "ChaosModV",',
         "сброс завершён", True),
    ])

    ensure_builtin_russian_effect_names(repo)

    # Effect configuration.
    patch_file(repo, "ConfigApp/EffectConfig.xaml", [
        ('Title="Effect Config"', 'Title="Настройки эффекта"', "заголовок", True),
        ('Content="Rename Effect"', 'Content="Переименовать эффект"', "переименование", True),
        ('Content="Override Timed Effect Type"', 'Content="Изменить тип длительности эффекта"', "тип эффекта", True),
        ('Content="Override Timed Effect Timer Length (Seconds)"', 'Content="Изменить длительность эффекта (сек.)"', "длительность", True),
        (
            'Content="Set Effect Weight Multiplier (Affects chances of this effect occuring)&#xD;&#xA;lowest: 1, highest: 10, default: 5"',
            'Content="Вес эффекта (влияет на шанс выпадения)&#xD;&#xA;минимум: 1, максимум: 10, по умолчанию: 5"',
            "вес эффекта", True
        ),
        ('Content="Exclude Effect from Voting"', 'Content="Исключить эффект из голосования"', "исключение из голосования", True),
        ('Content="Shortcut (ESC to reset)"', 'Content="Горячая клавиша (ESC — сброс)"', "горячая клавиша", True),
        ('Text="None"', 'Text="Нет"', "нет клавиши", True),
        ('Content="Save"', 'Content="Сохранить"', "сохранить", True),
    ])

    patch_file(repo, "ConfigApp/EffectConfig.xaml.cs", [
        ('Title = effectInfo.Name;',
         'Title = effectId is not null ? RussianEffectNames.Get(effectId, effectInfo.Name) : effectInfo.Name;',
         "русский заголовок встроенного эффекта", True),
        ('"Normal",\n                    "Short",\n                    "Permanent"',
         '"Обычный",\n                    "Короткий",\n                    "Постоянный"',
         "типы длительности", True),
        ('"Default", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"',
         '"По умолчанию", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"',
         "вес по умолчанию", True),
        ('"Default", "Disabled", "Enabled"',
         '"По умолчанию", "Выключено", "Включено"',
         "состояние голосования", True),
        (
            'Sound to play when this effect gets activated: chaosmod/sounds/{effectId}.mp3\n'
            '                    Or create the following folder and drop mp3 files in there to play a random one: chaosmod/sounds/{effectId}',
            'Звук при запуске эффекта: chaosmod/sounds/{effectId}.mp3\n'
            '                    Или создайте эту папку и положите в неё MP3-файлы для случайного воспроизведения: chaosmod/sounds/{effectId}',
            "подсказка звуков", True
        ),
        ('effectconf_effect_shortcut_input.Text = "None";',
         'effectconf_effect_shortcut_input.Text = "Нет";',
         "сброс клавиши", True),
    ])

    # Settings tabs.
    patch_file(repo, "ConfigApp/Tabs/Settings/SettingsTab.cs", [
        ('{ "General", new GeneralTab() }', '{ "Основные", new GeneralTab() }', "Основные", True),
        ('{ "Modes", new ModesTab() }', '{ "Режимы", new ModesTab() }', "Режимы", True),
        ('{ "Shortcuts", new ShortcutsTab() }', '{ "Горячие клавиши", new ShortcutsTab() }', "Горячие клавиши", True),
        ('{ "Colors", new ColorsTab() }', '{ "Цвета", new ColorsTab() }', "Цвета", True),
        ('{ "Sounds", new SoundsTab() }', '{ "Звуки", new SoundsTab() }', "Звуки", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Settings/GeneralTab.cs", [
        ('"Disable mod on startup by default"', '"Отключать мод при запуске"', "запуск", True),
        ('"Max amount of simultaneously running effects"', '"Максимум одновременно активных эффектов"', "максимум эффектов", True),
        ('"Don\'t draw timer bar"', '"Не показывать полосу таймера"', "таймер", True),
        ('"Don\'t draw effect text"', '"Не показывать названия эффектов"', "текст эффектов", True),
        ('"Random Seed (Leave empty for random seed every time)"', '"Seed генератора (оставьте пустым для случайного значения)"', "seed", True),
        ('"Enable effect group weighting"', '"Учитывать вес групп эффектов"', "вес групп", True),
        ('"Show mod splash texts"', '"Показывать стартовые надписи мода"', "splash", True),
        ('"Allow prevention of repetitive mission fails (Failsafe)"', '"Защита от повторяющихся провалов миссий (Failsafe)"', "failsafe", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Settings/ModesTab.cs", [
        ('{ DispatchModeType.Time, "Time"}', '{ DispatchModeType.Time, "Время"}', "режим Время", True),
        ('{ DispatchModeType.Distance, "Distance" }', '{ DispatchModeType.Distance, "Расстояние" }', "режим Расстояние", True),
        ('"Effect dispatch mode"', '"Режим запуска эффектов"', "режим запуска", True),
        ('"New effect timer (in seconds)"', '"Новый эффект каждые (сек.)"', "таймер нового эффекта", True),
        ('"Timed effect duration (in seconds)"', '"Длительность временного эффекта (сек.)"', "длительность", True),
        ('"Short timed effect duration (in seconds)"', '"Длительность короткого эффекта (сек.)"', "короткий эффект", True),
        ('"Distance to activate effect (in meters)"', '"Расстояние для запуска эффекта (метры)"', "расстояние", True),
        ('"Type of travel distance"', '"Способ подсчёта расстояния"', "тип расстояния", True),
        ('                        "Distance",\n                        "Displacement"',
         '                        "Пройденный путь",\n                        "Перемещение"',
         "варианты расстояния", True),
        ('"Enable Crossing Challenge™"', '"Включить Crossing Challenge™"', "crossing", True),
        ('"Set respawn and finish points on the map. Reach the finish point without dying to win."',
         '"Установите на карте точки старта и финиша. Доберитесь до финиша, не погибнув."',
         "crossing tooltip", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Settings/ShortcutsTab.cs", [
        ('"Enable toggle mod shortcut (CTRL + L)"', '"Включить клавишу вкл./выкл. мода (CTRL + L)"', "toggle", True),
        ('"Enable clear active effects shortcut (CTRL + -)"', '"Включить очистку активных эффектов (CTRL + -)"', "clear", True),
        ('"Enable pause timer shortcut (CTRL + .)"', '"Включить паузу таймера (CTRL + .)"', "pause", True),
        ('"Enable effects menu (allows you to choose effects manually, CTRL + ,)"', '"Включить меню эффектов (ручной запуск, CTRL + ,)"', "menu", True),
        ('"Enable black screen softlock prevention shortcut (CTRL + SHIFT + K)"',
         '"Включить защиту от зависания на чёрном экране (CTRL + SHIFT + K)"', "softlock", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Settings/ColorsTab.cs", [
        ('"Timer bar color"', '"Цвет полосы таймера"', "цвет таймера", True),
        ('"Effect text color"', '"Цвет текста эффектов"', "цвет текста", True),
        ('"Effect timer bar color"', '"Цвет таймера активного эффекта"', "цвет таймера эффекта", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Settings/SoundsTab.cs", [
        ('"Use legacy MCI for effect sounds"', '"Использовать устаревший MCI для звуков эффектов"', "MCI", True),
    ])

    # Voting tabs.
    patch_file(repo, "ConfigApp/Tabs/Voting/VotingTab.cs", [
        ('{ "General", new GeneralTab() }', '{ "Основные", new GeneralTab() }', "Основные", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Voting/GeneralTab.cs", [
        (
            '"This feature allows viewers to vote for an effect from a collection of random ones each time the timer" +\n'
            '                " runs out by making use of respective platform\'s chat feature.\\nThere are specific options you can / must configure below." +\n'
            '                "\\nConsult the \\"chaosmod/README/voting/voting.txt\\" file for more information."',
            '"Эта функция позволяет зрителям голосовать за один из случайно выбранных эффектов каждый раз, когда заканчивается таймер," +\n'
            '                " используя чат выбранной платформы.\\nНиже находятся необходимые настройки." +\n'
            '                "\\nПодробнее: \\"chaosmod/README/voting/voting.txt\\"."',
            "описание голосования", True
        ),
        ('Content = "Enable Voting"', 'Content = "Включить голосование"', "включить голосование", True),
        ('"Voting Overlay Mode"', '"Режим отображения голосования"', "overlay mode", True),
        ('                    "Chat Messages",\n                    "In-Game Overlay",\n                    "OBS Overlay"',
         '                    "Сообщения в чате",\n                    "Оверлей в игре",\n                    "OBS Overlay"',
         "режимы overlay", True),
        ('"Enable \\"Random Effect\\" voteable option"', '"Добавить вариант «Случайный эффект»"', "random effect", True),
        (
            '"Only enable chat voting X seconds before new effect triggers\\n" +\n'
            '                "(Keep at 0 to allow chat to immediately vote, value can\'t be 1)"',
            '"Разрешать голосование в чате за X секунд до нового эффекта\\n" +\n'
            '                "(0 — голосовать можно сразу; значение 1 недопустимо)"',
            "время голосования", True
        ),
        ('"Limit voting to usernames (separated by , )"', '"Разрешить голосование только этим пользователям (через , )"', "пользователи", True),
        ('"Use character as prefix for voteable options"', '"Использовать символ перед номером варианта"', "префикс", True),
        ('Text = "---------- Proportional Voting Mode ----------"', 'Text = "---------- Пропорциональное голосование ----------"', "proportional header", True),
        ('"Enable proportional voting mode"', '"Включить пропорциональное голосование"', "proportional", True),
        ('"Include initial chance in evaluation"', '"Учитывать исходный шанс эффекта"', "initial chance", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Voting/TwitchTab.cs", [
        ('Content = "Enable Twitch Voting"', 'Content = "Включить голосование Twitch"', "enable Twitch", True),
        ('"Channel Name"', '"Название канала"', "channel", True),
        ('"Username"', '"Имя пользователя"', "username", True),
        ('"OAuth Token"', '"OAuth-токен"', "token", True),
    ])
    patch_file(repo, "ConfigApp/Tabs/Voting/DiscordTab.cs", [
        ('Text = "NOTE: This is still an experimental feature!"', 'Text = "ВНИМАНИЕ: это экспериментальная функция!"', "note", True),
        ('Content = "Enable Discord Voting"', 'Content = "Включить голосование Discord"', "enable Discord", True),
        ('"Bot Token"', '"Токен бота"', "bot token", True),
        (
            'Text = "The options below are only required if you want bot messages\\n" +\n'
            '                    "(e.g. if you have the \\"Chat Messages\\" voting overlay mode option set)"',
            'Text = "Параметры ниже нужны только для сообщений от бота\\n" +\n'
            '                    "(например, если выбран режим отображения «Сообщения в чате»)"',
            "bot message info", True
        ),
        ('"Server ID"', '"ID сервера"', "server id", True),
        ('"Channel ID"', '"ID канала"', "channel id", True),
    ])

    # More.
    patch_file(repo, "ConfigApp/Tabs/MoreTab.cs", [
        ('"Visit the mod page for more information"', '"Открыть страницу мода"', "mod page", True),
        ('"Enjoying the mod? Buy me a coffee! :)"', '"Нравится мод? Поддержите автора :)"', "donate", True),
        ('"Want to contribute to the mod? It\'s open source!"', '"Хотите помочь разработке? Исходный код открыт!"', "contribute", True),
        ('"Join our Discord for announcements, support and more!"', '"Присоединиться к Discord: новости, помощь и другое"', "Discord", True),
    ])

    # Dormant MetaTab — translate too for completeness.
    patch_file(repo, "ConfigApp/Tabs/MetaTab.cs", [
        (
            '"Meta effects modify various aspects of mod itself on a regular basis to add more variety." +\n'
            '                "\\nThey are not a part of the normal effects pool; instead, they are automatically dispatched by the mod on a fixed interval (configurable below)."',
            '"Мета-эффекты регулярно изменяют различные аспекты мода, добавляя разнообразие." +\n'
            '                "\\nОни не входят в обычный пул эффектов: мод запускает их автоматически через заданный интервал (настраивается ниже)."',
            "описание", True
        ),
        ('"How often should a new meta start (in seconds)?"', '"Как часто запускать новый мета-эффект (сек.)?"', "интервал", True),
        ('"How long should meta effects last (in seconds)?"', '"Сколько должны длиться мета-эффекты (сек.)?"', "длительность", True),
        ('"How long should short timed meta effects last (in seconds)?"', '"Сколько должны длиться короткие мета-эффекты (сек.)?"', "короткие", True),
    ])

    # Workshop: translate interface only. Submission Name/Author/Description and filenames are NOT translated.
    patch_file(repo, "ConfigApp/Tabs/WorkshopTab.cs", [
        ('{ SortingMode.Name, "Name" }', '{ SortingMode.Name, "Название" }', "sort name", True),
        ('{ SortingMode.LastUpdated, "Last Updated" }', '{ SortingMode.LastUpdated, "Обновлено" }', "sort updated", True),
        ('{ SortingMode.Author, "Author" }', '{ SortingMode.Author, "Автор" }', "sort author", True),
        ('getDataItem<string>(submissionData.name, "No Name")', 'getDataItem<string>(submissionData.name, "Без названия")', "fallback name", True),
        ('getDataItem<string>(submissionData.author, "No Author")', 'getDataItem<string>(submissionData.author, "Автор не указан")', "fallback author", True),
        ('getDataItem<string>(submissionData.description, "No Description")', 'getDataItem<string>(submissionData.description, "Нет описания")', "fallback description", True),
        ('MessageBox.Show($"Local submission \\"{id}\\" is missing a metadata.json."',
         'MessageBox.Show($"У локальной работы \\"{id}\\" отсутствует metadata.json."',
         "missing metadata", True),
        ('MessageBox.Show($"Local submission \\"{id}\\" has a corrupt metadata.json."',
         'MessageBox.Show($"У локальной работы \\"{id}\\" повреждён metadata.json."',
         "corrupt metadata", True),
        ('MessageBox.Show("Remote server provided no master submissions file! Can not fetch available submissions."',
         'MessageBox.Show("Сервер не предоставил основной файл работ. Не удалось получить список."',
         "remote no list", True),
        ('MessageBox.Show("Error occured while trying to fetch submissions from server! Please try again!"',
         'MessageBox.Show("Ошибка при получении работ с сервера. Попробуйте ещё раз!"',
         "remote fetch error", True),
        ('MessageBox.Show($"Specified workshop URL ({domain}) is invalid!"',
         'MessageBox.Show($"Указан неверный адрес мастерской ({domain})!"',
         "invalid URL", True),
        ('MessageBox.Show("Remote server provided a malformed master submissions file! Can not fetch available submissions."',
         'MessageBox.Show("Сервер вернул повреждённый основной файл работ. Не удалось получить список."',
         "malformed list", True),
        ('Text = "Sort By:"', 'Text = "Сортировка:"', "sort by", True),
        ('Content = "Show installed first"', 'Content = "Сначала установленные"', "installed first", True),
        ('Watermark = "Search"', 'Watermark = "Поиск"', "search", True),
        ('ToolTip = "Settings"', 'ToolTip = "Настройки"', "settings tooltip", True),
        ('ToolTip = "Refresh"', 'ToolTip = "Обновить"', "refresh tooltip", True),
        ('<MultiBinding StringFormat=""{}{0}&#x0a;By {1}"">', '<MultiBinding StringFormat=""{}{0}&#x0a;Автор: {1}"">', "author label", True),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopSubmissionItem.cs", [
        ('InstallButtonText = "Install";', 'InstallButtonText = "Установить";', "install", True),
        ('InstallButtonText = "Remove";', 'InstallButtonText = "Удалить";', "remove", True),
        ('InstallButtonText = "Installing";', 'InstallButtonText = "Установка...";', "installing", True),
        ('InstallButtonText = "Update";', 'InstallButtonText = "Обновить";', "update", True),
        ('InstallButtonText = "Removing";', 'InstallButtonText = "Удаление...";', "removing", True),
        ('public string InstallButtonText { get; private set; } = "Install";',
         'public string InstallButtonText { get; private set; } = "Установить";',
         "default install", True),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopEditDialog.xaml", [
        ('Title="Edit Submission"', 'Title="Настройки работы"', "title", True),
        ('Text="Disable any files from loading by unchecking the corresponding checkbox"',
         'Text="Снимите флажок с файла, чтобы отключить его загрузку"', "file info", True),
        ('Content="Yes"', 'Content="Да"', "yes", True),
        ('Content="Save"', 'Content="Сохранить"', "save", True),
        ('Text="Would you like to install this submission?"', 'Text="Установить эту работу?"', "confirm", True),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopEditDialog.xaml.cs", [
        ('Title = "Install Submission";', 'Title = "Установка работы";', "install title", True),
        ('files_info_text.Text = "This submission contains the following files";',
         'files_info_text.Text = "Эта работа содержит следующие файлы";', "files", True),
        ('button_save_or_no.Content = "No";', 'button_save_or_no.Content = "Нет";', "no", True),
        ('generateItem("Scripts")', 'generateItem("Скрипты")', "scripts", True),
        ('generateItem("Sounds")', 'generateItem("Звуки")', "sounds", True),
        ('generateItem("Text Files", showCheckbox: false)', 'generateItem("Текстовые файлы", showCheckbox: false)', "text files", True),
        (
            'itemName += $" ({Effects.EffectsMap[effectId].Name})";',
            'itemName += $" ({RussianEffectNames.Get(effectId, Effects.EffectsMap[effectId].Name)})";',
            "built-in effect reference", True
        ),
        ('MessageBox.Show("Error: File not found"', 'MessageBox.Show("Ошибка: файл не найден"', "file not found", True),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopSettingsDialog.xaml", [
        ('Title="Workshop Settings"', 'Title="Настройки мастерской"', "title", True),
        ('Content="Workshop Provider URL"', 'Content="Адрес сервера мастерской"', "URL", True),
        ('Content="Save"', 'Content="Сохранить"', "save", True),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopInfoHandler.cs", [
        (
            'MessageBox.Show($@"Name: {m_SubmissionItem.Name}\n'
            'Author: {m_SubmissionItem.Author}\n'
            'Version: {m_SubmissionItem.Version}\n'
            'Id: {m_SubmissionItem.Id}\n'
            'SHA256: {m_SubmissionItem.Sha256}\n\n'
            'Description: {m_SubmissionItem.Description}", "Submission Info"',
            'MessageBox.Show($@"Название: {m_SubmissionItem.Name}\n'
            'Автор: {m_SubmissionItem.Author}\n'
            'Версия: {m_SubmissionItem.Version}\n'
            'ID: {m_SubmissionItem.Id}\n'
            'SHA256: {m_SubmissionItem.Sha256}\n\n'
            'Описание: {m_SubmissionItem.Description}", "Информация о работе"',
            "info dialog", True
        ),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopInstallHandler.cs", [
        ('"Are you sure you want to remove this submission?"', '"Точно удалить эту работу?"', "remove confirm", True),
        ('$"Couldn\'t access \\"{targetDirName}\\". Please delete that directory and try again!"',
         '$"Нет доступа к \\"{targetDirName}\\". Удалите эту папку вручную и попробуйте ещё раз!"', "access error", True),
        ('$"Invalid submission id! Refusing to install."', '$"Некорректный ID работы. Установка отменена."', "invalid id", True),
        ('"Error while fetching submission. Please try again!"', '"Ошибка при загрузке работы. Попробуйте ещё раз!"', "fetch error", True),
        ('"SHA256 mismatch! Please refresh submissions and try again!"',
         '"SHA256 не совпадает. Обновите список работ и попробуйте ещё раз!"', "sha error", True),
        ('$"File is invalid. Refusing to install!"', '$"Файл повреждён. Установка отменена!"', "invalid file", True),
        ('"Submission contains no data! Refusing to install."', '"Работа не содержит данных. Установка отменена."', "no data", True),
        ('"Submission contains invalid data! Refusing to install."', '"Работа содержит некорректные данные. Установка отменена."', "invalid data", True),
        ('"Error while fetching submission. Submission might have been removed by remote. Please refresh and try again!"',
         '"Ошибка при загрузке работы. Возможно, она удалена с сервера. Обновите список и попробуйте ещё раз!"', "remote removed", True),
    ])

    patch_file(repo, "ConfigApp/Workshop/WorkshopSubmissionFileHandler.cs", [
        ('throw new Exception("Submission settings file is corrupt, assuming default settings!");',
         'throw new Exception("Файл настроек работы повреждён. Используются настройки по умолчанию!");',
         "corrupt settings", True),
    ])

    print("")
    print("Готово.")
    print(f"Встроенных русских эффектов: {len(names)}")
    print("Workshop: названия, авторы, описания и имена файлов работ не переводятся.")
    print("При сохранении ConfigApp создаёт configs/effects.json с русским customName для всех встроенных эффектов, если пользователь не задал своё имя.")


if __name__ == "__main__":
    main()
