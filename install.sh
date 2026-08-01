#!/bin/bash
set -euo pipefail
PREFIX=/opt/check_oracle
GROUP=${NAGIOS_GROUP:-nagios}

install -d -o root -g "$GROUP" -m 2750 "$PREFIX"
cp -a bin etc queries tests docs README.md CHANGELOG.md VERSION requirements.txt "$PREFIX/"
python3 -m venv "$PREFIX/venv"
"$PREFIX/venv/bin/pip" install --upgrade pip
"$PREFIX/venv/bin/pip" install -r "$PREFIX/requirements.txt"
chown -R root:"$GROUP" "$PREFIX"
chmod 2750 "$PREFIX"
chmod -R g+rX "$PREFIX/venv"
chmod 0755 "$PREFIX/bin/check_oracle"
echo "Installed check_oracle $(cat "$PREFIX/VERSION") in $PREFIX"
