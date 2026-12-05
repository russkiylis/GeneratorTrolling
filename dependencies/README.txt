Автономный комплект калькулятора

При запуске используется только каталог для архитектуры этого компьютера и подходящие файлы из wheels. Оставь все каталоги рядом, если передаёшь один ZIP пользователям разных систем.

macos-arm64, macos-x64 — CPython 3.12.16 в переносимой сборке python-build-standalone, выпуск 20261201.
https://github.com/astral-sh/python-build-standalone/releases/tag/20261201

windows-arm64, windows-x64, windows-x86 — полные сборки CPython 3.13.17 с venv и ensurepip из дистрибутива Python Software Foundation.
https://www.python.org/ftp/python/3.13.17/windows-3.13.17.json

wheels — готовые пакеты python-docx, lxml, Pillow, resvg-py и typing_extensions из PyPI, включая библиотеки для каждой из пяти платформ. Версии и разрешённые SHA-256 перечислены в requirements.txt в корне калькулятора. Запускалки сверяют SHA-256 архива Python перед распаковкой. pip проверяет SHA-256 пакетов и устанавливает их с отключёнными сетевыми индексами. Условия лицензий находятся в архивах поставщиков.

Python и библиотеки хранятся в папке пользователя StasikDestroyer. На Mac это Library/Application Support, на Windows — LocalAppData. Другим программам не нужно менять настройки Python.
