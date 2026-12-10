Автономный комплект калькулятора

При запуске используется только каталог для архитектуры этого компьютера и подходящие файлы из wheels. Оставь все каталоги рядом, если передаёшь один ZIP пользователям разных систем.

macos — официальный установщик Python Software Foundation для CPython 3.13.17 (universal2, Intel и Apple Silicon). SHA-256 оригинального .pkg — 3053592af66128269efab37fe7851a4894920b27c442aeec99ce4d34d17c07e3. На Mac пакет открывается в системном Installer. Запускалка также поддерживает уже установленный CPython 3.12 или 3.13.
https://www.python.org/downloads/release/python-31317/

windows-arm64, windows-x64, windows-x86 — полные сборки CPython 3.13.17 с venv и ensurepip из дистрибутива Python Software Foundation.
https://www.python.org/ftp/python/3.13.17/windows-3.13.17.json

wheels — готовые пакеты python-docx, lxml, Pillow, resvg-py, typing_extensions, ReportLab, pypdf и charset-normalizer из PyPI, включая библиотеки для каждой из пяти платформ. Версии и разрешённые SHA-256 перечислены в requirements.txt в корне калькулятора. Запускалки сверяют SHA-256 комплекта Python перед установкой. pip проверяет SHA-256 пакетов и устанавливает их с отключёнными сетевыми индексами. Условия лицензий находятся в архивах поставщиков.

На Mac официальный установщик размещает Python в /Library/Frameworks/Python.framework и запрашивает разрешение администратора. Библиотеки калькулятора при установке через запускалку хранятся в библиотеке пользователя (Library/Application Support/StasikDestroyer). В Windows Python и библиотеки при установке из комплекта сохраняются в LocalAppData/StasikDestroyer.
