# keys the clips in q2/ in order; waits until the graphics card has room (the user's Blender comes first) and tries again after a failure
S=$1; F=$2; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"; said=""
free() { nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | tr -d '\r '; }
until grep -q 'QUEUE END' "$3"; do sleep 3; done
while true; do
  q=$(ls $S/q2 | grep -v STOP | head -1); if [ -z "$q" ]; then [ -e $S/q2/STOP ] && break; sleep 5; continue; fi
  if [ -e $S/PAUSE ]; then sleep 3; continue; fi      # a render of the user is running
  if [ "$(free)" -lt 5900 ]; then [ -z "$said" ] && echo "$(date +%H:%M) waiting for graphics memory, free $(free) MB"; said=1; sleep 10; continue; fi; said=""
  c=${q#*_}; W=$F/shot_$c; n=$(ls $W/plate | wc -l); rm -rf "$W/key" "$W/clean"; mkdir -p $W/key
  "$B" -b --factory-startup --python $S/key.py -- $F/$c.mov $W > $S/key_$c.log 2>&1
  "$B" -b --factory-startup --python $S/exr.py -- $W >> $S/key_$c.log 2>&1
  m=$(ls $W/clean 2>/dev/null | wc -l)
  if [ "$m" = "$n" ]; then rm -rf "$W/key"; rm $S/q2/$q; touch $S/qdone/$c; echo "$(date +%H:%M) clip $c keyed $n"; else echo "$(date +%H:%M) clip $c stopped at $m of $n, tries again: $(grep -o 'needs about.*GB\.' $S/key_$c.log | head -1)"; sleep 30; fi
done; echo QUEUE END
