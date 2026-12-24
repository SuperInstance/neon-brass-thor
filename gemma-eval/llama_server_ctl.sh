#!/bin/bash
# llama-server control for seat (a) serving variants. Usage:
#   llama_server_ctl.sh start TAG CTX FLASH KVTYPE [GGUF]
#   llama_server_ctl.sh stop
#   llama_server_ctl.sh health
# start waits for a match gap before launching (model load is GPU work),
# then waits for /health. Server idles during matches; the eval runner's
# per-item guard gates every request. Port 18080, one slot.
cd ~/neon-brass-thor/system/gemma-eval
BIN=$HOME/llama.cpp/build/bin/llama-server
PORT=18080
PIDF=llama-server.pid
live(){ python3 -c "
from pathlib import Path
import sys
for d in Path('/proc').iterdir():
    if not d.name.isdigit(): continue
    try: cmd=(d/'cmdline').read_bytes()
    except OSError: continue
    if cmd.split(b'\x00')[0].endswith(b'godot') and b'--match=' in cmd: sys.exit(0)
sys.exit(1)
"; }
case "$1" in
  start)
    TAG=$2; CTX=$3; FLASH=$4; KV=$5
    GGUF=${6:-$HOME/neon-brass-thor/system/gemma-eval/gguf/neon-brass-e2b-sft-v2g-c610_q4_0.gguf}
    if [ -f $PIDF ] && kill -0 $(cat $PIDF) 2>/dev/null; then echo "already running pid $(cat $PIDF)"; exit 1; fi
    while live; do sleep 0.05; done
    FA="--flash-attn on"; [ "$FLASH" = "off" ] && FA="--flash-attn off"
    setsid $BIN -m "$GGUF" --host 127.0.0.1 --port $PORT --jinja -np 1 -ngl 99 \
      -c $CTX $FA --cache-type-k $KV --cache-type-v $KV \
      --alias neon-brass-gemma > llama-server-$TAG.log 2>&1 < /dev/null &
    echo $! > $PIDF
    echo "started $TAG pid $! ctx=$CTX flash=$FLASH kv=$KV gguf=$GGUF"
    for i in $(seq 1 90); do
      if curl -s http://127.0.0.1:$PORT/health --max-time 3 | grep -q ok; then echo "healthy after ${i}x2s"; exit 0; fi
      sleep 2
    done
    echo "NOT HEALTHY after 180s"; tail -n 20 llama-server-$TAG.log; exit 2
    ;;
  stop)
    if [ -f $PIDF ]; then kill $(cat $PIDF) 2>/dev/null; sleep 2; kill -9 $(cat $PIDF) 2>/dev/null; rm -f $PIDF; echo stopped; else echo "no pidfile"; fi
    ;;
  health)
    curl -s http://127.0.0.1:$PORT/health --max-time 3; echo
    ;;
  *) echo "usage: start TAG CTX FLASH KVTYPE [GGUF] | stop | health"; exit 1;;
esac
