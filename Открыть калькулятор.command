#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONHOME PYTHONPATH

fail() {
    printf '\n%s\n' "$1" >&2
    exit 1
}

[ -f bootstrap.py ] || fail 'Распакуй ZIP целиком и открой запускалку из папки калькулятора.'

framework=/Library/Frameworks/Python.framework/Versions
official="$framework/3.13/bin/python3.13"
pkg="$PWD/dependencies/macos/python-3.13.17-macos11.pkg"
expected=3053592af66128269efab37fe7851a4894920b27c442aeec99ce4d34d17c07e3

usable_python() {
    [ -x "$1" ] || return 1
    # The system stub may open the Command Line Tools installer on a clean Mac.
    if [ "$1" -ef /usr/bin/python3 ] && ! /usr/bin/xcode-select -p >/dev/null 2>&1; then
        return 1
    fi
    "$1" -I -c 'import ensurepip, platform, sys, sysconfig, venv
sys.exit(not (sys.implementation.name == "cpython" and sys.version_info[:2] in ((3, 12), (3, 13))
              and platform.machine() in ("arm64", "x86_64")
              and not sysconfig.get_config_var("Py_GIL_DISABLED")))' </dev/null >/dev/null 2>&1
}

for candidate in "$official" "$framework/3.12/bin/python3.12"; do
    if usable_python "$candidate"; then
        exec "$candidate" bootstrap.py "$@"
    fi
done
for name in python3.13 python3.12 python3; do
    candidate=$(command -v "$name" || :)
    if usable_python "$candidate"; then
        exec "$candidate" bootstrap.py "$@"
    fi
done

[ -r "$pkg" ] || fail 'Не найден установщик Python в dependencies/macos. Распакуй полный ZIP заново.'
printf '%s\n' 'Для калькулятора нужен Python. В комплект входит официальный установщик Python Software Foundation.' \
    'Он откроется в отдельном окне. macOS попросит подтверждение администратора для установки Python.' \
    'После установки нажми «Закрыть». Калькулятор продолжит запуск и установит библиотеки из комплекта.'
printf '%s' 'Установить Python и библиотеки? [д/н] '
IFS= read -r answer || answer=
case "$answer" in
    [Дд]|[Дд][Аа]|[Yy]|[Yy][Ee][Ss]) ;;
    *) printf '%s\n' 'Установка отменена.'; exit 0 ;;
esac

printf '%s\n' 'Проверяю установщик Python…'
digest=$(/usr/bin/shasum -a 256 < "$pkg")
[ "${digest%% *}" = "$expected" ] || fail 'Контрольная сумма установщика не совпала. Распакуй его из полной копии ZIP.'
/usr/bin/open -W -n -a /System/Library/CoreServices/Installer.app "$pkg" || fail 'Не удалось открыть установщик. Открой .pkg в dependencies/macos и после установки снова запусти калькулятор.'
usable_python "$official" || fail 'Python ещё не установлен. Заверши установку .pkg из dependencies/macos и снова открой калькулятор.'
exec "$official" bootstrap.py --install "$@"
