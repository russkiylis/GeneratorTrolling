#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONHOME PYTHONPATH

fail() {
    printf '\n%s\n' "$1" >&2
    exit 1
}

[ -f bootstrap.py ] || fail 'Распакуйте весь ZIP и откройте запускалку в папке калькулятора.'

# Select the native build even if Terminal itself runs through Rosetta.
if [ "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null || :)" = 1 ]; then
    arch=arm64
else
    arch=$(/usr/bin/uname -m)
fi
version=3.12.16
release=20261201
# Pinned SHA-256 digests of the original python-build-standalone release archives.
case "$arch" in
    arm64)
        bundle=dependencies/macos-arm64/python.tar.gz
        expected=36a3944fac60849b70a557f7b3ae6bbe71ffd8776a903b836e9517067de83f65
        ;;
    x86_64)
        bundle=dependencies/macos-x64/python.tar.gz
        expected=67787e702e1deee0e5b718668371b122ae3df669298890c47a5a1b03874b1607
        ;;
    *) fail 'Калькулятор поддерживает Mac с Apple Silicon или Intel x86-64.' ;;
esac

usable_python() {
    [ -x "$1" ] || return 1
    # On a fresh Mac invoking Apple's python3 stub can trigger an Xcode download.
    if [ "$1" -ef /usr/bin/python3 ] && ! /usr/bin/xcode-select -p >/dev/null 2>&1; then
        return 1
    fi
    "$1" -I -c 'import ensurepip, platform, sys, venv
sys.exit(not (sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12)
              and platform.machine() == sys.argv[1]))' "$arch" </dev/null >/dev/null 2>&1
}

data_dir="${STASIK_DATA_DIR:-$HOME/Library/Application Support/StasikDestroyer}"
runtime_dir="$data_dir/runtime"
target="$runtime_dir/python-$version-$release-$arch"
managed_python="$target/bin/python3"
if usable_python "$managed_python"; then
    exec "$managed_python" bootstrap.py "$@"
fi
for name in python3.12 python3; do
    candidate=$(command -v "$name" || :)
    if usable_python "$candidate"; then
        exec "$candidate" bootstrap.py "$@"
    fi
done

[ -r "$bundle" ] || fail "Не найден $bundle. Распакуйте ZIP целиком и повторите запуск."
printf '%s\n' "Для калькулятора нужен Python $version и библиотеки для Word." \
    'Распаковать их из комплекта в папку пользователя? Интернет и пароль администратора не нужны.'
printf '%s' 'Введите «да» или «нет» и нажмите Enter: '
IFS= read -r answer || answer=
case "$answer" in
    [Дд]|[Дд][Аа]|[Yy]|[Yy][Ee][Ss]) ;;
    *) printf '%s\n' 'Установка отменена.'; exit 1 ;;
esac

printf '%s\n' 'Проверяется контрольная сумма архива Python…'
digest=$(/usr/bin/shasum -a 256 < "$bundle")
[ "${digest%% *}" = "$expected" ] || fail 'Архив Python повреждён. Распакуйте калькулятор из полной копии ZIP.'
mkdir -p "$runtime_dir" || fail 'Не удалось создать папку для Python.'
stage=$(/usr/bin/mktemp -d "$runtime_dir/.install.XXXXXXXX")
trap '/bin/rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM
printf '%s\n' 'Распаковывается Python…'
/usr/bin/tar -xzf "$bundle" -C "$stage" || fail 'Не удалось распаковать Python. Проверьте свободное место.'
usable_python "$stage/python/bin/python3" || fail 'Комплектный Python не запускается на этой версии macOS.'

# Publish a complete runtime in one rename. Repair an incomplete copy, if present.
if [ -e "$target" ] && ! usable_python "$managed_python"; then
    /bin/mv "$target" "$stage/previous" || fail 'Не удалось заменить повреждённую копию Python.'
fi
if ! "$stage/python/bin/python3" -I -c 'import os, sys
try:
    os.rename(sys.argv[1], sys.argv[2])
except OSError:
    sys.exit(1)' "$stage/python" "$target"; then
    # Another launch may already have installed the same runtime.
    usable_python "$managed_python" || fail "Не удалось сохранить Python в $target."
fi
/bin/rm -rf "$stage"
trap - EXIT HUP INT TERM
exec "$managed_python" bootstrap.py --install "$@"
