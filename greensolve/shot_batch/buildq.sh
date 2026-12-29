# builds each keyed tripod clip without cubes as soon as it is keyed
S=$1; F=$2; shift 2; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
for c in "$@"; do
  while [ ! -e $S/qdone/$c ]; do [ -e $S/qdone/FAILED_$c ] && break; sleep 5; done; [ -e $S/qdone/FAILED_$c ] && { echo "$c not keyed"; continue; }
  n=$(ls $F/shot_$c/hint | wc -l); case $c in 1) a='.87 1.8';; 4|6) a='1.1 1.8';; 5) a='1.1 1.8 2.17';; *) a='1.15 1.8';; esac; python $S/place.py $S $F $c $a
  "$B" -b --factory-startup --python $S/build.py -- $S $F $c -66.36 -22.91 -30 15 $((n/8+1)),$((n/2)),$((n*7/8)) > $S/build_$c.log 2>&1
  grep -q ^DONE $S/build_$c.log && { rm -rf "$F/shot_$c/plate"; echo "$(date +%H:%M) built $c"; } || echo "$(date +%H:%M) BUILD FAILED $c"
done; echo BUILDQ END
