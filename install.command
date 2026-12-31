#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/opt/homebrew/opt/node@24/bin:/usr/bin:/bin"
for tool in /opt/homebrew/bin/{ffmpeg,ffprobe,uv} /opt/homebrew/opt/node@24/bin/node; do
  [[ -x "$tool" ]] || { echo "缺少 $tool"; exit 1; }
done
base="$HOME/Library/Application Support/TubeDock"
hosts="$HOME/Library/Application Support/Microsoft Edge/NativeMessagingHosts"
umask 077
mkdir -p "$base"/{extension,host} "$hosts"
if [[ ! -x "$base/venv/bin/python" ]]; then uv venv --python 3.13 "$base/venv"; fi
uv pip install --python "$base/venv/bin/python" -r requirements.txt
cp host/*.py "$base/host/"
cp extension/* "$base/extension/"
cat > "$base/launch" <<'EOF'
#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/opt/homebrew/opt/node@24/bin:/usr/bin:/bin"
export YTDLP_NO_PLUGINS=1
unset PYTHONPATH PYTHONHOME NODE_OPTIONS
python=./venv/bin/python
if [[ -L ./current-engine && -x ./current-engine/bin/python ]]; then python=./current-engine/bin/python; fi
exec "$python" -Es ./host/bridge.py "$@"
EOF
chmod 700 "$base/launch"
"$base/venv/bin/python" - "$base" "$hosts" <<'PY'
from pathlib import Path
import sys,json
base,hosts=map(Path,sys.argv[1:])
name='app.tubedock.edge'
manifest=dict(name=name,description='TubeDock for Edge',path=str(base/'launch'),type='stdio',
    allowed_origins=['chrome-extension://bplbmoahcjakhbcefnaekpmcgllnpoek/'])
(hosts/(name+'.json')).write_text(json.dumps(manifest,indent=2))
print('本机组件已注册。请在 Edge 加载或重新加载以下目录：',base/'extension')
PY
