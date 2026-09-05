#!/usr/bin/env python3
from pathlib import Path
import argparse
import json
import re
import shutil
import sys
from datetime import datetime


def cpp_string(s: str) -> str:
    return '"' + (s.replace('\\', '\\\\')
                   .replace('"', '\\"')
                   .replace('\r', '\\r')
                   .replace('\n', '\\n')) + '"'


def backup(path: Path):
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    dst = path.with_suffix(path.suffix + f'.ru_backup_{stamp}')
    shutil.copy2(path, dst)
    return dst


def write_if_changed(path: Path, old: str, new: str, label: str):
    if new == old:
        print(f'{label}: изменений не требуется')
        return False
    backup(path)
    path.write_text(new, encoding='utf-8', newline='\n')
    print(f'{label}: OK')
    return True


def replace_array(text: str, declaration: str, values: list[str], per_line: int = 1) -> tuple[str, bool]:
    pattern = re.compile(r'(' + re.escape(declaration) + r'\s*=\s*\{)(.*?)(\};)', re.S)
    m = pattern.search(text)
    if not m:
        return text, False

    lines = []
    if per_line <= 1:
        lines = ['\t' + cpp_string(v) + ',' for v in values]
    else:
        for i in range(0, len(values), per_line):
            chunk = ', '.join(cpp_string(v) for v in values[i:i + per_line])
            lines.append('\t' + chunk + ',')
    body = '\n' + '\n'.join(lines) + '\n'
    new_block = m.group(1) + body + m.group(3)
    return text[:m.start()] + new_block + text[m.end():], True


def patch_simeon(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    original = text

    if 'actionDisplay' not in text:
        pat = re.compile(r'(CHAOS_VAR std::map<std::string, std::vector<int>> actionKeys\s*=\s*\{.*?\n\};)', re.S)
        m = pat.search(text)
        if not m:
            raise RuntimeError('Не найден actionKeys в PlayerSimeonSays.cpp')
        lines = ['', '', 'CHAOS_VAR std::map<std::string, std::string> actionDisplay = {']
        for en, ru in cfg['actions'].items():
            lines.append(f'\t{{{cpp_string(en)}, {cpp_string(ru)}}},')
        lines.append('};')
        text = text[:m.end()] + '\n'.join(lines) + text[m.end():]

    prefixes = cfg['prefixes']
    repl = {
        'message = "Simeon Says: Don\'t ";': f'message = {cpp_string(prefixes["Simeon Says: Don\'t "] + " ")};',
        'message = "Don\'t ";': f'message = {cpp_string(prefixes["Don\'t "] + " ")};',
        'message = "Simeon Says: ";': f'message = {cpp_string(prefixes["Simeon Says: "] + " ")};',
        'message.append(action);': 'message.append(actionDisplay[action]);',
    }
    for old, new in repl.items():
        text = text.replace(old, new)

    write_if_changed(path, original, text, 'Simeon Says')


def patch_news(path: Path, titles: list[str]):
    text = path.read_text(encoding='utf-8-sig')
    new, ok = replace_array(text, 'CHAOS_VAR const std::vector<std::string_view> ms_Titles', titles, 1)
    if not ok:
        raise RuntimeError('Не найден ms_Titles в MiscNewsTeam.cpp')
    write_if_changed(path, text, new, 'News Team')


def patch_hacking(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    roulette = cfg['roulette_words']
    bad = [(s, len(s)) for s in roulette if len(s) != 8]
    if bad:
        raise RuntimeError(f'ROULETTE_WORDS должны быть ровно по 8 символов: {bad}')

    text2, ok1 = replace_array(text, 'CHAOS_VAR const char *ROULETTE_WORDS[]', roulette, 9)
    if not ok1:
        raise RuntimeError('Не найден ROULETTE_WORDS в PlayerHacking.cpp')
    text3, ok2 = replace_array(text2, 'CHAOS_VAR const char *WIN_PHRASES[]', cfg['win_phrases'], 1)
    if not ok2:
        raise RuntimeError('Не найден WIN_PHRASES в PlayerHacking.cpp')
    write_if_changed(path, text, text3, 'Realistic Hacking')


def patch_fake_death(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    original = text

    text, ok = replace_array(text, 'CHAOS_VAR const char *ms_TextPairs[]', cfg['text_pairs'], 1)
    if not ok:
        raise RuntimeError('Не найден ms_TextPairs в PlayerFakeDeath.cpp')

    for en, ru in cfg['player_death_names'].items():
        text = text.replace(f'playerDeathName = {cpp_string(en)};', f'playerDeathName = {cpp_string(ru)};')

    mission = cpp_string('~r~' + cfg['titles']['mission failed'])
    wasted = cpp_string('~r~' + cfg['titles']['wasted'])
    text = text.replace(
        'SCALEFORM_MOVIE_METHOD_ADD_PARAM_PLAYER_NAME_STRING(isOnMission ? "~r~mission failed" : "~r~wasted");',
        f'SCALEFORM_MOVIE_METHOD_ADD_PARAM_PLAYER_NAME_STRING(isOnMission ? {mission} : {wasted});'
    )

    write_if_changed(path, original, text, 'Fake Death')


def patch_need_for_speed(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    original = text

    replacements = {
        '"Minimum: %s\\nDetonation In: %.1fs (Recovering)"': cpp_string(cfg['recovering']),
        '"Minimum: %s\\nDetonation In: %.1fs"': cpp_string(cfg['detonation']),
        '"Minimum: %s"': cpp_string(cfg['minimum']),
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    write_if_changed(path, original, text, 'Need For Speed')


def patch_pay_respects(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    original = text

    # PAY RESPECTS and plain Press F intentionally remain in English.
    replacements = {
        '"Press F\\nFailure In: %.1fs (Recovering)"': cpp_string(cfg['recovering']),
        '"Press F\\nFailure In: %.1fs"': cpp_string(cfg['timer']),
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    write_if_changed(path, original, text, 'Pay Respects')


def patch_ramp_jam(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    original = text

    old = 'DisplayHelpText("Press ~INPUT_JUMP~ to do a sick ramp jump in your vehicle.");'
    new = f'DisplayHelpText({cpp_string(cfg["help_text"])});'
    text = text.replace(old, new)

    write_if_changed(path, original, text, 'Ramp Jam')


def patch_vehicle_rockets(path: Path, cfg: dict):
    text = path.read_text(encoding='utf-8-sig')
    original = text

    old = 'DisplayHelpText("Press ~INPUT_VEH_ATTACK~ to shoot rockets from your vehicle.");'
    new = f'DisplayHelpText({cpp_string(cfg["help_text"])});'
    text = text.replace(old, new)

    write_if_changed(path, original, text, 'Vehicles Shoot Rockets')


def patch_cmake(path: Path):
    text = path.read_text(encoding='utf-8-sig')
    if '/utf-8' in text:
        print('CMake: /utf-8 уже включён')
        return

    needle = 'target_compile_options(ChaosMod PUBLIC /Zi '
    if needle not in text:
        raise RuntimeError('Не найдена строка MSVC target_compile_options в ChaosMod/CMakeLists.txt')

    new = text.replace(needle, 'target_compile_options(ChaosMod PUBLIC /utf-8 /Zi ', 1)
    write_if_changed(path, text, new, 'CMake /utf-8')


def main():
    ap = argparse.ArgumentParser(description='Полный русский runtime-патч ChaosModV 2.2.1')
    ap.add_argument('repo', help='Путь к корню исходников ChaosModV')
    args = ap.parse_args()

    repo = Path(args.repo).expanduser().resolve()
    cfg_path = Path(__file__).with_name('runtime_ru.json')
    if not cfg_path.exists():
        sys.exit('Рядом с patch_runtime_ru.py нет runtime_ru.json')
    cfg = json.loads(cfg_path.read_text(encoding='utf-8'))

    version_file = repo / 'version.txt'
    if version_file.exists():
        version_text = version_file.read_text(encoding='utf-8-sig').strip()
        if version_text != '2.2.1':
            print(f'ПРЕДУПРЕЖДЕНИЕ: version.txt = {version_text}, патч подготовлен для 2.2.1')

    files = {
        'simeon': repo / 'ChaosMod/Effects/db/Player/PlayerSimeonSays.cpp',
        'news': repo / 'ChaosMod/Effects/db/Misc/MiscNewsTeam.cpp',
        'hacking': repo / 'ChaosMod/Effects/db/Player/PlayerHacking.cpp',
        'fake_death': repo / 'ChaosMod/Effects/db/Player/PlayerFakeDeath.cpp',
        'nfs': repo / 'ChaosMod/Effects/db/Vehs/VehsSpeedMin.cpp',
        'pay': repo / 'ChaosMod/Effects/db/Misc/MiscPayRespects.cpp',
        'ramp': repo / 'ChaosMod/Effects/db/Misc/MiscRampJam.cpp',
        'rockets': repo / 'ChaosMod/Effects/db/Vehs/VehsWeapons.cpp',
        'cmake': repo / 'ChaosMod/CMakeLists.txt',
    }
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        sys.exit('Не найдены необходимые файлы:\n' + '\n'.join(missing))

    patch_simeon(files['simeon'], cfg['simeon_says'])
    patch_news(files['news'], cfg['news_team']['titles'])
    patch_hacking(files['hacking'], cfg['realistic_hacking'])
    patch_fake_death(files['fake_death'], cfg['fake_death'])
    patch_need_for_speed(files['nfs'], cfg['need_for_speed'])
    patch_pay_respects(files['pay'], cfg['pay_respects'])
    patch_ramp_jam(files['ramp'], cfg['ramp_jam'])
    patch_vehicle_rockets(files['rockets'], cfg['vehicles_shoot_rockets'])
    patch_cmake(files['cmake'])

    print('\nГотово: финальный runtime-перевод применён ко всем 8 эффектам.')
    print('Оригинальные файлы сохранены рядом как *.ru_backup_*')


if __name__ == '__main__':
    main()
