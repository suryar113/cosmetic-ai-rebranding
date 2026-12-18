#!/bin/bash
# R15-13 "Name Magic" confirmatory runner (separate research paper, NOT the science-fair project). Prepared 2026-11-18; nothing runs until the user starts it.
#   bash CLEARANCE/run_r1513.sh dev-smoke   # readability / controls check on the first 8 DEV companies, all models (297 decisions each, ~5-10 min per model); NO verdict weight -> leads/R15-13-paper/RESULTS_devsmoke.md
#   bash CLEARANCE/run_r1513.sh heldout     # CONFIRMATORY run on the 160 held-out companies (5,883 decisions per model, ~8.7 h for the five counted models; needs leads/R15-13-paper/HELDOUT_LOCK + matching sha256) -> RESULTS_heldout.md
#   bash CLEARANCE/run_r1513.sh status | stop
# Models: qwen3:14b-q4_K_M qwen3:8b-q4_K_M granite3.3:8b llama3.1:8b mistral:7b (counted; reported per model, never pooled). R1513_32B=1 adds qwen3:32b-q4_K_M at the end
# (EXPLORATORY, no verdict weight, 2 slots, primary arms only; makes the Mac slow).
# Private Ollama 127.0.0.1:11437 ONLY (never the app on :11434). REFUSES while an R21-05B run (science-fair project), an R22-05 run, the suite worker or any other pilot job is active, and while any
# process we did not start listens on :11437. `stop` and the exit trap kill only the PIDs this script started (pid files in .suite/r1513*.pid). Resumable: finished models are skipped
# (marker files .done_<set>_<model>), a partly finished model continues from its out_*/ jsonl (error records are retried).
C=/Users/surya/Documents/Github/sciencefair/CLEARANCE; S=$C/.suite; D=$C/leads/R15-13-paper; LOG=$D/run.log
PY=$C/leads/R15-03/venv/bin/python; [ -x "$PY" ] || PY=python3          # pilot and analysis code are standard-library only
MODELS="qwen3:14b-q4_K_M qwen3:8b-q4_K_M granite3.3:8b llama3.1:8b mistral:7b"; [ "$R1513_32B" = 1 ] && MODELS="$MODELS qwen3:32b-q4_K_M"
SSD="${R1513_MODEL_DIR:-/Volumes/TESLA/AI-Models/ollama/models}"
PIDF=$S/r1513.pid; PILOTF=$S/r1513_pilot.pid; OLLF=$S/r1513_ollama.pid; CAFF=$S/r1513_caffeinate.pid
say(){ echo "$(date -u +%FT%TZ) R1513 $*" | tee -a "$LOG"; }
alive(){ [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
# ours FILE PATTERN: the pid in FILE is alive AND its command line matches PATTERN (a stale pid file whose number was reused by another process, e.g. after a reboot or crash, is never signalled: review F-5)
ours(){ alive "$1" && ps -p "$(cat "$1")" -o command= 2>/dev/null | grep -q "$2"; }
cwd_of(){ lsof -a -p "$1" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p'; }
# any R21-05B run (science-fair project): its runner, a pilot.py working in leads/R21-05B, or a tonight_spool job
r2105b_active(){
  pgrep -f "run_r2105b.sh" >/dev/null 2>&1 && return 0
  local p; for p in $(pgrep -f "pilot.py --model" 2>/dev/null); do case "$(cwd_of "$p")" in *"/leads/R21-05B"*) return 0;; esac; done
  [ -n "$(ls "$S"/tonight_spool/running 2>/dev/null)" ] && return 0
  return 1
}
# any R22-05 run: its runner / pid files, or a pilot.py working in leads/R22-05
r2205_active(){
  alive "$S/r2205.pid" && return 0; alive "$S/r2205_pilot.pid" && return 0; alive "$S/r2205_ollama.pid" && return 0
  pgrep -f "run_r2205.sh" >/dev/null 2>&1 && return 0
  local p; for p in $(pgrep -f "pilot.py --model" 2>/dev/null); do case "$(cwd_of "$p")" in *"/leads/R22-05"*) return 0;; esac; done
  return 1
}
# the suite worker, or a pilot job from any other lead
other_active(){
  [ -f "$S/worker.pid" ] && kill -0 "$(cat "$S/worker.pid")" 2>/dev/null && return 0
  local p cwd; for p in $(pgrep -f "pilot.py --model" 2>/dev/null); do cwd=$(cwd_of "$p"); case "$cwd" in *"/leads/R15-13-paper"*) ;; *) return 0;; esac; done
  return 1
}
# a listener on :11437 that this script did not start
foreign_listener(){
  local p; p=$(lsof -nP -iTCP:11437 -sTCP:LISTEN -t 2>/dev/null | head -1); [ -n "$p" ] || return 1
  ours "$OLLF" "ollama serve" && [ "$p" = "$(cat "$OLLF")" ] && return 1
  FOREIGN_PID=$p; return 0
}
server_down(){ # stop only a server this script started (by PID, children first)
  if ours "$OLLF" "ollama serve"; then local p c; p=$(cat "$OLLF"); for c in $(pgrep -P "$p" 2>/dev/null); do kill "$c" 2>/dev/null; done; kill "$p" 2>/dev/null
    for i in $(seq 20); do kill -0 "$p" 2>/dev/null || break; sleep 1; done; kill -0 "$p" 2>/dev/null && kill -9 "$p" 2>/dev/null; fi
  rm -f "$OLLF"; }
server(){ local np=$1
  server_down
  foreign_listener && { say "REFUSE: process $FOREIGN_PID (not started by this script) listens on 127.0.0.1:11437; not touching it"; return 1; }
  ( export OLLAMA_HOST=127.0.0.1:11437 OLLAMA_NUM_PARALLEL=$np OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_KEEP_ALIVE=10m OLLAMA_MODELS="$SSD"
    nohup ollama serve >> "$D/ollama11437.log" 2>&1 & echo $! > "$OLLF" )
  for i in $(seq 60); do curl -s 127.0.0.1:11437/api/tags >/dev/null && return 0; sleep 1; done; say "ERROR: private server did not start"; return 1; }
stop_children(){ ours "$PILOTF" "pilot.py" && kill "$(cat "$PILOTF")" 2>/dev/null; sleep 1; ours "$PILOTF" "pilot.py" && kill -9 "$(cat "$PILOTF")" 2>/dev/null; rm -f "$PILOTF"; server_down
  ours "$CAFF" "caffeinate" && kill "$(cat "$CAFF")" 2>/dev/null; rm -f "$CAFF"; }
case "$1" in
  status) T=$($PY "$D/pilot.py" --totals 2>/dev/null); read DS HO HP < <(echo "$T" | $PY -c 'import json,sys;d=json.load(sys.stdin);print(d["devsmoke"],d["heldout"],d["heldout_only_primary"])' 2>/dev/null)
          [ -f "$LOG" ] && tail -8 "$LOG"
          for f in "$D"/out_devsmoke/*.jsonl; do [ -f "$f" ] && echo "  $f: $(wc -l < "$f") / ${DS:-?}"; done
          for f in "$D"/out_heldout/*.jsonl; do [ -f "$f" ] && echo "  $f: $(wc -l < "$f") / ${HO:-?} (qwen3:32b exploratory: ${HP:-?})"; done
          ours "$PIDF" "run_r1513" && echo "  runner running (pid $(cat "$PIDF"))" || echo "  runner not running"
          [ -f "$D/HELDOUT_LOCK" ] && echo "  HELDOUT_LOCK: present" || echo "  HELDOUT_LOCK: absent (heldout refuses)"
          r2105b_active && echo "  NOTE: an R21-05B run is active (this runner would refuse to start)"
          r2205_active && echo "  NOTE: an R22-05 run is active (this runner would refuse to start)"
          other_active && echo "  NOTE: the suite worker or another pilot job is active (this runner would refuse to start)"
          foreign_listener && echo "  NOTE: process $FOREIGN_PID (not ours) listens on :11437 (this runner would refuse to start)"
          [ -d "$SSD" ] || echo "  NOTE: model directory unavailable: $SSD"
          exit 0;;
  stop)   ours "$PIDF" "run_r1513" || ours "$PILOTF" "pilot.py" || ours "$OLLF" "ollama serve" || ours "$CAFF" "caffeinate" || { rm -f "$PIDF" "$PILOTF" "$OLLF" "$CAFF"; echo "nothing of ours is running"; exit 0; }
          ours "$PIDF" "run_r1513" && kill "$(cat "$PIDF")" 2>/dev/null; sleep 2; stop_children; rm -f "$PIDF"; say "stopped by user"; exit 0;;
  dev-smoke) SET=devsmoke; PSET=devsmoke; LIMARG="--limit 8"; OD=$D/out_devsmoke; RES=$D/RESULTS_devsmoke.md;;
  heldout)   SET=heldout; PSET=heldout; LIMARG=""; OD=$D/out_heldout; RES=$D/RESULTS_heldout.md;;
  *) echo "usage: bash CLEARANCE/run_r1513.sh dev-smoke|heldout|status|stop"; exit 1;;
esac
# ---- refusals (cheap checks first; nothing is started or changed until all pass)
if [ $SET = heldout ]; then
  [ -f "$D/HELDOUT_LOCK" ] || { echo "REFUSE: the held-out run is locked until leads/R15-13-paper/HELDOUT_LOCK exists (set by the user after the plan is final)."; exit 1; }
fi
ours "$PIDF" "run_r1513" && { echo "Already running (pid $(cat "$PIDF")). Use: status / stop"; exit 1; }
[ -d "$SSD" ] || { echo "REFUSE: model directory unavailable: $SSD"; exit 1; }
r2105b_active && { echo "REFUSE: an R21-05B run (science-fair project) is active. Wait until it is finished."; exit 1; }
r2205_active && { echo "REFUSE: an R22-05 run is active. Wait until it is finished."; exit 1; }
other_active && { echo "REFUSE: the suite worker or another pilot job is running; wait for it."; exit 1; }
foreign_listener && { echo "REFUSE: process $FOREIGN_PID (not started by this script) listens on 127.0.0.1:11437. Stop it yourself or wait; this script never touches it."; exit 1; }
if [ $SET = heldout ]; then
  (cd "$D" && $PY make_companies.py --split heldout --verify) || { echo "REFUSE: held-out file / sha256 check failed."; exit 1; }
  grep -q "Surya writes H1/H2 here" "$D/PILOT_PLAN_CONFIRM.md" 2>/dev/null && echo "WARNING: PILOT_PLAN_CONFIRM.md still contains the placeholder '[Surya writes H1/H2 here]' (the student writes the hypotheses before the held-out run)."
fi
# ---- run
echo $$ > "$PIDF"; trap 'stop_children; rm -f "$PIDF"; say "interrupted"; exit 1' INT TERM
caffeinate -i -w $$ >/dev/null 2>&1 & echo $! > "$CAFF"
say "start $SET run ($MODELS)"; FAIL=0
for M in $MODELS; do
  TAGM=$(echo "$M" | tr ':/' '__'); MARK="$D/.done_${SET}_$TAGM"
  [ -f "$MARK" ] && { say "$SET $M already done (marker), skipping"; continue; }
  NP=4; EXTRA=""; [[ $M == *32b* ]] && { NP=2; EXTRA="--only primary"; }
  server $NP || { FAIL=1; break; }
  say "$SET $M start"
  (cd "$D" && exec $PY -W ignore pilot.py --model "$M" --set $PSET $LIMARG --workers $NP $EXTRA >> pilot_$SET.log 2>&1) &
  echo $! > "$PILOTF"; wait $!; RC=$?
  (cd "$D" && $PY analyze_confirm.py $PSET >> pilot_$SET.log 2>&1)
  if [ $RC = 0 ]; then touch "$MARK"; say "$SET $M done ($(wc -l < "$OD/$TAGM.jsonl" | tr -d ' ') records)"; else say "$SET $M finished with errors or missing decisions (exit $RC); rerun the same command to retry them"; FAIL=1; fi
done
stop_children; rm -f "$PIDF"
FINAL=""; [ $FAIL = 0 ] && FINAL="--final"
(cd "$D" && $PY analyze_confirm.py $PSET $FINAL >> pilot_$SET.log 2>&1)
if [ $SET = heldout ]; then say "$SET DONE (fail=$FAIL): $(grep -m1 'CONFIRMATORY VERDICT' "$RES")  (results: leads/R15-13-paper/RESULTS_heldout.md)"
else say "$SET DONE (fail=$FAIL): no verdict (smoke only); see leads/R15-13-paper/RESULTS_devsmoke.md"; fi
exit "$FAIL"
