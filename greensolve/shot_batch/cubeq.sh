# builds each cube clip once it is keyed and its track is approved (a file cready/N holding the placing command)
S=$1; F=$2; shift 2; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
while [ ! -e $S/cready/STOP ] || ls $S/cready | grep -qv STOP; do
  c=""; for k in $(ls -tr $S/cready | grep -v STOP); do [ -e $S/qdone/$k ] && { c=$k; break; }; done; [ -z "$c" ] && { sleep 5; continue; }
  a=$(cat $S/cready/$c); mv $S/cready/$c $S/cready_$c.done; n=$(ls $F/shot_$c/hint | wc -l)
  { python $S/$a && python $S/layers.py $S $F $c; } > $S/layers_$c.log 2>&1 || { echo "$(date +%H:%M) LAYERS FAILED $c"; tail -3 $S/layers_$c.log; continue; }
  "$B" -b --factory-startup --python $S/build.py -- $S $F $c -66.36 -22.91 -30 15 $((n/8+1)),$((n/3)),$((n/2)),$((n*7/8)) > $S/build_$c.log 2>&1
  grep -q ^DONE $S/build_$c.log && echo "$(date +%H:%M) built $c" || echo "$(date +%H:%M) BUILD FAILED $c"
done; echo CUBEQ END
