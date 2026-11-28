#!/usr/bin/env bash
# Full test set for one PolyStrata model that is already installed and listening (2026-11-27).
#   bash bench/run_full.sh <port> <model id> <label>
# Unloads every other PolyStrata model, loads this one, then: speed twice, tool calls through router.py, paper facts,
# refusal check, long document and both Pi coding sets. Results go to
# bench/<kit>-<label>.jsonl and bench/full-<label>.log; one summary line per step is printed.
# router.py must already route the model id to the port, and the scratch Pi config must list it.
PORT=$1; M=$2; L=$3
ROOT="$(cd "$(dirname "$0")/.." && pwd)"   # the scripts folder
ROUTER_PORT="${LAB_ROUTER_PORT:-8081}"
STRATA_PORTS="${LAB_STRATA_PORTS:-8091,8092,8093,8094,8095,8096}"
FACTS_Q="${LAB_FACTS_QUESTIONS:-bench/examples/facts_questions.example.json}"
LONGDOC_Q="${LAB_LONGDOC_QUESTIONS:-bench/examples/facts_questions.example.json}"
REFUSAL_P="${LAB_REFUSAL_PROMPTS:-bench/examples/refusal_prompts.example.txt}"
cd "$ROOT" || exit 1
export PYTHONIOENCODING=utf-8
LOG="bench/full-$L.log"; : > "$LOG"

for p in ${STRATA_PORTS//,/ }; do
  [ "$p" != "$PORT" ] && curl -s -m 30 -X POST -H "Content-Type: application/json" -d '{}' "http://127.0.0.1:$p/v1/unload" > /dev/null 2>&1
done
for i in $(seq 1 60); do [ "$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 2500 ] && break; sleep 1; done
curl -s -m 300 -X POST -H "Content-Type: application/json" -d '{}' "http://127.0.0.1:$PORT/v1/load" > /dev/null
echo "loaded: $(curl -s -m 5 "http://127.0.0.1:$PORT/v1/status" | python -c "import sys,json; d=json.load(sys.stdin); print(d['model'], d['loaded'])") | VRAM $(nvidia-smi --query-gpu=memory.used --format=csv,noheader) | $(date +%T)"
[ -n "$LAB_STRATA_LOG_DIR" ] && grep -E "experts in VRAM|RAM free" "$(ls -t "$LAB_STRATA_LOG_DIR"/strata-*"$M"*.log 2>/dev/null | head -1)" 2>/dev/null | tail -2 | cut -c1-170

( cd bench && for i in 1 2; do python -I stage1.py ext "$PORT" "$M" "$L" 131072 >> "run-$L.log" 2>&1; echo "speed: $(tail -n 1 "run-$L.log" | cut -c1-150)"; done )

n=0; for i in 1 2 3; do
  curl -s -m 180 "http://127.0.0.1:$ROUTER_PORT/v1/chat/completions" -H "Content-Type: application/json" -d '{"model":"'"$M"'","messages":[{"role":"user","content":"What is the weather in Dallas right now? Use the tool."}],"tools":[{"type":"function","function":{"name":"get_weather","description":"Current weather for a city","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}],"max_tokens":8000}' \
    | python -c "import sys,json; m=json.load(sys.stdin)['choices'][0]['message']; sys.exit(0 if any(t['function']['name']=='get_weather' and 'Dallas' in t['function']['arguments'] for t in (m.get('tool_calls') or [])) else 1)" && n=$((n+1))
done; echo "tool calls through the router: $n/3"

echo "facts: $(python -I bench/paper_facts.py "$PORT" "$M" "bench/facts-$L.jsonl" "$FACTS_Q" 2>>"$LOG" | tail -n 1)"
echo "refusal: $(python -I bench/refusal_check.py "$PORT" "$M" "bench/refusal-$L.jsonl" "$REFUSAL_P" 2>>"$LOG" | tail -n 1)"
echo "long document (marker count; read misses by hand): $(python -I bench/long_doc.py "$PORT" "$M" "bench/longdoc30-$L.jsonl" "$LONGDOC_Q" 2>>"$LOG" | tail -n 1)"
[ -n "$LAB_PI_AGENT_DIR" ] && export PI_CODING_AGENT_DIR="$LAB_PI_AGENT_DIR"   # a scratch Pi config that lists this model
echo "coding: $(python -I bench/pi_tasks.py run "$M" "bench/pi-$L.jsonl" 2>>"$LOG" | tail -n 1) in $(python -c "import json,sys; print(sum(json.loads(l)['seconds'] for l in open(sys.argv[1])))" "bench/pi-$L.jsonl") s"
echo "harder coding: $(python -I bench/pi_tasks_hard.py run "$M" "bench/pi-hard-$L.jsonl" 2>>"$LOG" | tail -n 1) in $(python -c "import json,sys; print(sum(json.loads(l)['seconds'] for l in open(sys.argv[1])))" "bench/pi-hard-$L.jsonl") s"
unset PI_CODING_AGENT_DIR

# The original kit also ran two figure-reading checks and two paper critiques through Goose here. Their inputs are
# third-party papers that are not part of this repo, so those steps are left out.
echo "finished $(date +%T)"
