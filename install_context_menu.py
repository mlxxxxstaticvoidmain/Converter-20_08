import os
import sys
import winreg

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "converter_gui.py")
SHELL = r"Software\Classes\*\shell"

# Каждый пункт меню — отдельная прямая запись (без вложенных подменю),
# чтобы работало гарантированно в HKCU.
COMMANDS = [
    ("ConvertMP4", "Конвертировать в MP4", '--to mp4'),
    ("ConvertAVI", "Конвертировать в AVI", '--to avi'),
    ("ConvertMOV", "Конвертировать в MOV", '--to mov'),
    ("ConvertMKV", "Конвертировать в MKV", '--to mkv'),
    ("OpenInConverter", "Открыть в Конвертере...", None),
]


def pythonw_launcher():
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        return '"{}"'.format(pyw)
    return '"{}"'.format(exe)


def set_value(key, name, value):
    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def _remove_old_cascade():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SHELL, 0, winreg.KEY_ALL_ACCESS) as shell:
            try:
                winreg.DeleteKey(shell, "ConvertVideo\\shell\\open\\command")
                winreg.DeleteKey(shell, "ConvertVideo\\shell\\open")
                for s in ("mp4", "avi", "mov", "mkv"):
                    winreg.DeleteKey(shell, "ConvertVideo\\shell\\" + s + "\\command")
                    winreg.DeleteKey(shell, "ConvertVideo\\shell\\" + s)
                winreg.DeleteKey(shell, "ConvertVideo\\shell")
                winreg.DeleteKey(shell, "ConvertVideo")
            except FileNotFoundError:
                pass
    except FileNotFoundError:
        pass


def install():
    launcher = pythonw_launcher()
    _remove_old_cascade()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, SHELL) as shell:
        for key_name, label, to_arg in COMMANDS:
            with winreg.CreateKey(shell, key_name) as k:
                set_value(k, None, label)
                set_value(k, "Position", "Bottom")
                if to_arg:
                    cmd = '{} "{}" {} "%1"'.format(launcher, SCRIPT, to_arg)
                else:
                    cmd = '{} "{}" "%1"'.format(launcher, SCRIPT)
                with winreg.CreateKey(k, "command") as c:
                    set_value(c, None, cmd)

    print("Установлено. Теперь в Проводнике по файлу правой кнопкой:")
    print("  «Конвертировать в MP4 / AVI / MOV / MKV» — быстрая конвертация")
    print('  «Открыть в Конвертере...» — выбор формата в окне.')
    print("Если пункты не появились — перезапустите Проводник (Ctrl+Shift+Esc -> перезапустить «Проводник»).")


def uninstall():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SHELL, 0, winreg.KEY_ALL_ACCESS) as shell:
            for key_name, _, _ in COMMANDS:
                try:
                    winreg.DeleteKey(shell, key_name + r"\command")
                    winreg.DeleteKey(shell, key_name)
                except FileNotFoundError:
                    pass
        print("Меню удалено.")
    except FileNotFoundError:
        print("Меню уже не установлено.")


if __name__ == "__main__":
    if "--uninstall" in sys.argv:
        uninstall()
    else:
        install()
