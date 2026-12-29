# final renders one after another, only with free graphics memory, each checked against separately rendered frames.  finalq.sh S F "SHOT FIRST LAST" ...
S=$1; F=$2; shift 2; B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
free(){ until [ "$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits)" -ge 4500 ]; do sleep 3; done; }
rs(){ "$B" -b --factory-startup --python greensolve/blender_addon/render_shot.py -- "$@"; }
for a in "$@"; do set -- $a; c=$1; O=$F/shot_$c/final; rm -rf $S/ck$c; mkdir -p $S/ck$c $O; free
  k="$(( $2+($3-$2)/9 )),$(( $2+($3-$2)*2/5 )),$(( $2+($3-$2)*7/10 )),$(( $3-3 ))"
  x=$F/shot_$c/setup.py; [ -e $x ] || x=""; rs $F/shot_$c/render_copy.blend $S/ck$c $k "Shot $c check" $x > $S/ck$c.log 2>&1
  rm -f $O/f_*.png; free; rs $F/shot_$c/render_copy.blend $O $2-$3 "Shot $c" $x > $S/final_$c.log 2>&1
  "$B" -b --factory-startup --python $S/enc3.py -- $O $F/shot_$c/shot_$c.mp4 2>&1 | grep ENCODED
  python $S/fcheck.py $S $F $c $k; echo "$(date +%T) SHOT $c DONE $(grep RENDERED $S/final_$c.log)"
done
