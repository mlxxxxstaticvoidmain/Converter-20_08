import os
import subprocess
import sys

def check_ffmpeg():
    try:
        subprocess.check_output(['ffmpeg', '-version'])
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("FFmpeg is not installed. Please install FFmpeg and try again.")
        return False
    
def convert_mpg_to_mp4(input_path):
    folder = os.path.dirname(input_path)
    name, ext = os.path.splitext(os.path.basename(input_path))
    output_path = os.path.join(folder, name + '_telegram.mp4')  # новое имя, чтобы не перезаписать старый

    if not os.path.exists(input_path):
        print(f"Input file {input_path} does not exist.")
        return False

    print(f"Исходный файл {input_path} будет конвертирован в {output_path}.")
    print("Настраиваю параметры для полной совместимости с Telegram...")

    # КОМАНДА ДЛЯ TELEGRAM - принудительно перекодируем ВСЁ
    command = [
        "ffmpeg",
        "-i", input_path,
        # ВИДЕО: H.264 с хорошим качеством
        "-c:v", "libx264",
        "-profile:v", "high",          # профиль для совместимости
        "-level", "4.0",               # уровень для совместимости
        "-crf", "23",                  # качество (18-28, 23 - золотая середина)
        "-pix_fmt", "yuv420p",         # пиксельный формат (обязательно для Telegram)
        # АУДИО: AAC с правильными параметрами
        "-c:a", "aac",                 # аудиокодек AAC
        "-b:a", "128k",                # битрейт 128 кбит/с
        "-ar", "48000",                # частота 48 кГц (Telegram любит это)
        "-ac", "2",                    # стерео (2 канала)
        # СЛУЖЕБНЫЕ НАСТРОЙКИ
        "-movflags", "+faststart",     # для быстрого старта
        "-metadata", "title=",         # убираем лишние метаданные
        "-metadata", "artist=",
        "-y",                          # перезаписываем
        output_path
    ]

    print("Начинаем процесс конвертации. Это может занять 5-10 минут...")

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1
        )

        for line in process.stdout:
            if "frame=" in line or "time=" in line:
                clean = line.strip()
                if clean:
                    print(f"\r{clean}", end="")
            elif "error" in line.lower():
                print(f"\n[ОШИБКА] {line.strip()}")

        process.wait()

        if process.returncode == 0:
            size_mb = os.path.getsize(output_path) / (1024 * 1024)
            print(f"\nКонвертация завершена успешно")
            print(f"Результат: {output_path}")
            print(f"Размер: {size_mb:.2f} МБ")
            
            if size_mb > 2000:
                print("Файл больше 2 ГБ — Telegram не позволит отправить!")
                print("   Отправляй через 'Документ' или сожми сильнее (увеличь CRF до 28)")
            elif size_mb > 50 and size_mb <= 2000:
                print("Отправляй через Telegram как ДОКУМЕНТ (скрепка → Документ)")
                print("   Или как видео, если размер позволяет")
            elif size_mb <= 50:
                print(" Отправляй как обычное видео в Telegram")
            
            
            return True
        else:
            print(f"\nОшибка во время конвертации (код: {process.returncode})")
            return False

    except Exception as e:
        print(f"\nПроизошла ошибка: {e}")
        return False

def main():
    file = input("Введите полный путь файла: ").strip()
    file = file.strip('"').strip("'")

    if not file:
        print("Значение не может быть пустым")
        return

    if not check_ffmpeg():
        print("FFmpeg не установлен или недоступен")
        print("Скачай: https://www.gyan.dev/ffmpeg/builds/")
        return

    convert_mpg_to_mp4(file)

if __name__ == "__main__":
    main()